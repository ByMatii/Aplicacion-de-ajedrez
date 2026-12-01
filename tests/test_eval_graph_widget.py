from ui.eval_graph_widget import EvalGraphWidget


def test_clicks_map_to_positions(qapp):
    w = EvalGraphWidget()
    w.resize(206, 90)  # 194 usable px (6 px margins) for 4 intervals
    w.set_data([0, 10, 20, 30, 40], [], None)
    assert [w.index_at(x) for x in (-50, 6, 55, 103, 200, 999)] == [0, 0, 1, 2, 4, 4]
    got = []
    w.ply_selected.connect(got.append)
    w._select(103)
    assert got == [2]


def test_empty_graph_ignores_clicks(qapp):
    w = EvalGraphWidget()
    got = []
    w.ply_selected.connect(got.append)
    w._select(50)
    assert w.index_at(50) is None and not got


def test_paints_with_gaps_and_markers(qapp):
    w = EvalGraphWidget()
    w.resize(300, 90)
    w.set_data([None, 30, None, -400, -900], [3, 4, 9], 3)
    assert not w.grab().isNull()
