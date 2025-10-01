"""Game state container and core gameplay systems."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .constants import (
    BLOCKS_PER_DAY,
    ENERGY_COSTS,
    VERD_COSTS,
    MicroGame,
    Resource,
    Role,
    StructureType,
    PUSH_CURVE_MIDPOINT_DAYS,
    PUSH_CURVE_STEEPNESS,
    PUSH_CURVE_MAX_MULTIPLIER,
    RESOURCE_BUILD_COSTS,
)
from .district import District, generate_districts
from .emissions import EmissionSchedule
from .entities import BluffProfile, Farmhand, Player, Seed, SeedRarity
from .microgames import MicroGameResult, split_skim, sum_to_ten


@dataclass
class GrowSession:
    """Tracks an active grower session inside a greenhouse."""

    session_id: int
    player_address: str
    district_id: int
    seed: Seed
    greenhouse_owner: str
    staked_energy: float
    start_block: int
    last_harvest_block: int
    bluff: BluffProfile
    pending_rewards: float = 0.0
    uptime_blocks: int = 0
    push_streak: int = 0
    is_raided: bool = False
    hidden_until: Optional[int] = None
    active_farmhand: Optional[Farmhand] = None

    def uptime_days(self, blocks_per_day: int) -> float:
        return self.uptime_blocks / max(blocks_per_day, 1)


@dataclass
class BreedingSession:
    """Tracks breeding progress between two seeds."""

    session_id: int
    player_address: str
    district_id: int
    greenhouse_owner: str
    seed_a: Seed
    seed_b: Seed
    start_block: int
    court_duration: int
    nurture_duration: int
    progress_blocks: int = 0
    stage: str = "court"
    is_raided: bool = False
    hidden_until: Optional[int] = None
    result_seed: Optional[Seed] = None

    @property
    def is_complete(self) -> bool:
        return self.result_seed is not None

    def advance(self, blocks: int) -> None:
        self.progress_blocks += blocks
        if self.stage == "court" and self.progress_blocks >= self.court_duration:
            self.stage = "nurture"
            self.progress_blocks = 0
        elif self.stage == "nurture" and self.progress_blocks >= self.nurture_duration:
            self.stage = "complete"


@dataclass
class HeistAttempt:
    """Records pending heist resolution."""

    attempt_id: int
    hound: str
    district_id: int
    target_grow_session: Optional[GrowSession]
    target_breeding_session: Optional[BreedingSession]
    microgame: MicroGame
    hound_commit: Sequence[int]
    result: Optional[MicroGameResult] = None


class GameState:
    """Mutable state for running Verdant."""

    def __init__(self, seed: Optional[int] = None) -> None:
        self.blocks_per_day: int = BLOCKS_PER_DAY
        self.emission_schedule = EmissionSchedule(self.blocks_per_day)
        self.districts: Dict[int, District] = {d.district_id: d for d in generate_districts()}
        self.players: Dict[str, Player] = {}
        self.grow_sessions: Dict[int, GrowSession] = {}
        self.breeding_sessions: Dict[int, BreedingSession] = {}
        self.heist_attempts: Dict[int, HeistAttempt] = {}
        self.current_block: int = 0
        self._session_counter: int = 1
        self._heist_counter: int = 1
        self._rng = random.Random(seed)
        self.event_log: List[str] = []
        self._active_sessions_by_greenhouse: Dict[Tuple[int, str], List[int]] = {}

    # ------------------------------------------------------------------
    # Player registration and asset provisioning
    # ------------------------------------------------------------------
    def register_player(self, player: Player) -> None:
        self.players[player.address] = player
        self.event_log.append(f"Player {player.address} joined as {player.role.value}")

    def grant_seed(self, player_address: str, seed: Seed) -> None:
        player = self.players[player_address]
        player.add_seed(seed)
        self.event_log.append(f"Granted seed {seed.name} ({seed.rarity.value}) to {player_address}")

    def assign_land(self, player_address: str, district_id: int) -> None:
        district = self.districts[district_id]
        district.register_landowner(player_address)
        self.event_log.append(f"{player_address} claimed land in District {district_id}")

    # ------------------------------------------------------------------
    # Structures
    # ------------------------------------------------------------------
    def build_structure(self, player_address: str, district_id: int, structure: StructureType, upgrade: bool = False) -> None:
        player = self.players[player_address]
        district = self.districts[district_id]
        cost_key = f"{structure.value}_upgrade" if upgrade else f"{structure.value}_build"
        fees = {
            StructureType.GREENHOUSE: district.greenhouse_fees,
            StructureType.HYDRO_SPA: district.hydro_spa_fees,
            StructureType.SAFEHOUSE: district.safehouse_fees,
        }[structure]
        total_verd_needed = VERD_COSTS[cost_key] + fees.total()
        if player.inventory.verd < total_verd_needed:
            raise ValueError("insufficient $VERD to build or upgrade structure")
        resource_costs = RESOURCE_BUILD_COSTS.get(structure, {})
        if resource_costs and not player.inventory.can_afford_resources(resource_costs):
            raise ValueError("insufficient resources for build")
        player.inventory.verd -= VERD_COSTS[cost_key]
        if resource_costs:
            player.inventory.deduct_resources(resource_costs)
        if structure is StructureType.GREENHOUSE:
            greenhouse = district.ensure_greenhouse(player_address)
            if upgrade:
                greenhouse.upgrade()
        elif structure is StructureType.HYDRO_SPA:
            spa = district.ensure_hydro_spa(player_address)
            if upgrade:
                spa.upgrade()
        else:
            safehouse = district.ensure_safehouse(player_address)
            if upgrade:
                safehouse.upgrade()
        usage_fee = district.collect_structure_fee(player_address, structure)
        player.inventory.verd -= usage_fee
        self.event_log.append(f"{player_address} {'upgraded' if upgrade else 'built'} {structure.value} in District {district_id}")

    # ------------------------------------------------------------------
    # Grow loop utilities
    # ------------------------------------------------------------------
    def plant_seed(self, player_address: str, district_id: int, seed: Seed, staked_energy: float, greenhouse_owner: Optional[str] = None) -> GrowSession:
        player = self.players[player_address]
        if player.role is not Role.GROWER:
            raise ValueError("only growers can plant seeds")
        player.spend_energy(staked_energy + ENERGY_COSTS["plant"])
        if seed not in player.seeds:
            raise ValueError("seed not owned by player")
        district = self.districts[district_id]
        greenhouse_owner = greenhouse_owner or player_address
        greenhouse = district.ensure_greenhouse(greenhouse_owner)
        active_sessions = self._active_sessions_by_greenhouse.setdefault((district_id, greenhouse_owner), [])
        if len(active_sessions) >= greenhouse.slots:
            raise ValueError("greenhouse is at capacity")
        fees = district.greenhouse_fees
        if fees.total() > 0 and player.inventory.verd < fees.total():
            raise ValueError("insufficient $VERD for greenhouse fee")
        usage_fee = district.collect_structure_fee(greenhouse_owner, StructureType.GREENHOUSE)
        player.inventory.verd -= usage_fee
        player.consume_seed(seed)
        session_id = self._session_counter
        self._session_counter += 1
        bluff = player.historical_bluff_profile or BluffProfile()
        session = GrowSession(
            session_id=session_id,
            player_address=player_address,
            district_id=district_id,
            seed=seed,
            greenhouse_owner=greenhouse_owner,
            staked_energy=staked_energy,
            start_block=self.current_block,
            last_harvest_block=self.current_block,
            bluff=bluff,
        )
        self.grow_sessions[session_id] = session
        active_sessions.append(session_id)
        self.event_log.append(
            f"{player_address} planted {seed.name} in District {district_id} (session {session_id})"
        )
        return session

    def _greenhouse_efficiency(self, district: District, session: GrowSession) -> float:
        greenhouse = district.get_greenhouse(session.greenhouse_owner)
        bonus = greenhouse.efficiency_bonus if greenhouse else 0.0
        return 1.0 + bonus

    def _district_modifier(self, district: District) -> float:
        terrain = district.terrain
        average = (terrain.leaf + terrain.timber + terrain.stone + terrain.water) / 4
        return 1.0 + (average - 3.0) * 0.05

    def _uptime_modifier(self, session: GrowSession) -> float:
        uptime_days = session.uptime_days(self.blocks_per_day)
        midpoint = PUSH_CURVE_MIDPOINT_DAYS
        k = PUSH_CURVE_STEEPNESS
        logistic = 1 / (1 + math.exp(-k * (uptime_days - midpoint)))
        return 1.0 + (PUSH_CURVE_MAX_MULTIPLIER - 1.0) * logistic

    def grow_power(self, session: GrowSession) -> float:
        district = self.districts[session.district_id]
        return (
            session.seed.base_grow_power()
            * self._greenhouse_efficiency(district, session)
            * self._district_modifier(district)
            * self._uptime_modifier(session)
        )

    def push_harvest(self, session_id: int) -> None:
        session = self.grow_sessions[session_id]
        player = self.players[session.player_address]
        player.spend_energy(ENERGY_COSTS["push"])
        session.push_streak += 1
        session.uptime_blocks += int(self.blocks_per_day * 0.2)
        self.event_log.append(f"Session {session_id} pushed harvest (streak {session.push_streak})")

    def harvest(self, session_id: int) -> float:
        session = self.grow_sessions[session_id]
        if session.is_raided:
            raise ValueError("cannot harvest a raided session")
        player = self.players[session.player_address]
        player.spend_energy(ENERGY_COSTS["harvest"])
        district = self.districts[session.district_id]
        weather_multiplier = district.weather.harvest_multiplier
        payout = session.pending_rewards * weather_multiplier
        payout = district.apply_tax(payout)
        player.inventory.verd += payout
        session.pending_rewards = 0.0
        session.uptime_blocks = 0
        session.push_streak = 0
        session.last_harvest_block = self.current_block
        self.event_log.append(
            f"{player.address} harvested session {session.session_id} for {payout:.2f} $VERD"
        )
        return payout

    # ------------------------------------------------------------------
    # Hound interactions
    # ------------------------------------------------------------------
    def queue_heist(self, hound_address: str, session_id: Optional[int], breeding_id: Optional[int], choices: Sequence[int]) -> HeistAttempt:
        hound = self.players[hound_address]
        if hound.role is not Role.HOUND:
            raise ValueError("only hounds can heist")
        hound.spend_energy(ENERGY_COSTS["heist"])
        district_id: int
        target_session: Optional[GrowSession] = None
        target_breeding: Optional[BreedingSession] = None
        if session_id is not None:
            target_session = self.grow_sessions[session_id]
            district_id = target_session.district_id
        elif breeding_id is not None:
            target_breeding = self.breeding_sessions[breeding_id]
            district_id = target_breeding.district_id
        else:
            raise ValueError("heist must target a grow or breeding session")
        district = self.districts[district_id]
        energy_tax = district.defense.hound_energy_tax
        if energy_tax:
            extra = ENERGY_COSTS["heist"] * energy_tax
            hound.spend_energy(extra)
        fee = VERD_COSTS["heist_fee"]
        if hound.inventory.verd < fee:
            raise ValueError("insufficient $VERD for heist fee")
        hound.inventory.verd -= fee
        microgame_key = district.weather.microgame
        microgame = MicroGame(microgame_key)
        attempt_id = self._heist_counter
        self._heist_counter += 1
        attempt = HeistAttempt(
            attempt_id=attempt_id,
            hound=hound_address,
            district_id=district_id,
            target_grow_session=target_session,
            target_breeding_session=target_breeding,
            microgame=microgame,
            hound_commit=choices,
        )
        self.heist_attempts[attempt_id] = attempt
        self.event_log.append(
            f"{hound_address} queued heist {attempt_id} in District {district_id}"
        )
        return attempt

    def resolve_heists(self) -> None:
        for attempt in list(self.heist_attempts.values()):
            if attempt.target_grow_session:
                session = attempt.target_grow_session
                result = self._resolve_microgame(session.bluff, attempt)
                attempt.result = result
                self._apply_heist_result(attempt, session, None)
            elif attempt.target_breeding_session:
                breeding = attempt.target_breeding_session
                assert breeding is not None
                bluff = self.players[breeding.player_address].historical_bluff_profile or BluffProfile()
                result = self._resolve_microgame(bluff, attempt)
                attempt.result = result
                self._apply_heist_result(attempt, None, breeding)
            del self.heist_attempts[attempt.attempt_id]

    def _resolve_microgame(self, bluff: BluffProfile, attempt: HeistAttempt) -> MicroGameResult:
        if attempt.microgame is MicroGame.SPLIT_SKIM:
            bool_choices = [bool(choice) for choice in attempt.hound_commit[:3]]
            return split_skim(bluff, bool_choices)
        picks = [max(1, min(int(choice), 9)) for choice in attempt.hound_commit[:3]]
        return sum_to_ten(bluff, picks)

    def _apply_heist_result(self, attempt: HeistAttempt, session: Optional[GrowSession], breeding: Optional[BreedingSession]) -> None:
        result = attempt.result
        assert result is not None
        hound = self.players[attempt.hound]
        district = self.districts[attempt.district_id]
        if session and not session.is_raided:
            total = session.pending_rewards
            hound_reward = total * result.hound_share
            grower_reward = total * result.grower_share
            burned = total * result.burned
            hound.inventory.verd += hound_reward
            session.pending_rewards = grower_reward
            session.is_raided = result.hound_share > result.grower_share
            district.tax_bank += burned
            note = f"Heist {attempt.attempt_id} vs session {session.session_id}: hound {hound_reward:.2f}, grower {grower_reward:.2f}"
        elif breeding and not breeding.is_raided:
            reward = (breeding.seed_a.base_grow_power() + breeding.seed_b.base_grow_power()) * 5
            hound_reward = reward * result.hound_share
            hound.inventory.verd += hound_reward
            breeding.is_raided = result.hound_share >= 0.5
            note = f"Heist {attempt.attempt_id} vs breeding {breeding.session_id}: hound {hound_reward:.2f}"
        else:
            note = f"Heist {attempt.attempt_id} fizzled"
        self.event_log.append(note)

    # ------------------------------------------------------------------
    # Breeding
    # ------------------------------------------------------------------
    def start_breeding(self, player_address: str, district_id: int, seed_a: Seed, seed_b: Seed, greenhouse_owner: Optional[str] = None) -> BreedingSession:
        player = self.players[player_address]
        if seed_a not in player.seeds or seed_b not in player.seeds:
            raise ValueError("player must own both seeds")
        player.spend_energy(ENERGY_COSTS["breed"])
        if player.inventory.verd < VERD_COSTS["breed"]:
            raise ValueError("insufficient $VERD for breeding")
        resource_costs = {
            Resource.LEAF: 200,
            Resource.WATER: 200,
            Resource.STONE: 120,
        }
        if not player.inventory.can_afford_resources(resource_costs):
            raise ValueError("insufficient resources for breeding")
        player.inventory.verd -= VERD_COSTS["breed"]
        player.inventory.deduct_resources(resource_costs)
        greenhouse_owner = greenhouse_owner or player_address
        district = self.districts[district_id]
        district.ensure_greenhouse(greenhouse_owner)
        player.consume_seed(seed_a)
        player.consume_seed(seed_b)
        session_id = self._session_counter
        self._session_counter += 1
        rarity_mod = (seed_a.base_grow_power() + seed_b.base_grow_power()) / 50
        court = int(self.blocks_per_day * max(0.5, 1.5 - rarity_mod))
        nurture = int(self.blocks_per_day * max(0.5, 1.0 + rarity_mod))
        breeding = BreedingSession(
            session_id=session_id,
            player_address=player_address,
            district_id=district_id,
            greenhouse_owner=greenhouse_owner,
            seed_a=seed_a,
            seed_b=seed_b,
            start_block=self.current_block,
            court_duration=court,
            nurture_duration=nurture,
        )
        self.breeding_sessions[session_id] = breeding
        self.event_log.append(
            f"{player_address} started breeding session {session_id} in District {district_id}"
        )
        return breeding

    def claim_breeding(self, session_id: int) -> Seed:
        breeding = self.breeding_sessions[session_id]
        if breeding.stage != "complete" or breeding.result_seed is None:
            raise ValueError("breeding not complete")
        player = self.players[breeding.player_address]
        player.add_seed(breeding.result_seed)
        del self.breeding_sessions[session_id]
        self.event_log.append(
            f"{player.address} claimed offspring seed {breeding.result_seed.name}"
        )
        return breeding.result_seed

    # ------------------------------------------------------------------
    # Movement and energy
    # ------------------------------------------------------------------
    def travel(self, player_address: str, district_id: int) -> None:
        player = self.players[player_address]
        if player.location == district_id:
            return
        player.spend_energy(ENERGY_COSTS["travel"])
        if player.inventory.verd < VERD_COSTS["travel"]:
            raise ValueError("insufficient $VERD to travel")
        player.inventory.verd -= VERD_COSTS["travel"]
        player.location = district_id
        self.event_log.append(f"{player_address} travelled to District {district_id}")

    # ------------------------------------------------------------------
    # Time advancement
    # ------------------------------------------------------------------
    def advance_blocks(self, blocks: int = 1) -> None:
        for _ in range(blocks):
            self.current_block += 1
            for player in self.players.values():
                player.gain_energy(0.05)
                player.tick_cooldowns()
            total_gp = sum(
                self.grow_power(session)
                for session in self.grow_sessions.values()
                if not session.is_raided
            )
            emission = self.emission_schedule.rate_for_block(self.current_block)
            if total_gp > 0 and emission > 0:
                for session in self.grow_sessions.values():
                    if session.is_raided:
                        continue
                    share = self.grow_power(session) / total_gp
                    session.pending_rewards += emission * share
                    session.uptime_blocks += 1
            for breeding in self.breeding_sessions.values():
                if breeding.stage != "complete" and not breeding.is_raided:
                    breeding.advance(1)
                    if breeding.stage == "complete" and breeding.result_seed is None:
                        breeding.result_seed = self._roll_offspring(breeding)
            if self.current_block % self.blocks_per_day == 0:
                self._advance_daily()

    def _advance_daily(self) -> None:
        for district in self.districts.values():
            district.rotate_weather(self._rng)
            resources = district.produce_resources()
            if district.landowners:
                share = 1 / len(district.landowners)
                for owner in district.landowners:
                    player = self.players.get(owner)
                    if not player:
                        continue
                    for res, amount in resources.items():
                        player.inventory.add_resource(res, amount * share)
        self.event_log.append(f"Day advanced to block {self.current_block}")

    def _roll_offspring(self, breeding: BreedingSession) -> Seed:
        combined_gp = breeding.seed_a.base_grow_power() + breeding.seed_b.base_grow_power()
        rarity_roll = self._rng.random() * combined_gp
        if rarity_roll > 80:
            rarity = SeedRarity.LEGENDARY
        elif rarity_roll > 60:
            rarity = SeedRarity.EPIC
        elif rarity_roll > 40:
            rarity = SeedRarity.RARE
        elif rarity_roll > 20:
            rarity = SeedRarity.UNCOMMON
        else:
            rarity = SeedRarity.COMMON
        name = f"Hybrid-{breeding.session_id}"
        return Seed(name=name, rarity=rarity, generation=max(breeding.seed_a.generation, breeding.seed_b.generation) + 1)

