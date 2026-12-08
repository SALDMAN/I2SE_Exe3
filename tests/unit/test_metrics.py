from elevator_sim.metrics import MetricsCollector
from elevator_sim.models import Call, ServedCall


def served(waiting):
    return ServedCall(Call(0, 0, 0, 1), 0, waiting, waiting)


def test_empty_summary_has_no_division_by_zero():
    assert MetricsCollector().summary() == {"count": 0, "mean_ms": 0, "max_ms": 0}


def test_summary_after_two_calls():
    m = MetricsCollector()
    m.on_served(served(1000))
    m.on_served(served(3000))
    assert m.summary() == {"count": 2, "mean_ms": 2000, "max_ms": 3000}


def call_served(pid, waiting):
    return ServedCall(Call(0, 0, 0, 1, pid), 0, waiting, waiting)


def test_passenger_mean_sums_each_passengers_waits():
    from elevator_sim.metrics import passenger_mean_wait_ms

    calls = [call_served(0, 10_000), call_served(0, 20_000), call_served(1, 30_000), call_served(5, 99_000)]
    assert passenger_mean_wait_ms(calls, 2) == 30_000  # one-off passenger 5 is ignored


def test_passenger_mean_is_none_without_scheduled_passengers():
    from elevator_sim.metrics import passenger_mean_wait_ms

    assert passenger_mean_wait_ms([call_served(5, 1000)], 0) is None


def test_passenger_with_no_served_call_lowers_the_mean():
    from elevator_sim.metrics import passenger_mean_wait_ms

    assert passenger_mean_wait_ms([call_served(0, 10_000)], 2) == 5_000


def test_percentile_nearest_rank():
    from elevator_sim.metrics import percentile_ms

    assert percentile_ms([], 95) == 0
    assert percentile_ms([5], 95) == 5
    values = list(range(1, 21))
    assert percentile_ms(values, 95) == 19
    assert percentile_ms(values, 100) == 20
    assert percentile_ms(list(reversed(values)), 50) == 10
