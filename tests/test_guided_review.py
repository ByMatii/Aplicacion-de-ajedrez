"""Guided review through MainWindow, with engine results faked (same setup as test_mvp)."""
import chess
from chess.engine import Cp, PovScore


def mv(uci):
    return chess.Move.from_uci(uci)


def make_window(monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    from ui.main_window import MainWindow
    w = MainWindow("missing-engine")
    for signal in (w.engine.request_move, w.engine.request_analysis, w.engine.request_restart):
        signal.disconnect()
    return w


def test_guided_review_asks_for_the_best_move_and_returns(qapp, monkeypatch):
    w = make_window(monkeypatch)
    start = w.board.fen()
    w.on_analysed(start, PovScore(Cp(30), chess.WHITE), mv("e2e4"))
    w.on_user_move(mv("f2f3"))
    w.on_analysed(w.board.fen(), PovScore(Cp(-400), chess.WHITE), None)  # blunder: the game pauses
    live_fen = w.board.fen()

    w.start_guided()
    assert w.guided and w.reviewing and w.board_view.interactive
    assert w.board_view.board.fen() == start and w.board.fen() == live_fen  # live game untouched
    assert not w.next_btn.isEnabled() and w.reveal_btn.isEnabled()

    w.on_user_move(mv("f2f3"))  # the move actually played
    assert "tu partida" in w.feedback.text() and w.board.fen() == live_fen and not w.guided.solved
    w.on_user_move(mv("e2e4"))
    assert w.guided.solved and w.board_view.arrows == [mv("e2e4")]
    assert "Revisión terminada" in w.feedback.text()  # only one moment: it was the last
    assert w.board.fen() == live_fen

    w.leave_review()
    assert not w.reviewing and w.guided is None and w.board_view.board is w.board
    assert w.pending_retry and not w.board_view.interactive  # still paused on the blunder
    w.engine.shutdown()


def test_guided_review_without_mistakes_does_not_start(qapp, monkeypatch):
    w = make_window(monkeypatch)
    w.start_guided()
    assert w.guided is None and not w.reviewing
    w.engine.shutdown()
