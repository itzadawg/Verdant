"""Entity definitions used by the Verdant game."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .constants import Resource, Role, SeedRarity


RARITY_BASE_GP: Dict[SeedRarity, int] = {
    SeedRarity.COMMON: 10,
    SeedRarity.UNCOMMON: 16,
    SeedRarity.RARE: 24,
    SeedRarity.EPIC: 36,
    SeedRarity.LEGENDARY: 54,
}


RARITY_BREED_COST_MODIFIER: Dict[SeedRarity, float] = {
    SeedRarity.COMMON: 1.0,
    SeedRarity.UNCOMMON: 1.2,
    SeedRarity.RARE: 1.5,
    SeedRarity.EPIC: 1.9,
    SeedRarity.LEGENDARY: 2.5,
}


@dataclass
class Seed:
    """A seed that can be planted in a greenhouse."""

    name: str
    rarity: SeedRarity
    generation: int = 0

    def base_grow_power(self) -> int:
        return RARITY_BASE_GP[self.rarity]


@dataclass
class Farmhand:
    """Consumables that accelerate or cloak sessions."""

    name: str
    effect: str  # "speed", "energy", "cloak"
    potency: float
    duration_blocks: int


@dataclass
class Inventory:
    """Container tracking balances for a player."""

    verd: float = 0.0
    resources: Dict[Resource, float] = field(default_factory=lambda: {r: 0.0 for r in Resource})

    def add_resource(self, resource: Resource, amount: float) -> None:
        self.resources[resource] += amount

    def remove_resource(self, resource: Resource, amount: float) -> None:
        if self.resources[resource] < amount:
            raise ValueError("insufficient resource")
        self.resources[resource] -= amount

    def can_afford_resources(self, costs: Dict[Resource, float]) -> bool:
        return all(self.resources[res] >= amount for res, amount in costs.items())

    def deduct_resources(self, costs: Dict[Resource, float]) -> None:
        for res, amount in costs.items():
            self.remove_resource(res, amount)


@dataclass
class Player:
    """Representation of an avatar in Verdant."""

    address: str
    role: Role
    generation: int = 0
    energy: float = 100.0
    max_energy: float = 100.0
    notoriety: float = 0.0
    reputation: float = 0.0
    location: int = 1
    inventory: Inventory = field(default_factory=Inventory)
    seeds: List[Seed] = field(default_factory=list)
    farmhands: List[Farmhand] = field(default_factory=list)
    cooldowns: Dict[str, int] = field(default_factory=dict)
    historical_bluff_profile: Optional["BluffProfile"] = None

    def spend_energy(self, amount: float) -> None:
        if self.energy < amount:
            raise ValueError("insufficient energy")
        self.energy -= amount

    def gain_energy(self, amount: float) -> None:
        self.energy = min(self.max_energy, self.energy + amount)

    def apply_cooldown(self, key: str, blocks: int) -> None:
        self.cooldowns[key] = max(self.cooldowns.get(key, 0), blocks)

    def tick_cooldowns(self) -> None:
        expired = []
        for key, value in self.cooldowns.items():
            if value <= 1:
                expired.append(key)
            else:
                self.cooldowns[key] = value - 1
        for key in expired:
            del self.cooldowns[key]

    def add_seed(self, seed: Seed) -> None:
        self.seeds.append(seed)

    def consume_seed(self, seed: Seed) -> None:
        try:
            self.seeds.remove(seed)
        except ValueError as exc:
            raise ValueError("seed not owned") from exc


@dataclass
class BluffProfile:
    """Stores bluff tendencies for raid microgames."""

    split_probabilities: List[float] = field(default_factory=lambda: [0.5, 0.5, 0.5])
    skim_aggression: List[float] = field(default_factory=lambda: [0.5, 0.5, 0.5])
    sum_to_ten_bias: List[int] = field(default_factory=lambda: [4, 4, 4])

    def normalize(self) -> None:
        self.split_probabilities = [min(max(p, 0.0), 1.0) for p in self.split_probabilities]
        self.skim_aggression = [min(max(p, 0.0), 1.0) for p in self.skim_aggression]
        self.sum_to_ten_bias = [min(max(v, 1), 9) for v in self.sum_to_ten_bias]
