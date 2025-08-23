from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple
import random


@dataclass
class Team:
    team_id: str
    display_name: str
    wins: int = 0
    losses: int = 0
    points_for: int = 0
    points_against: int = 0
    court_moves: int = 0  # cumulative upward moves minus downward moves
    current_court: Optional[int] = None  # 1-indexed

    def record_game(self, scored: int, conceded: int, won: bool, court_before: Optional[int], court_after: Optional[int]) -> None:
        if won:
            self.wins += 1
        else:
            self.losses += 1
        self.points_for += scored
        self.points_against += conceded
        if court_before is not None and court_after is not None:
            self.court_moves += (court_before - court_after)
        if court_after is not None:
            self.current_court = court_after


@dataclass
class MatchAssignment:
    court_number: int  # 1-indexed
    team_one_id: Optional[str]
    team_two_id: Optional[str]
    is_bye: bool = False


@dataclass
class MatchResult:
    round_index: int  # 1-indexed
    court_number: int  # 1-indexed
    team_one_id: Optional[str]
    team_two_id: Optional[str]
    score_one: Optional[int] = None
    score_two: Optional[int] = None
    winner_team_id: Optional[str] = None
    loser_team_id: Optional[str] = None
    is_bye: bool = False
    override_note: Optional[str] = None


@dataclass
class RoundState:
    round_index: int  # 1-indexed
    assignments: List[MatchAssignment] = field(default_factory=list)
    results: List[MatchResult] = field(default_factory=list)


class ScoringRules:
    def __init__(self, target_points: int = 11, must_win_by: int = 2, cap_points: int = 13) -> None:
        self.target_points = target_points
        self.must_win_by = must_win_by
        self.cap_points = cap_points

    def validate_and_get_winner(self, score_a: int, score_b: int) -> Tuple[bool, Optional[int]]:
        """Return (is_valid, winner_index) where winner_index is 0 for A, 1 for B."""
        if score_a is None or score_b is None:
            return False, None
        if score_a < 0 or score_b < 0:
            return False, None
        # Cannot exceed cap
        if score_a > self.cap_points or score_b > self.cap_points:
            return False, None
        # Someone must reach at least target
        if score_a < self.target_points and score_b < self.target_points:
            return False, None
        # Determine provisional winner
        if score_a == score_b:
            return False, None
        winner_index = 0 if score_a > score_b else 1
        winner_score = max(score_a, score_b)
        loser_score = min(score_a, score_b)
        # If winner reached cap, it's valid if winner_score == cap and loser_score == cap-1 or less
        if winner_score == self.cap_points:
            if loser_score == self.cap_points:
                return False, None
            # Cap reached; implicitly satisfied
            return True, winner_index
        # Otherwise must win by margin
        if winner_score >= self.target_points and (winner_score - loser_score) >= self.must_win_by:
            return True, winner_index
        return False, None


