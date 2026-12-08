from elevator_sim.models import Call, ServedCall
from elevator_sim.output import write_csv

HEADER = "id,call_time,src,dst,elevator_id,arrival_time,waiting_time,passenger_id,leg\n"


def sc(i, t=0, arrival=17500, pid=-1, leg=0):
    return ServedCall(Call(i, t, 0, 5, pid, leg), 0, arrival, arrival - t)


def test_csv_exact_text(tmp_path):
    p = tmp_path / "r.csv"
    write_csv([sc(0, pid=3, leg=1)], str(p))
    assert p.read_bytes().decode() == HEADER + "0,0.0,0,5,0,17.5,17.5,3,1\n"


def test_csv_empty_is_header_only(tmp_path):
    p = tmp_path / "r.csv"
    write_csv([], str(p))
    assert p.read_text() == HEADER


def test_csv_ordered_by_id(tmp_path):
    p = tmp_path / "r.csv"
    write_csv([sc(2, 1000, 20000), sc(0), sc(1, 500, 18000)], str(p))
    rows = p.read_text().splitlines()[1:]
    assert [r.split(",")[0] for r in rows] == ["0", "1", "2"]
    assert rows[1] == "1,0.5,0,5,0,18.0,17.5,-1,0"


def test_result_path_names_algorithm_and_time():
    from datetime import datetime

    from elevator_sim.output import result_path

    assert result_path("round_robin", datetime(2026, 12, 8, 14, 30, 5)) == "results_round_robin_20261208-143005.csv"


def test_unique_path_never_reuses_an_existing_file(tmp_path):
    from elevator_sim.output import unique_path

    base = str(tmp_path / "results_x.csv")
    assert unique_path(base) == base
    (tmp_path / "results_x.csv").write_text("a")
    second = unique_path(base)
    assert second == str(tmp_path / "results_x-2.csv")
    (tmp_path / "results_x-2.csv").write_text("b")
    assert unique_path(base) == str(tmp_path / "results_x-3.csv")
