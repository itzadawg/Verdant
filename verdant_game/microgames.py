"""Raid microgames used in Verdant."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .entities import BluffProfile


@dataclass
class MicroGameResult:
    """Outcome of a microgame round."""

    grower_share: float
    hound_share: float
    burned: float
    notes: str


def split_skim(bluff: BluffProfile, hound_choices: Sequence[bool]) -> MicroGameResult:
    """Resolve the Split/Skim prisoner dilemma inspired game."""

    grower = 0.0
    hound = 0.0
    burned = 0.0
    rounds = []
    for round_index, hound_choice in enumerate(hound_choices):
        split_probability = bluff.split_probabilities[min(round_index, len(bluff.split_probabilities) - 1)]
        grower_choice_is_split = split_probability >= 0.5
        if grower_choice_is_split and not hound_choice:
            grower += 0.4
            hound += 0.4
            burned += 0.2
            rounds.append(("split", "split"))
        elif grower_choice_is_split and hound_choice:
            hound += 0.6
            burned += 0.4
            rounds.append(("split", "skim"))
        elif not grower_choice_is_split and not hound_choice:
            grower += 0.55
            burned += 0.45
            rounds.append(("skim", "split"))
        else:
            grower += 0.2
            hound += 0.5
            burned += 0.3
            rounds.append(("skim", "skim"))
    notoriety_bias = sum(hound_choices) * 0.05
    hound += notoriety_bias
    burned += notoriety_bias / 2
    total = grower + hound + burned
    if total > 0:
        grower /= total
        hound /= total
        burned /= total
    notes = ", ".join(f"Round {i+1}: grower={g}, hound={h}" for i, (g, h) in enumerate(rounds))
    return MicroGameResult(grower_share=grower, hound_share=hound, burned=burned, notes=notes)


def sum_to_ten(bluff: BluffProfile, hound_picks: Sequence[int]) -> MicroGameResult:
    """Resolve the Sum-to-Ten inspired game."""

    grower = 0.0
    hound = 0.0
    burned = 0.0
    rounds_summary = []
    for round_index, hound_pick in enumerate(hound_picks):
        bias = bluff.sum_to_ten_bias[min(round_index, len(bluff.sum_to_ten_bias) - 1)]
        total = bias + hound_pick
        if total <= 10:
            split_ratio = bias / max(total, 1)
            grower += 0.5 * split_ratio
            hound += 0.5 * (1 - split_ratio)
            rounds_summary.append(f"<=10 split ({bias}+{hound_pick})")
        else:
            burned += 0.6
            hound += 0.3
            rounds_summary.append(f">10 bust ({bias}+{hound_pick})")
    notoriety = sum(hound_picks) / (len(hound_picks) * 9)
    hound += notoriety * 0.2
    burned += notoriety * 0.1
    total = grower + hound + burned
    if total > 0:
        grower /= total
        hound /= total
        burned /= total
    return MicroGameResult(grower_share=grower, hound_share=hound, burned=burned, notes=", ".join(rounds_summary))
