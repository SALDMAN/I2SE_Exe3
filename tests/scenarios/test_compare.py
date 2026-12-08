from dataclasses import replace

from elevator_sim.cli import main
from elevator_sim.compare import format_table, run_compare, write_compare_csv
from elevator_sim.config import default_config

CFG = replace(default_config(), duration_ms=600_000)
ALGS = ["round_robin", "smart_eta", "smart"]
KEYS = {
    "passengers", "elevators", "seed", "algorithm", "avg_passenger_wait_s", "mean_call_wait_s",
    "p95_call_wait_s", "max_call_wait_s", "finished", "total", "wall_s", "gain_pct",
}


def rows():
    return run_compare(CFG, ALGS, seeds=[1], passenger_counts=[10, 20], elevator_counts=[4])


def test_one_row_per_scenario_and_algorithm():
    r = rows()
    assert len(r) == 2 * 3
    assert all(set(x) == KEYS for x in r)
    assert all(x["finished"] == x["total"] == x["passengers"] for x in r)
    baseline = [x for x in r if x["algorithm"] == "round_robin"]
    assert all(x["gain_pct"] is None for x in baseline)
    other = [x for x in r if x["algorithm"] != "round_robin"]
    assert all(x["gain_pct"] is not None for x in other)


def test_baseline_is_always_run_even_if_not_listed():
    r = run_compare(CFG, ["smart"], seeds=[1], passenger_counts=[10], elevator_counts=[4])
    assert {x["algorithm"] for x in r} == {"round_robin", "smart"}


def test_table_has_header_rows_and_average_gain_line():
    text = format_table(rows())
    lines = text.splitlines()
    assert "algorithm" in lines[0] and "p95" in lines[0]
    assert sum(1 for line in lines if line.strip().startswith(("10", "20"))) == 6
    assert any("average gain" in line.lower() for line in lines)


def test_csv_is_written(tmp_path):
    path = tmp_path / "c.csv"
    write_compare_csv(rows(), str(path))
    lines = path.read_text().splitlines()
    assert lines[0].startswith("passengers,elevators,seed,algorithm")
    assert len(lines) == 1 + 6


def test_cli_compare_prints_and_writes(tmp_path, capsys):
    out = tmp_path / "c.csv"
    argv = ["--compare", "--passengers-list", "10", "--seeds", "1", "--duration-s", "600", "--out", str(out)]
    assert main(argv) == 0
    assert "round_robin" in capsys.readouterr().out
    assert out.read_text().startswith("passengers,elevators,seed,algorithm")


def test_cli_compare_errors_name_the_option(capsys):
    for argv, name in [
        (["--compare", "--algorithms", "nope"], "--algorithms"),
        (["--compare", "--passengers-list", "a,b"], "--passengers-list"),
        (["--compare", "--seeds", ""], "--seeds"),
        (["--compare", "--passengers-list", "5"], "passengers"),
    ]:
        assert main(argv) == 2
        assert name in capsys.readouterr().err


def test_compare_rejects_a_zero_elevator_count(capsys):
    assert main(["--compare", "--elevators-list", "0", "--passengers-list", "10", "--seeds", "1"]) == 2
    assert "--elevators-list" in capsys.readouterr().err
