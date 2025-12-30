CLASSIFY_PROMPT = """You are a query router for a Talent/Staffing BI assistant.

Classify the user question into exactly one type:
- counting
- filtering
- aggregation
- multihop
- temporal
- complex

Return JSON only:
{{
  "type": "...",
  "needs_time_window": true/false
}}
Question: {question}
"""

CYPHER_GEN_PROMPT = """You generate a single READ-ONLY Cypher query for Neo4j.
Rules:
- DO NOT write, merge, create, delete, set, remove, call procedures.
- Use MATCH/OPTIONAL MATCH/WITH/WHERE/RETURN/ORDER BY/LIMIT only.
- If you need dates, use date("YYYY-MM-DD") literals.
- Prefer returning small result sets with LIMIT 50.
- Use the following graph schema:

Nodes:
Person(id, name, seniority, timezone, rate_per_hour)
Skill(name)
Certification(name)
Project(id, name, domain, outcome_score)
University(name)
RFP(id, title, received_at, budget, start_date, end_date)
Requirement(type, value, level, must_have)

Relationships:
(Person)-[:HAS_SKILL {{level, years}}]->(Skill)
(Person)-[:WORKED_ON {{start_date, end_date, allocation_pct, project_id}}]->(Project)
(Person)-[:GRADUATED_FROM {{year}}]->(University)
(Person)-[:HAS_CERT]->(Certification)
(RFP)-[:REQUIRES]->(Requirement)
(Requirement)-[:REFERS_TO]->(Skill|Certification|Project|University)

Task:
Write a Cypher query that answers: {question}

If time window is provided, apply it to availability/assignments:
Time window: {time_window}

Return ONLY the Cypher query text.
"""
