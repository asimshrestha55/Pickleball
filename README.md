# Speed Ladder Doubles (Pickleball) - CLI

Quick CLI to run a doubles ladder tournament: to 11, win by 2, cap 13. Winners move up a court, losers move down, with bounds at top/bottom.

## Quickstart

- Run a non-interactive demo (prints first round court sheets and standings):

```bash
python -m ladder_doubles.main --noninteractive --teams "A,B,C,D,E,F,G,H,I,J,K,L,M,N,O,P" --courts 8
```

- Start interactive session (menu-driven):

```bash
python -m ladder_doubles.main --teams "A,B,C,D,E,F,G,H,I,J,K,L,M,N,O,P" --courts 8
```

Within the menu you can seed rounds, enter scores (validated: to 11, win by 2, cap 13), advance rounds, print court sheets, view standings, save/load, and export results to CSV.

## Courts setting
- You can change the number of courts anytime from the menu.
- The value is validated between:
  - Minimum: current active courts in the ongoing round (cannot reduce below active courts).
  - Maximum: one court per two teams (rounded up).
- Court sheets display the current court count in their header.

## Notes
- Byes are supported when there is an odd number of teams (toggle with `--no-byes`).
- CSV export writes `results.csv` and court sheets are saved per round as `court_sheets_round_X.txt`.
- State can be saved/loaded to `tournament_state.json`.