class Tournament:
    def __init__(
        self,
        team_names: List[str],
        num_courts: int = 8,
        total_rounds: int = 7,
        allow_byes: bool = True,
        rng_seed: Optional[int] = None,
    ) -> None:
        if rng_seed is not None:
            random.seed(rng_seed)
        self.scoring = ScoringRules()
        self.num_courts = num_courts
        self.total_rounds = total_rounds
        self.allow_byes = allow_byes
        self.teams: Dict[str, Team] = {}
        self.team_id_by_name: Dict[str, str] = {}
        self.rounds: List[RoundState] = []
        # Create teams ensuring unique ids
        self._create_teams(team_names)

    def _slugify(self, name: str) -> str:
        slug = ''.join(ch.lower() if ch.isalnum() else '-' for ch in name).strip('-')
        slug = slug or 'team'
        # Ensure uniqueness
        original = slug
        counter = 2
        while slug in self.teams:
            slug = f"{original}-{counter}"
            counter += 1
        return slug

    def _create_teams(self, team_names: List[str]) -> None:
        for name in team_names:
            team_id = self._slugify(name)
            team = Team(team_id=team_id, display_name=name)
            self.teams[team_id] = team
            self.team_id_by_name[name] = team_id

    # ---------- Seeding and assignments ----------

    def seed_first_round(self) -> RoundState:
        team_ids = list(self.teams.keys())
        random.shuffle(team_ids)
        max_active_courts = min(self.num_courts, (len(team_ids) + 1) // 2)
        assignments: List[MatchAssignment] = []
        index = 0
        for court in range(1, max_active_courts + 1):
            team_one_id = team_ids[index] if index < len(team_ids) else None
            index += 1
            team_two_id = team_ids[index] if index < len(team_ids) else None
            index += 1
            is_bye = False
            if team_two_id is None and self.allow_byes and team_one_id is not None:
                is_bye = True
            assignments.append(
                MatchAssignment(
                    court_number=court,
                    team_one_id=team_one_id,
                    team_two_id=team_two_id,
                    is_bye=is_bye,
                )
            )
            # Set current court for teams
            if team_one_id:
                self.teams[team_one_id].current_court = court
            if team_two_id:
                self.teams[team_two_id].current_court = court
        round_state = RoundState(round_index=1, assignments=assignments)
        self.rounds = [round_state]
        return round_state

    def get_current_round(self) -> Optional[RoundState]:
        return self.rounds[-1] if self.rounds else None

    # ---------- Recording results ----------

    def record_result(self, round_index: int, court_number: int, score_one: Optional[int], score_two: Optional[int], override_note: Optional[str] = None) -> MatchResult:
        round_state = self._get_round(round_index)
        assignment = self._get_assignment(round_state, court_number)
        if assignment.is_bye:
            result = MatchResult(
                round_index=round_index,
                court_number=court_number,
                team_one_id=assignment.team_one_id,
                team_two_id=assignment.team_two_id,
                score_one=None,
                score_two=None,
                winner_team_id=assignment.team_one_id,
                loser_team_id=None,
                is_bye=True,
                override_note=override_note,
            )
        else:
            if assignment.team_one_id is None or assignment.team_two_id is None:
                raise ValueError("Court does not have two teams assigned")
            is_valid, winner_index = self.scoring.validate_and_get_winner(score_one or 0, score_two or 0)
            if not is_valid or winner_index is None:
                raise ValueError("Invalid score per scoring rules (to 11, win by 2, cap 13)")
            winner_team_id = assignment.team_one_id if winner_index == 0 else assignment.team_two_id
            loser_team_id = assignment.team_two_id if winner_index == 0 else assignment.team_one_id
            result = MatchResult(
                round_index=round_index,
                court_number=court_number,
                team_one_id=assignment.team_one_id,
                team_two_id=assignment.team_two_id,
                score_one=score_one,
                score_two=score_two,
                winner_team_id=winner_team_id,
                loser_team_id=loser_team_id,
                is_bye=False,
                override_note=override_note,
            )
        # Upsert result into round_state.results
        replaced = False
        for i, existing in enumerate(round_state.results):
            if existing.court_number == court_number:
                round_state.results[i] = result
                replaced = True
                break
        if not replaced:
            round_state.results.append(result)
        return result

    def is_round_complete(self, round_index: int) -> bool:
        round_state = self._get_round(round_index)
        # All active assignments (non-empty) must have a result
        active_assignments = [a for a in round_state.assignments if a.team_one_id is not None]
        return len(round_state.results) >= len(active_assignments)

    # ---------- Movement and advancing rounds ----------

    def advance_to_next_round(self) -> RoundState:
        if not self.rounds:
            raise ValueError("No rounds to advance from. Seed first round.")
        current_round = self.rounds[-1]
        if not self.is_round_complete(current_round.round_index):
            raise ValueError("Current round is not complete.")
        next_round_index = current_round.round_index + 1
        # Compute movements
        next_slots: Dict[int, List[str]] = {c: [] for c in range(1, self.num_courts + 1)}
        # We only consider courts that had assignments
        active_courts = {a.court_number for a in current_round.assignments if a.team_one_id is not None}
        for result in current_round.results:
            court = result.court_number
            if result.is_bye:
                # Bye stays on same court
                if result.team_one_id:
                    next_slots[court].append(result.team_one_id)
                continue
            assert result.winner_team_id and result.loser_team_id
            # Winner moves up, unless already at top
            target_for_winner = court if court == 1 else court - 1
            # Loser moves down, unless already at bottom
            # Determine bottom among active courts or full ladder?
            # We use configured num_courts; if some courts were inactive, loser at the largest active still can't go past num_courts.
            target_for_loser = court if court == self.num_courts else court + 1
            next_slots[target_for_winner].append(result.winner_team_id)
            next_slots[target_for_loser].append(result.loser_team_id)
        # Build next assignments in court order using teams collected
        assignments: List[MatchAssignment] = []
        for court in range(1, self.num_courts + 1):
            slot = next_slots[court]
            team_one_id: Optional[str] = slot[0] if len(slot) >= 1 else None
            team_two_id: Optional[str] = slot[1] if len(slot) >= 2 else None
            is_bye = False
            if team_one_id is not None and team_two_id is None and self.allow_byes:
                is_bye = True
            # If court would be empty, skip creating an assignment entry entirely
            if team_one_id is None:
                continue
            assignments.append(
                MatchAssignment(
                    court_number=court,
                    team_one_id=team_one_id,
                    team_two_id=team_two_id,
                    is_bye=is_bye,
                )
            )
            # Update teams' current court and movement counters
            if team_one_id is not None:
                before = self.teams[team_one_id].current_court
                self.teams[team_one_id].record_game(
                    scored=self._get_points_scored(current_round, team_one_id),
                    conceded=self._get_points_conceded(current_round, team_one_id),
                    won=self._did_team_win(current_round, team_one_id),
                    court_before=before,
                    court_after=court,
                )
            if team_two_id is not None:
                before = self.teams[team_two_id].current_court
                self.teams[team_two_id].record_game(
                    scored=self._get_points_scored(current_round, team_two_id),
                    conceded=self._get_points_conceded(current_round, team_two_id),
                    won=self._did_team_win(current_round, team_two_id),
                    court_before=before,
                    court_after=court,
                )
        next_round = RoundState(round_index=next_round_index, assignments=assignments)
        self.rounds.append(next_round)
        return next_round

    # ---------- Helper queries ----------

    def _get_round(self, round_index: int) -> RoundState:
        for r in self.rounds:
            if r.round_index == round_index:
                return r
        raise ValueError(f"Round {round_index} not found")

    def _get_assignment(self, round_state: RoundState, court_number: int) -> MatchAssignment:
        for a in round_state.assignments:
            if a.court_number == court_number:
                return a
        raise ValueError(f"Court {court_number} not found in round {round_state.round_index}")

    def _did_team_win(self, round_state: RoundState, team_id: str) -> bool:
        for res in round_state.results:
            if res.is_bye and res.team_one_id == team_id:
                return True
            if res.winner_team_id == team_id:
                return True
            if res.loser_team_id == team_id:
                return False
        return False

    def _get_points_scored(self, round_state: RoundState, team_id: str) -> int:
        for res in round_state.results:
            if res.is_bye and res.team_one_id == team_id:
                return 0
            if res.team_one_id == team_id and res.score_one is not None:
                return res.score_one
            if res.team_two_id == team_id and res.score_two is not None:
                return res.score_two
        return 0

    def _get_points_conceded(self, round_state: RoundState, team_id: str) -> int:
        for res in round_state.results:
            if res.is_bye and res.team_one_id == team_id:
                return 0
            if res.team_one_id == team_id and res.score_two is not None:
                return res.score_two
            if res.team_two_id == team_id and res.score_one is not None:
                return res.score_one
        return 0

    # ---------- Standings and exports ----------

    def standings(self) -> List[Team]:
        # Sort by current court asc, then wins desc, then court_moves desc
        return sorted(
            self.teams.values(),
            key=lambda t: (
                t.current_court if t.current_court is not None else 10**6,
                -t.wins,
                -t.court_moves,
            ),
        )

    def serialize(self) -> Dict:
        return {
            "num_courts": self.num_courts,
            "total_rounds": self.total_rounds,
            "allow_byes": self.allow_byes,
            "teams": {tid: asdict(team) for tid, team in self.teams.items()},
            "team_id_by_name": dict(self.team_id_by_name),
            "rounds": [
                {
                    "round_index": r.round_index,
                    "assignments": [asdict(a) for a in r.assignments],
                    "results": [asdict(res) for res in r.results],
                }
                for r in self.rounds
            ],
        }

    @staticmethod
    def deserialize(data: Dict) -> "Tournament":
        team_names = [team_dict["display_name"] for team_dict in data["teams"].values()]
        t = Tournament(team_names=team_names, num_courts=data["num_courts"], total_rounds=data["total_rounds"], allow_byes=data["allow_byes"])
        # Overwrite teams dict to include stats
        t.teams = {tid: Team(**team_dict) for tid, team_dict in data["teams"].items()}
        t.team_id_by_name = data.get("team_id_by_name", {})
        t.rounds = []
        for r in data.get("rounds", []):
            round_state = RoundState(
                round_index=r["round_index"],
                assignments=[MatchAssignment(**a) for a in r.get("assignments", [])],
                results=[MatchResult(**res) for res in r.get("results", [])],
            )
            t.rounds.append(round_state)
        return t