"""航线安全研判的共用规则。

一次研判只采集一次依据（水位观测、气象预警、禁限航令），
判定结论、原因文案和复核留存的依据全部来自同一份证据，
避免各入口分别拼装风险条件后出现结论与原因不一致。
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any, Callable

from app.store import store

WATER_WARNING_LEVEL = "超警戒"
CONFIRMED_STATUS = "已确认"


def _water_reason(row: dict[str, Any]) -> str:
    return f"水位超警戒: {row.get('监测站点')}"


def _weather_reason(row: dict[str, Any]) -> str:
    return f"气象预警: {row.get('预警类型')}-{row.get('预警等级')}"


def _ban_reason(row: dict[str, Any]) -> str:
    return f"禁限航: {row.get('禁航河段')}"


# 三类依据的采集与原因文案：顺序固定为 水位 → 气象 → 禁限航。
_RISK_RULES: tuple[tuple[str, Callable[[dict[str, Any]], bool], Callable[[dict[str, Any]], str]], ...] = (
    (
        "water_gauge",
        lambda row: row.get("当前水位") == WATER_WARNING_LEVEL,
        _water_reason,
    ),
    (
        "weather_alert",
        lambda row: row.get("status") == CONFIRMED_STATUS,
        _weather_reason,
    ),
    (
        "season_ban",
        lambda row: row.get("status") == CONFIRMED_STATUS,
        _ban_reason,
    ),
)

_RECORD_KEYS = {
    "water_gauge": "water_gauges",
    "weather_alert": "weather_alerts",
    "season_ban": "season_bans",
}


def _rows_by_route(module: str, route_id: Any) -> list[dict[str, Any]]:
    """按航线筛选记录。

    未关联航线（route_id 为空）时返回空列表，不能用 None 去匹配
    那些恰好没有 route_id 字段的其他记录。
    """
    if route_id is None or route_id == "":
        return []
    return [
        row for row in store.rows(module)
        if row.get("route_id") == route_id
        or str(row.get("route_id", "")) == str(route_id)
    ]


def _evidence(kind: str, row: dict[str, Any], reason: str) -> dict[str, Any]:
    """生成一条可回查的依据：既说明命中的风险，也保留命中记录的快照。"""
    return {
        "kind": kind,
        "module": kind,
        "record_id": row.get("id"),
        "id": row.get("id"),
        "status": row.get("status"),
        "登记编号": row.get("登记编号"),
        "生效版本": row.get("生效版本"),
        "reason": reason,
        "record": copy.deepcopy(row),
    }


def _basis_id(route_id: Any, evidence: list[dict[str, Any]]) -> str:
    """依据指纹：同一批记录/状态得到同一指纹，换一次发布即可区分。"""
    payload = [
        {
            "kind": item["kind"],
            "id": item.get("record_id"),
            "status": item.get("status"),
            "登记编号": item.get("登记编号"),
            "生效版本": item.get("生效版本"),
            "reason": item.get("reason"),
        }
        for item in evidence
    ]
    raw = json.dumps([str(route_id), payload], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def assess_route_risk(route_id: int) -> dict[str, Any]:
    """采集航线三类依据，并给出唯一一份安全研判结果。

    返回的三类记录保持原有模块字段；warnings 顺序固定为
    水位 → 气象 → 禁限航，且与 safe_to_navigate 出自同一份 evidence。
    """
    route = store.find("route", route_id)

    record_sets = {
        module: _rows_by_route(module, route_id)
        for module, _, _ in _RISK_RULES
    }

    evidence: list[dict[str, Any]] = []
    for module, is_risk, reason_of in _RISK_RULES:
        for row in record_sets[module]:
            if is_risk(row):
                evidence.append(_evidence(module, row, reason_of(row)))

    warnings = [item["reason"] for item in evidence]
    safe_to_navigate = not evidence

    basis = {
        "basis_id": _basis_id(route_id, evidence),
        "route_id": route_id,
        "safe_to_navigate": safe_to_navigate,
        "warnings": list(warnings),
        "evidence": copy.deepcopy(evidence),
        **{
            f"{module}_ids": [row.get("id") for row in rows]
            for module, rows in record_sets.items()
        },
        **{
            key: copy.deepcopy(record_sets[module])
            for module, key in _RECORD_KEYS.items()
        },
    }

    result = {
        "found": route is not None,
        "route_id": route_id,
        "route_from": route.get("起点港", "—") if route else "—",
        "route_to": route.get("终点港", "—") if route else "—",
        "safe_to_navigate": safe_to_navigate,
        "warnings": warnings,
        "risk_basis": basis,
    }
    for module, key in _RECORD_KEYS.items():
        result[key] = record_sets[module]
    return result
