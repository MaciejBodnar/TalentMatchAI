def q_senior_with_python():
    return """
    MATCH (p:Person)
    WHERE (p.seniority = "Senior" OR p.level = "Senior" OR p.seniority_level = "Senior")
      AND ( (p)-[:HAS_SKILL]->(:Skill {name:"Python"}) OR "Python" IN coalesce(p.skills, []) )
    RETURN DISTINCT p.name AS name, p.seniority AS seniority, p.timezone AS timezone, p.rate_usd_h AS rate
    ORDER BY name
    """


def q_count_python_available_in_window():
    return """
    WITH date($start_date) AS winStart, date($end_date) AS winEnd
    MATCH (p:Person)
    WHERE ( (p)-[:HAS_SKILL]->(:Skill {name:"Python"}) OR "Python" IN coalesce(p.skills, []) )
    OPTIONAL MATCH (p)-[w:WORKED_ON]->(proj:Project)
    WITH p, collect(w) AS ws, winStart, winEnd
    WITH p, [rel IN ws WHERE rel IS NOT NULL AND date(rel.start_date) <= winEnd AND date(rel.end_date) >= winStart] AS overlapping
    WHERE size(overlapping) = 0
    RETURN count(DISTINCT p) AS available_python_devs
    """
