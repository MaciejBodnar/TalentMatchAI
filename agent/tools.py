from __future__ import annotations
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Dict, Optional

import dateparser
from db.neo4j_conn import get_graph

def normalize_time_window(question: str) -> Optional[dict]:
    """
    Minimal time normalizer:
    - "next month"
    - "Q1/Q2/Q3/Q4"
    - "after current project ends" -> handled by Cypher, so None
    """
    now = date.today()

    q = question.lower()

    if "next month" in q:
        first = date(now.year + (1 if now.month == 12 else 0), 1 if now.month == 12 else now.month + 1, 1)
        # end = last day next month
        next2 = date(first.year + (1 if first.month == 12 else 0), 1 if first.month == 12 else first.month + 1, 1)
        end = next2 - timedelta(days=1)
        return {"start": first.isoformat(), "end": end.isoformat()}

    for quarter in ["q1", "q2", "q3", "q4"]:
        if quarter in q:
            year = now.year
            if quarter == "q1":
                start, end = date(year, 1, 1), date(year, 3, 31)
            elif quarter == "q2":
                start, end = date(year, 4, 1), date(year, 6, 30)
            elif quarter == "q3":
                start, end = date(year, 7, 1), date(year, 9, 30)
            else:
                start, end = date(year, 10, 1), date(year, 12, 31)
            return {"start": start.isoformat(), "end": end.isoformat()}

    # Try generic parse like "after 2026-02-01"
    parsed = dateparser.parse(question, settings={"PREFER_DATES_FROM": "future"})
    if parsed:
        dt = parsed.date()
        return {"start": dt.isoformat(), "end": dt.isoformat()}

    return None


def run_cypher(query: str, params: dict | None = None):
    graph = get_graph()

    p = params or {}
    tw = p.get("time_window") or {}
    p.setdefault("time_window", tw)
    p.setdefault("start_date", tw.get("start_date"))
    p.setdefault("end_date", tw.get("end_date"))

    return graph.query(query, params=p)


def calc_total_capacity(time_window: dict, timezone: Optional[str] = None) -> dict:
    """
    Very simple capacity: for each person, capacity = 100 - max(overlapping allocation_pct).
    (In real world: sum overlaps by day/week; here: simple approximation.)
    """
    start = time_window["start"]
    end = time_window["end"]

    q = """
    MATCH (p:Person)
    OPTIONAL MATCH (p)-[w:WORKED_ON]->(pr:Project)
    WHERE w.start_date <= date($end) AND w.end_date >= date($start)
    WITH p, coalesce(max(w.allocation_pct), 0) AS max_alloc
    WHERE ($tz IS NULL OR p.timezone = $tz)
    RETURN p.id AS person_id, p.name AS name, p.seniority AS seniority, p.timezone AS timezone,
           (100 - max_alloc) AS free_pct
    ORDER BY free_pct DESC
    LIMIT 200
    """
    res = run_cypher(q, {"start": start, "end": end, "tz": timezone})
    total = sum(r["free_pct"] for r in res["rows"])
    return {"time_window": time_window, "people": res["rows"], "total_free_pct": total}

def what_if_team_under_budget(rfp: dict, candidate_ids: list[str]) -> dict:
    """
    Minimal what-if:
    - choose cheapest available candidates that satisfy window + budget
    - assumes each candidate contributes `required_allocation_pct / team_size` (very simplified)
    """
    tw = {"start": rfp["start_date"], "end": rfp["end_date"]}
    cap = calc_total_capacity(tw)

    # fetch rates for candidates
    q = """
    MATCH (p:Person)
    WHERE p.id IN $ids
    RETURN p.id AS id, p.name AS name, coalesce(p.rate_per_hour, 0) AS rate_per_hour
    """
    rates = {r["id"]: r for r in run_cypher(q, {"ids": candidate_ids})["rows"]}

    # keep only those with some free capacity
    free_map = {r["person_id"]: r["free_pct"] for r in cap["people"]}
    eligible = []
    for pid in candidate_ids:
        if pid in rates and free_map.get(pid, 0) > 0:
            eligible.append({**rates[pid], "free_pct": free_map.get(pid, 0)})

    eligible.sort(key=lambda x: x["rate_per_hour"])  # cheapest first

    # naive pick: add until budget hit
    picked = []
    total_cost = 0.0
    # assume 160h/month equivalent for cost estimate; adjust as needed
    hours = rfp.get("hours_estimate", 160)
    for e in eligible:
        proj_cost = e["rate_per_hour"] * hours
        if total_cost + proj_cost <= rfp["budget"]:
            picked.append(e)
            total_cost += proj_cost

    return {
        "rfp": rfp,
        "picked": picked,
        "total_cost_estimate": total_cost,
        "budget_ok": total_cost <= rfp["budget"],
        "eligible_count": len(eligible),
    }
