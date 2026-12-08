import json
import time

import pytest

from elevator_sim.cli import main


def test_headless_run_writes_csv(tmp_path):
    out = tmp_path / "r.csv"
    assert main(["--headless", "--duration-s", "600", "--out", str(out)]) == 0
    lines = out.read_text().splitlines()
    assert lines[0].startswith("id,call_time")
    assert len(lines) >= 2


def test_headless_same_seed_identical_bytes(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    for p in (a, b):
        assert main(["--headless", "--duration-s", "600", "--seed", "7", "--out", str(p)]) == 0
    assert a.read_bytes() == b.read_bytes()


def test_bad_config_returns_2(tmp_path, capsys):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"building": {"floors": 1}}))
    assert main(["--headless", "--config", str(cfg), "--out", str(tmp_path / "r.csv")]) == 2
    assert "building.floors" in capsys.readouterr().err


def test_unknown_allocator_returns_2(tmp_path, capsys):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"allocator": {"method": "nope"}}))
    assert main(["--headless", "--config", str(cfg), "--out", str(tmp_path / "r.csv")]) == 2
    assert "nope" in capsys.readouterr().err


def test_zero_calls_run_writes_header_only(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"traffic": {"calls_per_minute": 0}, "passengers": {"count": 0}}))
    out = tmp_path / "r.csv"
    assert main(["--headless", "--config", str(cfg), "--duration-s", "60", "--out", str(out)]) == 0
    assert len(out.read_text().splitlines()) == 1


def test_one_hour_headless_under_30_seconds(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"traffic": {"calls_per_minute": 4}}))
    start = time.perf_counter()
    assert main(["--headless", "--config", str(cfg), "--duration-s", "3600", "--out", str(tmp_path / "r.csv")]) == 0
    assert time.perf_counter() - start < 30


def test_headless_notes_a_shortened_delay(tmp_path, capsys):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"passengers": {"moves": 6, "delay_s": 720, "count": 10}}))
    assert main(["--headless", "--config", str(cfg), "--duration-s", "3600", "--out", str(tmp_path / "r.csv")]) == 0
    assert "delay shortened" in capsys.readouterr().out


def test_headless_without_shortening_prints_no_note(tmp_path, capsys):
    assert main(["--headless", "--duration-s", "600", "--passengers", "0", "--out", str(tmp_path / "r.csv")]) == 0
    assert "delay shortened" not in capsys.readouterr().out


@pytest.mark.parametrize("key", ["smart", "smart_eta"])
def test_headless_algorithm_flag_runs_smart(tmp_path, key):
    out = tmp_path / "r.csv"
    assert main(["--headless", "--duration-s", "600", "--algorithm", key, "--out", str(out)]) == 0
    assert out.read_text().startswith("id,call_time")


def test_headless_unknown_algorithm_is_an_error(tmp_path, capsys):
    assert main(["--headless", "--algorithm", "nope", "--out", str(tmp_path / "r.csv")]) == 2
    assert "nope" in capsys.readouterr().err


def test_help_lists_every_algorithm_key(capsys):
    import pytest as _pytest

    with _pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    assert "smart_eta" in out and "round_robin" in out


def test_parking_flag_changes_the_run_and_is_validated(tmp_path, capsys):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    common = ["--headless", "--duration-s", "1200", "--passengers", "20", "--parking"]
    assert main(common + ["none", "--out", str(a)]) == 0
    assert main(common + ["lobby", "--out", str(b)]) == 0
    assert a.read_text() != b.read_text()
    capsys.readouterr()
    assert main(["--headless", "--parking", "roof"]) == 2
    assert "--parking" in capsys.readouterr().err


def test_compare_accepts_parking(tmp_path):
    argv = ["--compare", "--parking", "lobby", "--passengers-list", "10", "--seeds", "1", "--duration-s", "600"]
    assert main(argv) == 0


def test_pattern_flag_changes_the_run_and_is_validated(tmp_path, capsys):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    common = ["--headless", "--duration-s", "1800", "--passengers", "20", "--pattern"]
    assert main(common + ["burst", "--out", str(a)]) == 0
    assert main(common + ["rush", "--out", str(b)]) == 0
    assert a.read_text() != b.read_text()
    capsys.readouterr()
    assert main(["--headless", "--pattern", "night"]) == 2
    assert "--pattern" in capsys.readouterr().err


def test_compare_accepts_pattern(tmp_path):
    argv = ["--compare", "--pattern", "rush", "--passengers-list", "10", "--seeds", "1", "--duration-s", "600"]
    assert main(argv) == 0


def test_reassign_flag_changes_the_run(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    common = ["--headless", "--algorithm", "smart", "--duration-s", "1800", "--passengers", "40"]
    assert main(common + ["--out", str(a)]) == 0
    assert main(common + ["--reassign", "--out", str(b)]) == 0
    assert a.read_text() != b.read_text()


def test_speed_and_acceleration_flags_change_the_run_and_are_validated(tmp_path, capsys):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    common = ["--headless", "--duration-s", "1200", "--passengers", "20"]
    assert main(common + ["--out", str(a)]) == 0
    assert main(common + ["--max-speed", "4", "--acceleration", "2", "--out", str(b)]) == 0
    assert a.read_text() != b.read_text()
    capsys.readouterr()
    for flag in ("--max-speed", "--acceleration"):
        assert main(["--headless", flag, "0"]) == 2
        assert flag in capsys.readouterr().err


def test_passengers_flag_accepts_20000_and_rejects_more(capsys):
    from elevator_sim.config import check_passenger_count, ConfigError
    import pytest

    check_passenger_count(20000)
    with pytest.raises(ConfigError):
        check_passenger_count(20001)
