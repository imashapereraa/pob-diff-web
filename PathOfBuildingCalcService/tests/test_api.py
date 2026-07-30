from typing import Any
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pob_calc_service.engine import PythonEngine
from pob_calc_service.main import create_app


class ReadyEngine:
    ready = True

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def calculate(
        self,
        xml_text: str,
        *,
        request_id: str,
        physical_hit_damage: float | None = None,
    ) -> dict[str, Any]:
        return {
            "schemaVersion": "v1",
            "calculationStatus": "partial",
            "gameDataVersion": "test",
            "requestId": request_id,
            "skills": [
                {
                    "socketGroupIndex": 1,
                    "skillName": "Fireball",
                    "player": {"TotalDPS": 42},
                }
            ],
        }


class FixedFetcher:
    async def fetch(self, _: object) -> bytes:
        import base64
        import zlib

        return base64.urlsafe_b64encode(zlib.compress(b"<PathOfBuilding/>"))


class UnsupportedGameDataFetcher:
    async def fetch(self, _: object) -> bytes:
        import base64
        import zlib

        xml = """<PathOfBuilding>
<Build className="Witch" level="1" mainSocketGroup="1"/>
<Tree><Spec treeVersion="99_99"/></Tree>
</PathOfBuilding>"""
        return base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8")))


class FixtureFetcher:
    async def fetch(self, _: object) -> bytes:
        import base64
        import zlib

        fixture = (
            Path(__file__).resolve().parents[2] / "PathOfBuilding/spec/TestBuilds/3.13/OccVortex.lua"
        ).read_text(encoding="utf-8")
        xml = fixture.split("xml = [[", maxsplit=1)[1].split("]],\n    output", maxsplit=1)[0]
        return base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8")))


class ModernClusterFixtureFetcher:
    async def fetch(self, _: object) -> bytes:
        import base64
        import zlib

        xml = (Path(__file__).with_name("fixtures") / "modern_cluster_build.xml").read_bytes()
        return base64.urlsafe_b64encode(zlib.compress(xml))


def test_health_and_readiness_endpoints() -> None:
    with TestClient(create_app(engine=ReadyEngine(), fetcher=FixedFetcher())) as client:
        health_response = client.get("/healthz")
        assert health_response.json() == {"status": "ok"}
        assert health_response.headers["x-request-id"]
        assert client.get("/readyz").json() == {"status": "ok"}


def test_calculation_endpoint_uses_engine_result() -> None:
    with TestClient(create_app(engine=ReadyEngine(), fetcher=FixedFetcher())) as client:
        response = client.post(
            "/v1/calculations",
            headers={"x-request-id": "request-123"},
            json={"buildUrl": "https://pobb.in/example"},
        )

    assert response.status_code == 200
    assert response.json()["requestId"] == "request-123"
    assert response.json()["calculationStatus"] == "partial"
    assert response.json()["gameDataVersion"] == "test"
    assert response.json()["skills"][0]["player"] == {"TotalDPS": 42}


def test_calculation_endpoint_rejects_unknown_provider() -> None:
    with TestClient(create_app(engine=ReadyEngine(), fetcher=FixedFetcher())) as client:
        response = client.post("/v1/calculations", json={"buildUrl": "https://example.com/build"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_build_url"


def test_python_engine_rejects_malformed_build_document_at_api_boundary() -> None:
    with TestClient(create_app(engine=PythonEngine(), fetcher=FixedFetcher())) as client:
        response = client.post("/v1/calculations", json={"buildUrl": "https://pobb.in/example"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_build_document"


def test_python_engine_rejects_unsupported_game_data_at_api_boundary() -> None:
    with TestClient(create_app(engine=PythonEngine(), fetcher=UnsupportedGameDataFetcher())) as client:
        response = client.post("/v1/calculations", json={"buildUrl": "https://pobb.in/example"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "calculation_failed"
    assert response.json()["error"]["message"] == "The build references unsupported game data."


def test_python_engine_returns_partial_core_defences_for_a_valid_build() -> None:
    with TestClient(create_app(engine=PythonEngine(), fetcher=FixtureFetcher())) as client:
        response = client.post("/v1/calculations", json={"buildUrl": "https://pobb.in/example"})

    assert response.status_code == 200
    body = response.json()
    assert body["calculationStatus"] == "partial"
    assert body["gameDataVersion"] == "3_13"
    assert body["skills"][0]["skillName"] == "Vortex"
    assert body["skills"][0]["player"]["Life"] == 6728
    assert body["skills"][0]["player"]["Armour"] == 2393
    assert body["skills"][0]["player"]["BlockChance"] == 24
    assert body["skills"][0]["player"]["SpellBlockChance"] == 0
    assert body["skills"][0]["player"]["SpellSuppressionChance"] == 0
    assert body["skills"][0]["player"]["SpellSuppressionEffect"] == 50
    assert body["skills"][0]["player"]["LifeRegen"] == 329.616
    assert body["skills"][0]["player"]["ColdTakenHitMult"] == 0.2
    assert body["skills"][0]["player"]["ChaosTakenHitMult"] == pytest.approx(0.256)
    assert body["warnings"][0]["code"] == "partial_calculation"
    warning_codes = {warning["code"] for warning in body["warnings"]}
    assert warning_codes >= {"unsupported_item_modifiers", "unsupported_passive_modifiers"}


def test_python_engine_calculates_modern_nested_skills_and_cluster_nodes() -> None:
    with TestClient(create_app(engine=PythonEngine(), fetcher=ModernClusterFixtureFetcher())) as client:
        response = client.post("/v1/calculations", json={"buildUrl": "https://pobb.in/example"})

    assert response.status_code == 200
    body = response.json()
    assert body["calculationStatus"] == "partial"
    assert body["gameDataVersion"] == "3_29"
    assert body["skills"][0]["socketGroupIndex"] == 4
    assert body["skills"][0]["skillName"] == "Ethereal Knives of the Massacre"
    assert body["skills"][0]["player"]
    warning_codes = {warning["code"] for warning in body["warnings"]}
    assert "unsupported_passive_overrides" in warning_codes
    assert "unsupported_secondary_ascendancy" in warning_codes


def test_python_engine_returns_physical_reduction_only_for_an_explicit_hit_size() -> None:
    with TestClient(create_app(engine=PythonEngine(), fetcher=FixtureFetcher())) as client:
        response = client.post(
            "/v1/calculations",
            json={"buildUrl": "https://pobb.in/example", "physicalHitDamage": 1_230},
        )

    assert response.status_code == 200
    assert response.json()["skills"][0]["player"]["PhysicalDamageReduction"] == 41.8525


def test_calculation_endpoint_rejects_negative_physical_hit_damage() -> None:
    with TestClient(create_app(engine=ReadyEngine(), fetcher=FixedFetcher())) as client:
        response = client.post(
            "/v1/calculations",
            json={"buildUrl": "https://pobb.in/example", "physicalHitDamage": -1},
        )

    assert response.status_code == 422