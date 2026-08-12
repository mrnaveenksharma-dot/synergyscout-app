"""Pytest fixtures: isolate provider quota state between tests.

The provider QuotaStore persists to ~/.synergyscout/provider_quota.json, so a
real pipeline run can exhaust a provider's quota and make tests that depend on
a provider being "available" fail. Reset the in-memory counters before every
test so the federation always sees a fresh quota.
"""

import pytest

from app.services import providers


@pytest.fixture(autouse=True)
def _reset_provider_quota():
    providers._store.counters.clear()
    yield
    providers._store.counters.clear()
