from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Optional

from .engine import Tournament
from .storage import save_tournament, load_tournament, export_results_csv, generate_court_sheets


DEFAULT_STATE_PATH = 'tournament_state.json'


def prompt(prompt_text: str) -> str:
    return input(prompt_text).strip()


def parse_score(score_text: str) -> Optional[tuple[int, int]]:
    try:
        left, right = score_text.lower().replace(' ', '').split('-')
        return int(left), int(right)
    except Exception:
        return None


def interactive_loop(tournament: Tournament, state_path: str) -> None:
    while True:
        print("\nSpeed Ladder Doubles - Menu")
        print(f"(Courts: {tournament.num_courts}, Teams: {len(tournament.teams)})")
        print("1) Start next round / Seed first round")
        print("2) Enter scores for current round")
        print("3) View standings")
        print("4) Print court sheets for current round")
        print("5) Export results to CSV")
        print("6) Save state")
        print("7) Load state")
        print("8) Set number of courts")
        print("9) Quit")
        choice = prompt("> Select: ")
        if choice == '1':
            if tournament.get_current_round() is None:
                r = tournament.seed_first_round()
                print(f"Seeded Round {r.round_index} with {len(r.assignments)} courts active.")
            else:
                try:
                    r = tournament.advance_to_next_round()
                    print(f"Advanced to Round {r.round_index} with {len(r.assignments)} courts active.")
                except Exception as e:
                    print(f"Cannot advance: {e}")
        elif choice == '2':
            r = tournament.get_current_round()
            if r is None:
                print("No round seeded yet. Start a round first.")
                continue
            print(f"Entering scores for Round {r.round_index}")
            for a in sorted(r.assignments, key=lambda x: x.court_number):
                if a.team_one_id is None:
                    continue
                if a.is_bye:
                    print(f"Court {a.court_number}: {a.team_one_id} has a BYE (auto-win)")
                    tournament.record_result(r.round_index, a.court_number, None, None)
                    continue
                while True:
                    score_text = prompt(f"Court {a.court_number} {a.team_one_id} vs {a.team_two_id} (e.g., 11-8): ")
                    if score_text == '':
                        print("Skipping entry for now.")
                        break
                    parsed = parse_score(score_text)
                    if not parsed:
                        print("Invalid format. Use like 11-9.")
                        continue
                    s1, s2 = parsed
                    try:
                        tournament.record_result(r.round_index, a.court_number, s1, s2)
                        break
                    except Exception as e:
                        print(f"Invalid score: {e}")
            if tournament.is_round_complete(r.round_index):
                print("Round complete. You can advance to next round.")
            else:
                print("Some courts missing results. You can enter later.")
        elif choice == '3':
            print("\nStandings (by court)")
            for team in tournament.standings():
                cc = team.current_court if team.current_court is not None else '-'
                print(f"Court {cc}: {team.display_name} (W{team.wins}-L{team.losses}, PF {team.points_for}, PA {team.points_against}, Climb {team.court_moves})")
        elif choice == '4':
            r = tournament.get_current_round()
            if r is None:
                print("No round seeded yet.")
                continue
            text = generate_court_sheets(r, tournament.num_courts)
            out_path = f"court_sheets_round_{r.round_index}.txt"
            Path(out_path).write_text(text)
            print(f"Wrote court sheets to {out_path}")
        elif choice == '5':
            out_path = 'results.csv'
            export_results_csv(tournament, out_path)
            print(f"Exported results to {out_path}")
        elif choice == '6':
            save_tournament(tournament, state_path)
            print(f"Saved state to {state_path}")
        elif choice == '7':
            if Path(state_path).exists():
                loaded = load_tournament(state_path)
                # Keep config; just replace internal state
                tournament.num_courts = loaded.num_courts
                tournament.total_rounds = loaded.total_rounds
                tournament.allow_byes = loaded.allow_byes
                tournament.teams = loaded.teams
                tournament.team_id_by_name = loaded.team_id_by_name
                tournament.rounds = loaded.rounds
                print(f"Loaded state from {state_path}")
            else:
                print("No saved state found.")
        elif choice == '8':
            current_round = tournament.get_current_round()
            active_courts_now = len(current_round.assignments) if current_round is not None else 1
            min_courts = max(1, active_courts_now)
            # Maximum sensible courts based on teams: at most one court per two teams
            max_courts = max(1, (len(tournament.teams) + 1) // 2)
            value = prompt(f"Enter number of courts [{min_courts}-{max_courts}] (cannot be less than active courts {min_courts}): ")
            try:
                n = int(value)
                if n < min_courts or n > max_courts:
                    print(f"Value must be between {min_courts} and {max_courts} for current team count and active courts.")
                else:
                    tournament.num_courts = n
                    print(f"Set number of courts to {n}. This will apply to next round seeding/movement.")
            except ValueError:
                print("Invalid number.")
        elif choice == '9':
            print("Goodbye!")
            break
        else:
            print("Invalid choice.")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Speed Ladder Doubles Tournament Manager")
    parser.add_argument('--teams', type=str, help='Comma-separated team names')
    parser.add_argument('--courts', type=int, default=8)
    parser.add_argument('--rounds', type=int, default=7)
    parser.add_argument('--no-byes', action='store_true', help='Disable byes when odd number of teams')
    parser.add_argument('--state', type=str, default=DEFAULT_STATE_PATH)
    parser.add_argument('--noninteractive', action='store_true', help='Run a one-round demo non-interactively')
    args = parser.parse_args(argv)

    team_names: List[str]
    if args.teams:
        team_names = [t.strip() for t in args.teams.split(',') if t.strip()]
    else:
        # Simple default demo list
        team_names = [f"Team {i}" for i in range(1, 17)]

    t = Tournament(team_names=team_names, num_courts=args.courts, total_rounds=args.rounds, allow_byes=not args.no_byes)

    if args.noninteractive:
        # Seed first round and print court sheets, then exit
        r = t.seed_first_round()
        print(generate_court_sheets(r, t.num_courts))
        print("\nStandings:")
        for team in t.standings():
            cc = team.current_court if team.current_court is not None else '-'
            print(f"Court {cc}: {team.display_name}")
        return

    interactive_loop(t, args.state)


if __name__ == '__main__':
    main()