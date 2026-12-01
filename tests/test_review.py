"""Eval series, key moments and summary. No Qt, no Stockfish: engine results are faked."""
import chess
from chess.engine import Cp, PovScore

from core.board_manager import BoardManager
from core.evaluator import BEST, BLUNDER
from core.review import (FINAL, MEDIO_JUEGO, APERTURA, describe, eval_series, key_moments, phase_of,
                         summarize, summary_text, worst_moments)

START = chess.STARTING_FEN


def score(cp):
    return PovScore(Cp(cp), chess.WHITE)


def mv(uci):
    return chess.Move.from_uci(uci)


def sample_game():
    """White blunders with f3 (+1.5 -> -4.0), Black plays the best move, White blunders again (-3.8 -> -9.0)."""
    g = BoardManager()
    g.apply_eval(START, score(150), mv("e2e4"))
    g.push(mv("f2f3"))
    g.apply_eval(g.board.fen(), score(-400), mv("e7e5"))
    g.push(mv("e7e5"))
    g.apply_eval(g.board.fen(), score(-380), mv("d2d4"))
    g.push(mv("g2g4"))
    g.apply_eval(g.board.fen(), score(-900), None)
    return g


def test_eval_series_has_start_plus_one_per_ply():
    g = sample_game()
    assert eval_series(g.plies) == [150, -400, -380, -900]
    assert eval_series([]) == []


def test_eval_series_marks_unanalysed_positions():
    g = BoardManager()
    g.push(mv("e2e4"))
    assert eval_series(g.plies) == [None, None]


def test_key_moments_flag_swings():
    moments = key_moments(sample_game().plies)
    assert [(m.index, m.swing) for m in moments] == [(0, True), (2, False)]


def test_worst_moments_only_for_the_asked_side():
    g = sample_game()
    assert [m.index for m in worst_moments(g.plies, chess.WHITE)] == [0, 2]
    assert [m.index for m in worst_moments(g.plies, chess.WHITE, n=1)] == [0]  # costliest: 550 vs 520
    assert worst_moments(g.plies, chess.BLACK) == []  # Black's only move was the best one


def test_describe_names_the_better_move():
    m = key_moments(sample_game().plies)[0]
    assert describe(m) == "1. f3 — Error grave (−5.5), mejor era e4"


def test_phase_of():
    assert phase_of(START, 1) == APERTURA
    assert phase_of(START, 15) == MEDIO_JUEGO
    assert phase_of("8/8/8/4k3/8/8/4P3/4K3 w - - 0 40", 40) == FINAL


def test_summary_counts_accuracy_and_phases():
    g = sample_game()
    s = summarize(g.plies)
    assert s.counts[chess.WHITE][BLUNDER] == 2 and s.counts[chess.BLACK][BEST] == 1
    assert s.accuracy[chess.WHITE] < 50 and s.accuracy[chess.BLACK] > 90
    assert list(s.phase_accuracy[chess.WHITE]) == [APERTURA]  # no middlegame/endgame moves yet
    text = summary_text(g.plies, chess.WHITE)
    assert "2 errores graves" in text and "Apertura" in text
    assert summary_text([], chess.WHITE) == ""


def test_guided_review_flow():
    from core.review import GuidedReview
    g = sample_game()
    guided = GuidedReview(worst_moments(g.plies, chess.WHITE))
    assert guided.total == 2 and guided.current.index == 0 and not guided.is_last
    assert guided.answer(mv("f2f3")) == "original" and guided.attempts == 1
    assert guided.answer(mv("a2a3")) == "wrong" and not guided.solved
    assert guided.answer(mv("e2e4")) == "correct" and guided.solved
    assert guided.next() and guided.current.index == 2 and not guided.solved and guided.attempts == 0
    guided.reveal()
    assert guided.solved and guided.is_last and not guided.next()


def test_guided_review_skips_moments_without_a_best_move():
    from core.review import GuidedReview, solution_text
    g = sample_game()
    assert GuidedReview(key_moments(g.plies)).total == 2
    for p in g.plies:
        p.best_move = None
    assert GuidedReview(key_moments(g.plies)).total == 0
    assert solution_text(key_moments(sample_game().plies)[0]) == "La mejor era e4. Tu jugada f3 perdió 5.5 peones."
