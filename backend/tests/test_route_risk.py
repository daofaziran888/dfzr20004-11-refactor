"""航线安全研判回归：结论、原因与复核依据必须同源，且可回查。

场景：同一条航线先有已确认气象预警，调度员排定航次；
随后在撤回预警、发布航季禁令之间办理发航复核，
最后在禁令发布完成后再复核一次，两次依据仍分别可查。
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _create(module: str, fields: dict) -> int:
    resp = client.post(f"/api/{module}", json={"values": fields})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"], data.get("message")
    return data["entry"]["id"]


def _action(module: str, entry_id: int, action: str) -> dict:
    resp = client.post(f"/api/{module}/{entry_id}/actions", json={"action": action})
    assert resp.status_code == 200
    return resp.json()


def _safety(route_id: int) -> dict:
    resp = client.get(f"/api/pipeline/route/{route_id}/safety")
    assert resp.status_code == 200
    return resp.json()


def _track(voyage_id: int) -> dict:
    resp = client.get(f"/api/pipeline/voyage/{voyage_id}/full-track")
    assert resp.status_code == 200
    return resp.json()


def _review(voyage_id: int, decision: str | None = None) -> dict:
    body = {"decision": decision} if decision else {}
    resp = client.post(f"/api/pipeline/voyage/{voyage_id}/departure-review", json=body)
    assert resp.status_code == 200
    return resp.json()


def _reviews(voyage_id: int) -> dict:
    resp = client.get(f"/api/pipeline/voyage/{voyage_id}/departure-reviews")
    assert resp.status_code == 200
    return resp.json()


def _build_route_with_confirmed_alert() -> tuple[int, int, int, int]:
    route_id = _create("route", {
        "起点港": "研判港A", "终点港": "研判港B", "航程公里": "280公里",
    })
    alert_id = _create("weather_alert", {
        "预警类型": "大风", "影响航段": "研判段", "预警等级": "黄色",
        "route_id": route_id,
    })
    _action("weather_alert", alert_id, "发布预警")

    voyage_id = _create("voyage", {
        "航次编号": "RISK-VOY-001", "计划开航": "2026-12-02", "预计到达": "2026-12-04",
        "vessel_id": 1, "route_id": route_id,
    })
    _action("voyage", voyage_id, "排定航次")
    return route_id, alert_id, voyage_id


def test_only_confirmed_alert_basis_matches_safety_and_track():
    """仅有已确认预警的航线：安全状态与全程跟踪引用同一份研判依据。"""
    route_id, alert_id, voyage_id = _build_route_with_confirmed_alert()

    safety = _safety(route_id)
    assert safety["found"]
    assert not safety["safe_to_navigate"]
    assert safety["warnings"] == ["气象预警: 大风-黄色"]
    assert safety["water_gauges"] == []
    assert safety["season_bans"] == []
    basis = safety["risk_basis"]
    assert basis["safe_to_navigate"] is False
    assert basis["warnings"] == safety["warnings"]
    assert [item["record_id"] for item in basis["evidence"]] == [alert_id]

    track = _track(voyage_id)
    assert track["found"]
    # 跟踪仍按原位置列出三类记录，且与安全状态同源。
    modules = [step["module"] for step in track["chain"]]
    assert modules.count("weather_alert") == 1
    assert "water_gauge" not in modules
    assert "season_ban" not in modules
    weather_steps = [step for step in track["chain"] if step["module"] == "weather_alert"]
    assert weather_steps[0]["data"]["id"] == alert_id
    assert track["risk_basis"]["basis_id"] == basis["basis_id"]
    assert track["risk_basis"]["warnings"] == safety["warnings"]


def test_reviews_between_withdraw_and_publish_keep_separate_basis():
    """撤回预警、发布禁令期间各复核一次，两次采用的风险依据分别可查。"""
    route_id, alert_id, voyage_id = _build_route_with_confirmed_alert()
    original_schedule = {"计划开航": "2026-12-02", "预计到达": "2026-12-04"}

    # 撤回预警；新禁令先不发布。
    _action("weather_alert", alert_id, "撤回记录")
    ban_id = _create("season_ban", {
        "禁航河段": "研判段", "禁航原因": "大风", "开始时间": "2026-12-01",
        "结束时间": "2026-12-05", "route_id": route_id,
    })

    before = _safety(route_id)
    assert before["safe_to_navigate"] is True
    assert before["warnings"] == []
    assert before["weather_alerts"][0]["id"] == alert_id  # 三类记录仍照原字段列出
    assert before["season_bans"][0]["id"] == ban_id

    first = _review(voyage_id)
    assert first["ok"] and first["decision"] == "承认"
    assert first["risk_basis"]["warnings"] == []
    assert first["risk_basis"]["basis_id"] == before["risk_basis"]["basis_id"]

    # 发布禁令后再复核：依据里应出现禁令，结论改为暂缓。
    _action("season_ban", ban_id, "发布禁令")
    after = _safety(route_id)
    assert after["safe_to_navigate"] is False
    assert after["warnings"] == ["禁限航: 研判段"]

    second = _review(voyage_id)
    assert second["ok"] and second["decision"] == "暂缓"
    assert second["risk_basis"]["basis_id"] == after["risk_basis"]["basis_id"]
    assert second["risk_basis"]["basis_id"] != first["risk_basis"]["basis_id"]

    history = _reviews(voyage_id)
    assert history["found"]
    assert len(history["reviews"]) == 2
    assert history["reviews"][0]["decision"] == "承认"
    assert history["reviews"][0]["risk_basis"]["warnings"] == []
    assert history["reviews"][1]["decision"] == "暂缓"
    assert history["reviews"][1]["risk_basis"]["warnings"] == ["禁限航: 研判段"]
    # 原排期保留，且每次复核记录都带当时排期。
    assert history["原排期"] == original_schedule
    assert history["reviews"][0]["原排期"] == original_schedule
    assert history["reviews"][1]["原排期"] == original_schedule
    assert history["reviews"][0]["复核时排期"] == original_schedule

    # 已排航次的状态未被复核改掉。
    voyage = client.get(f"/api/voyage/{voyage_id}").json()
    assert voyage["status"] == "已确认"


def test_unknown_route_and_voyage_without_route_keep_original_shape():
    """航线查不到时返回原结果；未关联航线的航次不补出风险段。"""
    missing = client.get("/api/pipeline/route/999999/safety").json()
    assert missing == {"found": False, "route_id": 999999}

    voyage_id = _create("voyage", {
        "航次编号": "RISK-VOY-NONE", "计划开航": "2026-12-06", "预计到达": "2026-12-07",
    })
    track = _track(voyage_id)
    assert track["found"]
    assert track["route_id"] is None
    assert track["risk_basis"] is None
    modules = [step["module"] for step in track["chain"]]
    assert "water_gauge" not in modules
    assert "weather_alert" not in modules
    assert "season_ban" not in modules

    # 未排定的航次不能办理发航复核。
    draft_review = _review(voyage_id)
    assert draft_review["ok"] is False

    # 已排定但未关联航线：没有可回查的研判依据，也不应补出风险。
    _action("voyage", voyage_id, "排定航次")
    review = _review(voyage_id)
    assert review["found"] is False and review["ok"] is False
