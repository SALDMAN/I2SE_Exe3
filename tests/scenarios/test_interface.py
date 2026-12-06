"""FR-12, NFR-04: a test allocator runs without engine changes."""
import pytest

@pytest.mark.skip(reason="stage 2: engine not written")
def test_custom_allocator_plugs_in():
    raise NotImplementedError


