from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from dotenv import load_dotenv

from db.neo4j_conn import get_graph

load_dotenv()

def ingest_assignments_json(path: str) -> dict:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    graph = get_graph()

    # Oczekiwany format: list rekordów
    # {
    #   "person_id": "p1",
    #   "name": "Jan Kowalski",
    #   "seniority": "Senior",
    #   "timezone": "Pacific",
    #   "rate_per_hour": 120,
    #   "project_id": "proj1",
    #   "project_name": "ML Scoring",
    #   "domain": "ML",
    #   "start_date": "2025-11-01",
    #   "end_date": "2026-01-15",
    #   "allocation_pct": 50,
    #   "outcome_score": 0.9
    # }
    q = """
    MERGE (p:Person {id: $person_id})
      ON CREATE SET p.name=$name
      SET p.seniority=$seniority, p.timezone=$timezone, p.rate_per_hour=$rate_per_hour

    MERGE (pr:Project {id: $project_id})
      ON CREATE SET pr.name=$project_name
      SET pr.domain=$domain, pr.outcome_score=$outcome_score

    MERGE (p)-[r:WORKED_ON {project_id: $project_id, start_date: date($start_date), end_date: date($end_date)}]->(pr)
      SET r.allocation_pct=$allocation_pct
    """

    for row in payload:
        graph.query(q, params=row)

    return {"ingested": len(payload), "file": path}

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--assignments", required=True)
    args = parser.parse_args()
    print(ingest_assignments_json(args.assignments))
