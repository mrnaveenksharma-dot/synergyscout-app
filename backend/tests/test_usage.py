"""Tests for the usage ledger (Settings → resource usage)."""

import pytest

from app.services import usage


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    store = usage.UsageStore(path=tmp_path / "usage.json")
    monkeypatch.setattr(usage, "_store", store)
    yield store


def test_usage_records_and_resets_buckets(isolated_store):
    isolated_store.record("llm:gpt-4o-mini", tokens=120)
    isolated_store.record("llm:gpt-4o-mini", tokens=80)
    isolated_store.record("serper")

    summary = isolated_store.summary()
    by_name = {item["name"]: item for item in summary["items"]}

    assert by_name["llm:gpt-4o-mini"]["day_calls"] == 2
    assert by_name["llm:gpt-4o-mini"]["day_tokens"] == 200
    assert by_name["llm:gpt-4o-mini"]["month_calls"] == 2
    assert by_name["serper"]["day_calls"] == 1
    assert by_name["serper"]["day_tokens"] == 0


def test_usage_empty_store(isolated_store):
    assert isolated_store.summary()["items"] == []
