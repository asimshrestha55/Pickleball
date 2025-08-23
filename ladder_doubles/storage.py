from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import List

from .engine import Tournament, RoundState


def save_tournament(tournament: Tournament, path: str) -> None:
    p = Path(path)
    p.write_text(json.dumps(tournament.serialize(), indent=2))


def load_tournament(path: str) -> Tournament:
    p = Path(path)
    data = json.loads(p.read_text())
    return Tournament.deserialize(data)


def export_results_csv(tournament: Tournament, path: str) -> None:
    p = Path(path)
    with p.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            'round', 'court', 'team_one', 'team_two', 'score_one', 'score_two', 'winner', 'loser', 'is_bye'
        ])
        for r in tournament.rounds:
            for res in r.results:
                writer.writerow([
                    res.round_index,
                    res.court_number,
                    res.team_one_id or '',
                    res.team_two_id or '',
                    res.score_one if res.score_one is not None else '',
                    res.score_two if res.score_two is not None else '',
                    res.winner_team_id or '',
                    res.loser_team_id or '',
                    'YES' if res.is_bye else 'NO',
                ])


def generate_court_sheets(round_state: RoundState, num_courts: int) -> str:
    lines: List[str] = []
    lines.append(f"Court Sheets - Round {round_state.round_index} (Courts: {num_courts})")
    lines.append("")
    for a in sorted(round_state.assignments, key=lambda x: x.court_number):
        if a.team_one_id is None:
            continue
        if a.is_bye:
            lines.append(f"Court {a.court_number}: {a.team_one_id} has a BYE")
        else:
            lines.append(f"Court {a.court_number}: {a.team_one_id} vs {a.team_two_id}")
    return "\n".join(lines)