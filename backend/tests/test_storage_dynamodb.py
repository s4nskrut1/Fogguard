"""Unit tests for DynamoDBRepository serialization and CRUD operations using a fake Table."""

from typing import Any

from app.config import Settings
from app.corridors import DEFAULT_CORRIDORS
from app.models import DataSourceType, FreshnessStatus, WeatherObservation
from app.storage.aws_adapter import DynamoDBRepository


class FakeTable:
    def __init__(self, pk: str, sk: str | None = None):
        self.pk = pk
        self.sk = sk
        self.items: list[dict[str, Any]] = []

    def put_item(self, Item: dict[str, Any]):
        self.items.append(Item)

    def get_item(self, Key: dict[str, Any]):
        for item in self.items:
            if all(item.get(k) == v for k, v in Key.items()):
                return {"Item": item}
        return {}

    def scan(self, Limit: int = 100):
        return {"Items": self.items[:Limit]}

    def delete_item(self, Key: dict[str, Any]):
        self.items = [i for i in self.items if not all(i.get(k) == v for k, v in Key.items())]


class FakeDDBResource:
    def __init__(self):
        self.tables = {
            "fogguard-corridors": FakeTable("corridor_id"),
            "fogguard-observations": FakeTable("corridor_id", "sk"),
            "fogguard-assessments": FakeTable("corridor_id", "sk"),
            "fogguard-alerts": FakeTable("alert_id"),
            "fogguard-subscriptions": FakeTable("subscription_id"),
            "fogguard-audit-logs": FakeTable("log_id"),
        }

    def Table(self, name: str):
        return self.tables[name]


def test_dynamodb_adapter_decimal_roundtrip():
    fake = FakeDDBResource()
    repo = DynamoDBRepository(Settings(), dynamodb_resource=fake)

    repo.seed_corridors([DEFAULT_CORRIDORS[0]])
    loaded = repo.get_corridor(DEFAULT_CORRIDORS[0].corridor_id)
    assert loaded is not None
    assert loaded.length_km == DEFAULT_CORRIDORS[0].length_km

    obs = WeatherObservation(
        corridor_id=DEFAULT_CORRIDORS[0].corridor_id,
        observed_at="2026-12-20T05:00:00Z",
        fetched_at="2026-12-20T05:00:00Z",
        source=DataSourceType.LIVE,
        provider="Open-Meteo",
        observation_kind="model_current",
        visibility_m=450.5,
        temperature_c=6.25,
        freshness=FreshnessStatus.FRESH,
    )
    repo.save_observation(obs)
    assert len(fake.tables["fogguard-observations"].items) == 1
