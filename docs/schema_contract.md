(:Person {id, name, seniority, timezone, rate_usd_h, skills:[...], years_of_experience?})
(:Skill {name})

(:Project {id, name, client, domain, start_date, end_date, budget_usd?})

relacje:

(p)-[:HAS_SKILL]->(s)

(p)-[:WORKED_ON {start_date, end_date, allocation_pct}]->(proj)

(p)-[:EDUCATED_AT]->(u:University {name, grad_year})
