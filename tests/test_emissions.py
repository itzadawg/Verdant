from verdant_game.emissions import EmissionSchedule


def test_emission_halving_progression():
    schedule = EmissionSchedule(blocks_per_day=10)
    assert schedule.rate_for_block(0) == 100
    assert schedule.rate_for_block(70) == 50
    assert schedule.rate_for_block(140) == 25


def test_tail_epoch_rate():
    schedule = EmissionSchedule(blocks_per_day=10)
    # After 8 epochs -> block 560.
    assert schedule.rate_for_block(560) == 5
    assert schedule.rate_for_block(560 + 10 * 7 * 18) == 0
