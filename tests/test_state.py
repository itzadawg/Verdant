from verdant_game.constants import Resource, Role, SeedRarity, StructureType
from verdant_game.entities import Player, Seed
from verdant_game.state import GameState


def setup_game_state() -> GameState:
    state = GameState(seed=1)
    grower = Player(address="grower", role=Role.GROWER, energy=200, max_energy=200)
    hound = Player(address="hound", role=Role.HOUND, energy=200, max_energy=200)
    grower.inventory.verd = 10000
    hound.inventory.verd = 10000
    for resource in Resource:
        grower.inventory.add_resource(resource, 5000)
        hound.inventory.add_resource(resource, 5000)
    state.register_player(grower)
    state.register_player(hound)
    state.assign_land("grower", 1)
    state.grant_seed("grower", Seed("Seed A", SeedRarity.RARE))
    state.build_structure("grower", 1, StructureType.GREENHOUSE)
    return state


def test_grow_power_increases_with_uptime():
    state = setup_game_state()
    grower = state.players["grower"]
    seed = grower.seeds[0]
    session = state.plant_seed("grower", district_id=1, seed=seed, staked_energy=20)
    gp_initial = state.grow_power(session)
    state.advance_blocks(state.blocks_per_day)
    gp_after = state.grow_power(session)
    assert gp_after > gp_initial


def test_harvest_resets_pending_rewards():
    state = setup_game_state()
    seed = state.players["grower"].seeds[0]
    session = state.plant_seed("grower", 1, seed, staked_energy=20)
    state.advance_blocks(state.blocks_per_day // 2)
    pending_before = session.pending_rewards
    balance_before = state.players["grower"].inventory.verd
    payout = state.harvest(session.session_id)
    assert payout > 0
    assert session.pending_rewards == 0
    assert state.players["grower"].inventory.verd > balance_before
    assert pending_before > 0


def test_heist_transfers_value_to_hound():
    state = setup_game_state()
    seed = state.players["grower"].seeds[0]
    session = state.plant_seed("grower", 1, seed, staked_energy=20)
    state.advance_blocks(state.blocks_per_day // 2)
    initial_hound_balance = state.players["hound"].inventory.verd
    attempt = state.queue_heist("hound", session_id=session.session_id, breeding_id=None, choices=[1, 1, 1])
    state.resolve_heists()
    assert attempt.result is not None
    assert state.players["hound"].inventory.verd != initial_hound_balance
