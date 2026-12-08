import pytest

from elevator_sim.allocation import AlgorithmOption, algorithm_options, create_allocator


def test_algorithm_options_list_stupid_and_a_disabled_smart():
    assert algorithm_options() == [
        AlgorithmOption("round_robin", "Stupid", True),
        AlgorithmOption("smart", "Smart", False),
    ]


def test_unavailable_smart_cannot_be_created():
    with pytest.raises(ValueError):
        create_allocator("smart")
