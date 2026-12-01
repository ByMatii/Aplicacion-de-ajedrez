"""Post-game review: evaluation series, key moments and a game summary.

Pure functions over a list of PlyRecord. No Qt and no Stockfish, so it is easy to test.
"""
from dataclasses import dataclass

import chess

from core.board_manager import PlyRecord
from core.evaluator import BEST, BLUNDER, GOOD, INACCURACY, MISTAKE, cp_white, move_accuracy

SWING_CP = 100  # both evaluations beyond ±1.0 with opposite sign = the advantage changed hands
APERTURA, MEDIO_JUEGO, FINAL = "Apertura", "Medio juego", "Final"
PHASES = (APERTURA, MEDIO_JUEGO, FINAL)
OPENING_LAST_MOVE = 10  # full moves
ENDGAME_MATERIAL = 26  # non-pawn material of both sides together (start = 62: Q9 R5 B3 N3 per side)
_PIECE_VALUE = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3}
LABEL_PLURAL = {BEST: "mejores", GOOD: "buenas", INACCURACY: "imprecisiones", MISTAKE: "errores",
                BLUNDER: "errores graves"}


@dataclass(frozen=True)
class KeyMoment:
    index: int  # position in the plies list; the position *before* the move is `index` plies deep
    ply: PlyRecord
    swing: bool  # the evaluation changed sign by a real margin


@dataclass
class GameSummary:
    accuracy: dict  # colour -> mean accuracy 0..100, or None
    counts: dict  # colour -> {label: number of moves}
    phase_accuracy: dict  # colour -> {phase: mean accuracy}, only phases with data


def eval_series(plies: list[PlyRecord]) -> list[int | None]:
    """White-POV centipawns of every position: [start, after ply 1, after ply 2, ...]. None = not analysed."""
    if not plies:
        return []
    first = plies[0].score_before
    series = [cp_white(first) if first is not None else None]
    series += [cp_white(p.score_after) if p.score_after is not None else None for p in plies]
    return series


def key_moments(plies: list[PlyRecord]) -> list[KeyMoment]:
    """Mistakes, blunders and swings of both sides, in game order."""
    moments = []
    for i, p in enumerate(plies):
        if p.label is None or p.score_before is None or p.score_after is None:
            continue
        before, after = cp_white(p.score_before), cp_white(p.score_after)
        swing = (before >= SWING_CP and after <= -SWING_CP) or (before <= -SWING_CP and after >= SWING_CP)
        if p.label in (MISTAKE, BLUNDER) or swing:
            moments.append(KeyMoment(i, p, swing))
    return moments


def worst_moments(plies: list[PlyRecord], color: chess.Color, n: int = 5) -> list[KeyMoment]:
    """The n costliest mistakes/blunders of one side, in game order."""
    mine = [m for m in key_moments(plies) if m.ply.color == color and m.ply.label in (MISTAKE, BLUNDER)]
    mine.sort(key=lambda m: m.ply.loss or 0, reverse=True)
    return sorted(mine[:n], key=lambda m: m.index)


def describe(moment: KeyMoment) -> str:
    p = moment.ply
    text = f"{p.numbered_san} — {p.label} (−{(p.loss or 0) / 100:.1f})"
    if p.best_move and p.best_move != p.move:
        text += f", mejor era {chess.Board(p.fen_before).san(p.best_move)}"
    return text


def phase_of(fen: str, move_number: int) -> str:
    """Rough phase: endgame by remaining piece material, opening by move number."""
    board = chess.Board(fen)
    material = sum(value * len(board.pieces(piece_type, color))
                   for piece_type, value in _PIECE_VALUE.items() for color in chess.COLORS)
    if material <= ENDGAME_MATERIAL:
        return FINAL
    return APERTURA if move_number <= OPENING_LAST_MOVE else MEDIO_JUEGO


def ply_accuracy(p: PlyRecord) -> float | None:
    if p.score_before is None or p.score_after is None:
        return None
    return move_accuracy(cp_white(p.score_before), cp_white(p.score_after), p.color == chess.WHITE)


def summarize(plies: list[PlyRecord]) -> GameSummary:
    accuracy, counts, by_phase = {}, {}, {}
    for color in chess.COLORS:
        mine = [p for p in plies if p.color == color]
        counts[color] = {label: sum(1 for p in mine if p.label == label)
                         for label in (BEST, GOOD, INACCURACY, MISTAKE, BLUNDER)}
        values = [(p, ply_accuracy(p)) for p in mine]
        values = [(p, a) for p, a in values if a is not None]
        accuracy[color] = sum(a for _, a in values) / len(values) if values else None
        phases = {}
        for p, a in values:
            phases.setdefault(phase_of(p.fen_before, p.number), []).append(a)
        by_phase[color] = {ph: sum(phases[ph]) / len(phases[ph]) for ph in PHASES if ph in phases}
    return GameSummary(accuracy, counts, by_phase)


def summary_text(plies: list[PlyRecord], color: chess.Color) -> str:
    """Short Spanish summary of one side's game for the side panel ('' when nothing is classified yet)."""
    s = summarize(plies)
    lines = []
    counts = s.counts[color]
    parts = [f"{counts[label]} {LABEL_PLURAL[label]}" for label in LABEL_PLURAL if counts[label]]
    if parts:
        lines.append("Tus jugadas: " + " · ".join(parts))
    phases = s.phase_accuracy[color]
    if phases:
        lines.append("Precisión por fase: " + " · ".join(f"{ph} {v:.0f} %" for ph, v in phases.items()))
    return "\n".join(lines)


def solution_text(moment: KeyMoment) -> str:
    p = moment.ply
    best = chess.Board(p.fen_before).san(p.best_move) if p.best_move else "?"
    return f"La mejor era {best}. Tu jugada {p.san} perdió {(p.loss or 0) / 100:.1f} peones."


class GuidedReview:
    """Walks through the user's worst moments: show the position before the error, ask for the best move.

    Moments without a known best move (e.g. games loaded from PGN) are skipped: there is nothing to check against.
    """

    def __init__(self, moments: list[KeyMoment]):
        self.moments = [m for m in moments if m.ply.best_move is not None]
        self.i = 0
        self.solved = False  # current moment answered or revealed
        self.attempts = 0  # wrong tries on the current moment

    @property
    def total(self) -> int:
        return len(self.moments)

    @property
    def current(self) -> KeyMoment | None:
        return self.moments[self.i] if self.moments else None

    @property
    def is_last(self) -> bool:
        return self.i >= self.total - 1

    def answer(self, move: chess.Move) -> str:
        """'correct', 'original' (the move that was actually played) or 'wrong'."""
        ply = self.current.ply
        if move == ply.best_move:
            self.solved = True
            return "correct"
        self.attempts += 1
        return "original" if move == ply.move else "wrong"

    def reveal(self) -> None:
        self.solved = True

    def next(self) -> bool:
        """Advance to the next moment; False (and no change) if this was the last one."""
        if self.is_last:
            return False
        self.i += 1
        self.solved, self.attempts = False, 0
        return True
