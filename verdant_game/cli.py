"""Simple command line interface for playing the Verdant prototype."""
from __future__ import annotations

import argparse
from typing import List

from .constants import BLOCKS_PER_DAY, Resource, Role, SeedRarity, StructureType
from .entities import Player, Seed
from .state import GameState


class VerdantCLI:
    """Text-based interface for exploring the Verdant gameplay loop."""

    def __init__(self) -> None:
        self.state = GameState(seed=1234)
        self.grower_address = "grower"
        self.hound_address = "hound"
        self._bootstrap_players()

    # ------------------------------------------------------------------
    # Setup helpers
    # ------------------------------------------------------------------
    def _bootstrap_players(self) -> None:
        grower = Player(address=self.grower_address, role=Role.GROWER, energy=180, max_energy=180)
        hound = Player(address=self.hound_address, role=Role.HOUND, energy=180, max_energy=180)
        grower.inventory.verd = 15000
        hound.inventory.verd = 9000
        for resource in Resource:
            grower.inventory.add_resource(resource, 6000)
            hound.inventory.add_resource(resource, 6000)
        self.state.register_player(grower)
        self.state.register_player(hound)
        self.state.assign_land(grower.address, 1)
        self.state.grant_seed(grower.address, Seed(name="Verdant Dawn", rarity=SeedRarity.RARE))
        self.state.grant_seed(grower.address, Seed(name="Shadow Bloom", rarity=SeedRarity.UNCOMMON))
        self.state.grant_seed(grower.address, Seed(name="Solar Kiss", rarity=SeedRarity.EPIC))
        self.state.build_structure(grower.address, 1, StructureType.GREENHOUSE)
        self.state.build_structure(grower.address, 1, StructureType.GREENHOUSE, upgrade=True)
        self.state.build_structure(grower.address, 1, StructureType.HYDRO_SPA)
        self.state.build_structure(hound.address, 1, StructureType.SAFEHOUSE)

    # ------------------------------------------------------------------
    # UI helpers
    # ------------------------------------------------------------------
    def _print_header(self) -> None:
        print("\n=== Verdant Neon Agrocity ===")
        print(f"Current block: {self.state.current_block}")
        district = self.state.districts[1]
        print(f"District 1 weather: {district.weather.value.title()} | Defense Level {district.defense.level}")

    def _print_player_status(self) -> None:
        grower = self.state.players[self.grower_address]
        hound = self.state.players[self.hound_address]
        print("\n-- Grower --")
        print(f"Energy {grower.energy:.1f}/{grower.max_energy} | $VERD {grower.inventory.verd:.2f}")
        print("Resources: " + ", ".join(f"{res.value}:{grower.inventory.resources[res]:.0f}" for res in Resource))
        print("Seeds: " + ", ".join(f"{seed.name}({seed.rarity.value})" for seed in grower.seeds) or "None")
        print("Active sessions: " + ", ".join(
            f"{session.session_id}:{session.seed.name} GP~{self.state.grow_power(session):.1f}"
            for session in self.state.grow_sessions.values()
            if session.player_address == grower.address
        ) or "None")
        print("\n-- Hound --")
        print(f"Energy {hound.energy:.1f}/{hound.max_energy} | $VERD {hound.inventory.verd:.2f}")

    def _print_help(self) -> None:
        print("\nCommands:")
        print("  status                 - show current resources and sessions")
        print("  plant <seed-index>     - plant the indexed seed in District 1")
        print("  push <session-id>      - push your luck for a session")
        print("  harvest <session-id>   - harvest a session")
        print("  breed <idx-a> <idx-b>  - start breeding two seeds")
        print("  heist <session-id>     - perform a heist on a grow session")
        print("  advance <blocks>       - advance the world by blocks")
        print("  log                    - display recent events")
        print("  help                   - show this message")
        print("  quit                   - exit the game")

    def _list_seeds(self) -> List[Seed]:
        grower = self.state.players[self.grower_address]
        for idx, seed in enumerate(grower.seeds):
            print(f"[{idx}] {seed.name} ({seed.rarity.value})")
        return list(grower.seeds)

    def _list_sessions(self) -> None:
        for session in self.state.grow_sessions.values():
            if session.player_address != self.grower_address:
                continue
            weather = self.state.districts[session.district_id].weather
            print(
                f"Session {session.session_id}: {session.seed.name} | Pending {session.pending_rewards:.2f}"
                f" | Weather {weather.value} | Raided? {session.is_raided}"
            )

    def _list_breeding(self) -> None:
        for session in self.state.breeding_sessions.values():
            if session.player_address != self.grower_address:
                continue
            print(
                f"Breed {session.session_id}: stage {session.stage} | progress {session.progress_blocks}/{session.nurture_duration}"
            )

    # ------------------------------------------------------------------
    # Command handlers
    # ------------------------------------------------------------------
    def command_status(self) -> None:
        self._print_header()
        self._print_player_status()
        self._list_sessions()
        self._list_breeding()

    def command_plant(self, seed_index: int) -> None:
        seeds = self._list_seeds()
        if seed_index < 0 or seed_index >= len(seeds):
            print("Invalid seed index")
            return
        seed = seeds[seed_index]
        try:
            session = self.state.plant_seed(self.grower_address, 1, seed, staked_energy=25)
            print(f"Planted {seed.name} -> session {session.session_id}")
        except Exception as exc:  # noqa: BLE001 - interactive handler
            print(f"Failed to plant: {exc}")

    def command_push(self, session_id: int) -> None:
        try:
            self.state.push_harvest(session_id)
            print(f"Session {session_id} push successful")
        except Exception as exc:  # noqa: BLE001
            print(f"Failed to push: {exc}")

    def command_harvest(self, session_id: int) -> None:
        try:
            payout = self.state.harvest(session_id)
            print(f"Harvested {payout:.2f} $VERD from session {session_id}")
        except Exception as exc:  # noqa: BLE001
            print(f"Failed to harvest: {exc}")

    def command_breed(self, idx_a: int, idx_b: int) -> None:
        seeds = self._list_seeds()
        if idx_a >= len(seeds) or idx_b >= len(seeds):
            print("Invalid seed index")
            return
        seed_a = seeds[idx_a]
        seed_b = seeds[idx_b]
        try:
            session = self.state.start_breeding(self.grower_address, 1, seed_a, seed_b)
            print(f"Started breeding session {session.session_id}")
        except Exception as exc:  # noqa: BLE001
            print(f"Failed to breed: {exc}")

    def command_heist(self, session_id: int) -> None:
        try:
            attempt = self.state.queue_heist(self.hound_address, session_id=session_id, breeding_id=None, choices=[1, 0, 1])
            self.state.resolve_heists()
            print(f"Heist {attempt.attempt_id} resolved. Result: {attempt.result}")
        except Exception as exc:  # noqa: BLE001
            print(f"Heist failed: {exc}")

    def command_advance(self, blocks: int) -> None:
        self.state.advance_blocks(blocks)
        print(f"Advanced {blocks} blocks (~{blocks / BLOCKS_PER_DAY:.2f} days)")

    def command_log(self) -> None:
        for entry in self.state.event_log[-20:]:
            print(f"- {entry}")

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        self._print_header()
        self._print_help()
        while True:
            try:
                raw = input("verdant> ").strip()
            except (EOFError, KeyboardInterrupt):  # pragma: no cover - interactive exit
                print("\nExiting Verdant.")
                return
            if not raw:
                continue
            parts = raw.split()
            command = parts[0].lower()
            args = parts[1:]
            if command in {"quit", "exit"}:
                print("Goodbye!")
                return
            if command == "help":
                self._print_help()
                continue
            if command == "status":
                self.command_status()
                continue
            if command == "plant" and args:
                self.command_plant(int(args[0]))
                continue
            if command == "push" and args:
                self.command_push(int(args[0]))
                continue
            if command == "harvest" and args:
                self.command_harvest(int(args[0]))
                continue
            if command == "breed" and len(args) == 2:
                self.command_breed(int(args[0]), int(args[1]))
                continue
            if command == "heist" and args:
                self.command_heist(int(args[0]))
                continue
            if command == "advance" and args:
                self.command_advance(int(args[0]))
                continue
            if command == "log":
                self.command_log()
                continue
            print("Unknown command. Type 'help' for options.")


def main(argv: List[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Verdant text adventure prototype")
    parser.add_argument("--auto", type=int, default=0, help="Advance by N blocks automatically then exit")
    args = parser.parse_args(argv)
    cli = VerdantCLI()
    if args.auto:
        cli.command_status()
        cli.command_advance(args.auto)
        cli.command_status()
        return
    cli.run()


if __name__ == "__main__":  # pragma: no cover
    main()
