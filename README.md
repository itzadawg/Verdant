# Verdant

This repository contains a fully playable Python implementation of the **Verdant** asymmetric PvPvE game described in the litepaper. The codebase models the on-chain economy, off-chain state, and interactive loops for Growers and Hounds. A text-based command line client lets you explore districts, plant seeds, push your luck, trigger heists, and breed new strains.

## Features

- **District simulation** – 101 procedurally generated districts with rotating weather, defense funding, tax routing, and resource generation that flows to landowners.
- **Structures and economy** – Build and upgrade Greenhouses, Hydro Spas, and Safehouses while paying protocol fees, resource costs, and burns that funnel into district rewards.
- **Grower loop** – Stake energy, leverage uptime-based grow power, push harvest risk via a sigmoid curve, and harvest according to weather modifiers.
- **Hound loop** – Travel, pay fees, and resolve asynchronous heists through the Split/Skim and Sum-to-Ten microgames with defense modifiers and notoriety effects.
- **Breeding system** – Combine mature seeds, pay the required $VERD and resources, survive raid windows, and mint hybrid offspring with rarity rolls.
- **Emission schedule** – Weekly halving schedule with a tail emission that allocates rewards proportionally to active grow power.
- **Interactive CLI** – The `verdant_game.cli` module exposes a full command line interface for running the game locally.

## Installation

Create a virtual environment (optional) and install the development requirements:

```bash
python -m pip install -r requirements-dev.txt
```

## Running the CLI

Launch the interactive client and follow the prompts:

```bash
python -m verdant_game.cli
```

Key commands inside the CLI:

- `status` – inspect player inventories, active grow sessions, and breeding queues.
- `plant <seed-index>` – plant a seed into your greenhouse and start earning grow power.
- `push <session-id>` – push your luck to amplify harvest potential at the cost of energy.
- `harvest <session-id>` – lock in pending $VERD after accounting for district taxes and weather.
- `breed <idx-a> <idx-b>` – pair two seeds and run through the court/nurture cycle to mint hybrids.
- `heist <session-id>` – initiate a hound raid using the currently active weather microgame.
- `advance <blocks>` – fast-forward the world state to trigger emissions, weather shifts, and breeding progress.
- `log` – review the latest economic and gameplay events.

Automated runs are also supported; for example, advance 10,000 blocks and exit:

```bash
python -m verdant_game.cli --auto 10000
```

## Simulation Harness

If you prefer scripted scenarios, the simulation helper demonstrates a compact grow/raid/harvest loop:

```python
from verdant_game.simulation import run_demo

report = run_demo()
print(report)
```

## Tests

Run the regression suite:

```bash
pytest
```
