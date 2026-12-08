import pytest

from elevator_sim.allocation import AlgorithmOption, algorithm_options, create_allocator


def test_algorithm_options_list_stupid_and_smart():
    assert algorithm_options() == [
        AlgorithmOption("round_robin", "Stupid", True),
        AlgorithmOption("smart", "Smart", True),
    ]


def test_unknown_algorithm_cannot_be_created():
    with pytest.raises(ValueError):
        create_allocator("nope")
