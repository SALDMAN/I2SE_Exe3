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
