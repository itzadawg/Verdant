"""District, structure, and economy modelling."""
from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set

from .constants import (
    DEFAULT_TERRAIN,
    DISTRICT_COUNT,
    MicroGame,
    Resource,
    StructureType,
    TerrainProfile,
    Weather,
    DEFENSE_MULTIPLIERS,
    PROTOCOL_FEE_BURN_RATIO,
    PROTOCOL_FEE_DISTRICT_RATIO,
)


@dataclass
class StructureFees:
    """Fee distribution model for structure usage."""

    protocol_fee: float
    owner_surcharge: float

    def total(self) -> float:
        return self.protocol_fee + self.owner_surcharge


@dataclass
class Greenhouse:
    """Grower-oriented structure supporting seed slots and boosts."""

    owner: str
    level: int = 1
    base_slots: int = 1
    efficiency_bonus: float = 0.0
    cooldown_reduction: float = 0.0

    @property
    def slots(self) -> int:
        return self.base_slots + (1 if self.level >= 3 else 0)

    def upgrade(self) -> None:
        self.level += 1
        self.efficiency_bonus += 0.05
        self.cooldown_reduction += 0.02


@dataclass
class HydroSpa:
    """Energy recharge structure."""

    owner: str
    level: int = 1
    filled_mode: bool = True
    recharge_rate: float = 5.0
    burst_energy: float = 30.0
    burst_stock: int = 0

    def toggle_mode(self) -> None:
        self.filled_mode = not self.filled_mode

    def upgrade(self) -> None:
        self.level += 1
        self.recharge_rate += 2.5
        self.burst_energy += 5


@dataclass
class Safehouse:
    """Hound structure improving raid throughput."""

    owner: str
    level: int = 1
    kick_priority: float = 0.0
    cooldown_reduction: float = 0.1

    def upgrade(self) -> None:
        self.level += 1
        self.kick_priority += 0.1
        self.cooldown_reduction += 0.05


@dataclass
class DefenseSilo:
    """Tracks community funded defense level."""

    level: int = 1
    contribution_pool: float = 0.0

    def apply_contribution(self, amount: float) -> None:
        self.contribution_pool += amount
        threshold = 1000 * self.level
        if self.contribution_pool >= threshold and self.level < 4:
            self.contribution_pool -= threshold
            self.level += 1

    def sabotage(self, amount: float) -> None:
        self.contribution_pool = max(0.0, self.contribution_pool - amount)
        if amount > 100 and self.level > 1:
            self.level -= 1

    @property
    def hound_energy_tax(self) -> float:
        return DEFENSE_MULTIPLIERS[self.level]


@dataclass
class DistrictEconomy:
    """Tracks fees collected for a district."""

    burned: float = 0.0
    rewards_pool: float = 0.0

    def route_fee(self, amount: float) -> None:
        self.burned += amount * PROTOCOL_FEE_BURN_RATIO
        self.rewards_pool += amount * PROTOCOL_FEE_DISTRICT_RATIO


@dataclass
class District:
    """A playable district in Verdant."""

    district_id: int
    terrain: TerrainProfile = DEFAULT_TERRAIN
    weather: Weather = Weather.SUNNY
    defense: DefenseSilo = field(default_factory=DefenseSilo)
    tax_rate: float = 0.1
    greenhouse_fees: StructureFees = field(default_factory=lambda: StructureFees(10.0, 2.0))
    hydro_spa_fees: StructureFees = field(default_factory=lambda: StructureFees(8.0, 2.0))
    safehouse_fees: StructureFees = field(default_factory=lambda: StructureFees(5.0, 1.5))
    greenhouses: Dict[str, Greenhouse] = field(default_factory=dict)
    hydro_spas: Dict[str, HydroSpa] = field(default_factory=dict)
    safehouses: Dict[str, Safehouse] = field(default_factory=dict)
    landowners: Set[str] = field(default_factory=set)
    economy: DistrictEconomy = field(default_factory=DistrictEconomy)
    tax_bank: float = 0.0

    def set_weather(self, weather: Weather) -> None:
        self.weather = weather

    def microgame(self) -> MicroGame:
        return MicroGame(self.weather.microgame)

    def register_landowner(self, owner: str) -> None:
        self.landowners.add(owner)

    def get_greenhouse(self, owner: str) -> Optional[Greenhouse]:
        return self.greenhouses.get(owner)

    def ensure_greenhouse(self, owner: str) -> Greenhouse:
        greenhouse = self.greenhouses.get(owner)
        if greenhouse is None:
            greenhouse = self.greenhouses[owner] = Greenhouse(owner=owner)
        return greenhouse

    def ensure_hydro_spa(self, owner: str) -> HydroSpa:
        spa = self.hydro_spas.get(owner)
        if spa is None:
            spa = self.hydro_spas[owner] = HydroSpa(owner=owner)
        return spa

    def ensure_safehouse(self, owner: str) -> Safehouse:
        safehouse = self.safehouses.get(owner)
        if safehouse is None:
            safehouse = self.safehouses[owner] = Safehouse(owner=owner)
        return safehouse

    def apply_tax(self, amount: float) -> float:
        taxed = amount * self.tax_rate
        self.tax_bank += taxed
        return amount - taxed

    def collect_structure_fee(self, owner: str, structure_type: StructureType) -> float:
        fees = {
            StructureType.GREENHOUSE: self.greenhouse_fees,
            StructureType.HYDRO_SPA: self.hydro_spa_fees,
            StructureType.SAFEHOUSE: self.safehouse_fees,
        }[structure_type]
        total = fees.total()
        self.economy.route_fee(fees.protocol_fee)
        if owner not in self.landowners:
            self.tax_bank += fees.owner_surcharge
        return total

    def rotate_weather(self, rng: random.Random) -> None:
        weights = {
            Weather.SUNNY: 0.4,
            Weather.CLOUDY: 0.35,
            Weather.RAINY: 0.25,
        }
        choices = list(weights.keys())
        probabilities = [weights[w] for w in choices]
        total = sum(probabilities)
        normalized = [p / total for p in probabilities]
        self.weather = rng.choices(choices, normalized)[0]

    def produce_resources(self) -> Dict[Resource, float]:
        baseline = self.terrain.as_dict()
        multiplier = self.weather.harvest_multiplier
        return {res: amount * multiplier for res, amount in baseline.items()}


def generate_districts() -> List[District]:
    """Generate the default 101 districts with cyclic weather patterns."""

    districts: List[District] = []
    cycle = itertools.cycle([Weather.SUNNY, Weather.CLOUDY, Weather.RAINY])
    for i in range(DISTRICT_COUNT):
        district = District(district_id=i + 1)
        district.weather = next(cycle)
        districts.append(district)
    return districts
