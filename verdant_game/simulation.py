"""High level helpers to run example Verdant sessions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from .constants import BLOCKS_PER_DAY, Resource, Role, SeedRarity, StructureType
from .entities import Player, Seed
from .state import GameState


@dataclass
class SimulationReport:
    """Stores metrics from a simulation run."""

    total_blocks: int
    grower_rewards: Dict[str, float]
    hound_rewards: Dict[str, float]
    tax_banks: Dict[int, float]


class Simulation:
    """Convenience wrapper to setup testbed game state."""

    def __init__(self) -> None:
        self.state = GameState(seed=42)
        self._seed_default_players()

    def _seed_default_players(self) -> None:
        grower = Player(address="grower_1", role=Role.GROWER, energy=150, max_energy=150)
        hound = Player(address="hound_1", role=Role.HOUND, energy=150, max_energy=150)
        grower.inventory.verd = 10000
        hound.inventory.verd = 5000
        for resource in Resource:
            grower.inventory.add_resource(resource, 5000)
        self.state.register_player(grower)
        self.state.register_player(hound)
        self.state.assign_land(grower.address, 1)
        self.state.grant_seed(grower.address, Seed(name="Nova Kush", rarity=SeedRarity.RARE))
        self.state.grant_seed(grower.address, Seed(name="Sky Lotus", rarity=SeedRarity.EPIC))
        self.state.build_structure(grower.address, 1, StructureType.GREENHOUSE)
        self.state.build_structure(grower.address, 1, StructureType.GREENHOUSE, upgrade=True)
        self.state.build_structure(grower.address, 1, StructureType.HYDRO_SPA)

    def run_basic_cycle(self, blocks: int = BLOCKS_PER_DAY * 3) -> SimulationReport:
        grower = self.state.players["grower_1"]
        seed = next(iter(grower.seeds))
        session = self.state.plant_seed(grower.address, district_id=1, seed=seed, staked_energy=20)
        self.state.advance_blocks(blocks)
        if session.session_id in self.state.grow_sessions:
            self.state.queue_heist("hound_1", session_id=session.session_id, breeding_id=None, choices=[1, 0, 1])
            self.state.resolve_heists()
        if not session.is_raided:
            self.state.harvest(session.session_id)
        return SimulationReport(
            total_blocks=self.state.current_block,
            grower_rewards={addr: player.inventory.verd for addr, player in self.state.players.items() if player.role is Role.GROWER},
            hound_rewards={addr: player.inventory.verd for addr, player in self.state.players.items() if player.role is Role.HOUND},
            tax_banks={district_id: district.tax_bank for district_id, district in self.state.districts.items()},
        )


def run_demo() -> SimulationReport:
    sim = Simulation()
    return sim.run_basic_cycle()
