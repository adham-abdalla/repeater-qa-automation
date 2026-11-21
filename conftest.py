"""Pytest setup: the @pytest.mark.req("REQ-xx") marker links each test to a requirement.
The requirement IDs are written into the JUnit XML so tools/traceability.py can build the matrix."""
import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "req(*ids): requirement IDs verified by this test")


@pytest.fixture(autouse=True)
def _record_requirements(request, record_property):
    marker = request.node.get_closest_marker("req")
    if marker:
        record_property("requirements", ",".join(marker.args))
