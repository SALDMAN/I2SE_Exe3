import pytest

from elevator_sim.allocation import AlgorithmOption, algorithm_options, create_allocator


def test_algorithm_options_list_the_three_algorithms():
    assert algorithm_options() == [
        AlgorithmOption("round_robin", "Stupid", True),
        AlgorithmOption("smart_eta", "Smart v1", True),
        AlgorithmOption("smart", "Smart v2", True),
    ]


def test_unknown_algorithm_cannot_be_created():
    with pytest.raises(ValueError):
        create_allocator("nope")
