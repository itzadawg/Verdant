"""Emission schedule modelling."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, List

from .constants import BLOCKS_PER_DAY


@dataclass
class EmissionEpoch:
    """Defines an emission rate for a range of blocks."""

    start_block: int
    end_block: int
    verd_per_block: float

    def contains(self, block: int) -> bool:
        return self.start_block <= block < self.end_block


class EmissionSchedule:
    """Implements the halving schedule followed by a tail emission."""

    def __init__(self, blocks_per_day: int = BLOCKS_PER_DAY):
        self.blocks_per_day = blocks_per_day
        self.epochs: List[EmissionEpoch] = self._build_epochs()

    def _build_epochs(self) -> List[EmissionEpoch]:
        epochs: List[EmissionEpoch] = []
        current_rate = 100.0
        block = 0
        seven_days = self.blocks_per_day * 7
        for _ in range(8):
            epoch = EmissionEpoch(block, block + seven_days, current_rate)
            epochs.append(epoch)
            block += seven_days
            current_rate /= 2
        tail_length = self.blocks_per_day * 7 * 18  # 18 weeks tail
        epochs.append(EmissionEpoch(block, block + tail_length, 5.0))
        epochs.append(EmissionEpoch(block + tail_length, block + tail_length, 0.0))
        return epochs

    def rate_for_block(self, block: int) -> float:
        for epoch in self.epochs:
            if epoch.contains(block):
                return epoch.verd_per_block
        return 0.0

    def total_emitted_until(self, block: int) -> float:
        total = 0.0
        for epoch in self.epochs:
            if block >= epoch.end_block:
                total += (epoch.end_block - epoch.start_block) * epoch.verd_per_block
            else:
                total += max(0, block - epoch.start_block) * epoch.verd_per_block
                break
        return total

    def iter_blocks(self, start: int = 0) -> Iterator[float]:
        block = start
        while True:
            yield self.rate_for_block(block)
            block += 1
