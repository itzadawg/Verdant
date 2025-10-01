"""Core constants and enumerations for the Verdant game implementation."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Tuple


class Resource(str, Enum):
    """Off-chain resource types produced by Districts."""

    LEAF = "leaf"
    TIMBER = "timber"
    STONE = "stone"
    WATER = "water"


RESOURCE_ORDER: Tuple["Resource", ...] = (
    Resource.LEAF,
    Resource.TIMBER,
    Resource.STONE,
    Resource.WATER,
)


class Weather(str, Enum):
    """Daily weather state for a District."""

    SUNNY = "sunny"
    CLOUDY = "cloudy"
    RAINY = "rainy"

    @property
    def harvest_multiplier(self) -> float:
        """Return the weather-dependent harvest multiplier."""

        return {
            Weather.SUNNY: 1.2,
            Weather.CLOUDY: 1.0,
            Weather.RAINY: 0.8,
        }[self]

    @property
    def microgame(self) -> str:
        """Return the key for the raid microgame triggered by the weather."""

        return {
            Weather.SUNNY: "split_skim",
            Weather.CLOUDY: "sum_to_ten",
            Weather.RAINY: "sum_to_ten",
        }[self]


class Role(str, Enum):
    """Playable roles."""

    GROWER = "grower"
    HOUND = "hound"


class SeedRarity(str, Enum):
    """Rarity tier for seeds."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


class StructureType(str, Enum):
    """Buildable district structures."""

    GREENHOUSE = "greenhouse"
    HYDRO_SPA = "hydro_spa"
    SAFEHOUSE = "safehouse"


@dataclass(frozen=True)
class TerrainProfile:
    """Static terrain mix describing a District's resource baseline."""

    leaf: int
    timber: int
    stone: int
    water: int

    def as_dict(self) -> Dict[Resource, int]:
        """Return the resource distribution as a dictionary."""

        return {
            Resource.LEAF: self.leaf,
            Resource.TIMBER: self.timber,
            Resource.STONE: self.stone,
            Resource.WATER: self.water,
        }


DISTRICT_COUNT = 101

# Default baseline terrain values loosely inspired by Wolf Game's multi-resource setup.
DEFAULT_TERRAIN = TerrainProfile(leaf=4, timber=3, stone=2, water=3)


class MicroGame(str, Enum):
    """Available raid microgames."""

    SPLIT_SKIM = "split_skim"
    SUM_TO_TEN = "sum_to_ten"


BLOCKS_PER_DAY = 60 * 24  # assume 1 block per minute for the offline simulation

# Energy costs and token burns for primary actions.
ENERGY_COSTS: Dict[str, float] = {
    "plant": 15.0,
    "harvest": 10.0,
    "push": 5.0,
    "travel": 15.0,
    "heist": 25.0,
    "breed": 20.0,
    "sabotage": 20.0,
}

VERD_COSTS: Dict[str, float] = {
    "heist_fee": 200.0,
    "travel": 100.0,
    "greenhouse_build": 2000.0,
    "hydro_spa_build": 2000.0,
    "safehouse_build": 7000.0,
    "greenhouse_upgrade": 1200.0,
    "hydro_spa_upgrade": 1200.0,
    "safehouse_upgrade": 2400.0,
    "seed_pack_base": 300.0,
    "seed_pack_advanced": 1200.0,
    "breed": 500.0,
}

RESOURCE_BUILD_COSTS: Dict[StructureType, Dict[Resource, int]] = {
    StructureType.GREENHOUSE: {
        Resource.STONE: 500,
        Resource.TIMBER: 2000,
    },
    StructureType.HYDRO_SPA: {
        Resource.STONE: 500,
        Resource.WATER: 2500,
    },
    StructureType.SAFEHOUSE: {
        Resource.STONE: 1000,
        Resource.TIMBER: 4000,
    },
}

DEFENSE_MULTIPLIERS = {1: 0.0, 2: 0.05, 3: 0.10, 4: 0.15}

# Sigmoid curve tuning for push-your-luck harvest mechanic.
PUSH_CURVE_MIDPOINT_DAYS = 5.0
PUSH_CURVE_STEEPNESS = 1.2
PUSH_CURVE_MAX_MULTIPLIER = 3.0

# Tax routing derived from litepaper: 80% burn, 20% district rewards.
PROTOCOL_FEE_BURN_RATIO = 0.8
PROTOCOL_FEE_DISTRICT_RATIO = 0.2
