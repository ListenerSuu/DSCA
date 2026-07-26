from typing import Any, Dict, List

from .llm_client import JsonChatClient


SYSTEM_PROMPT = """You generate plausible PostgreSQL interpretations for ambiguous text-to-SQL tasks.
Return only JSON. Do not execute SQL. Each candidate must be syntactically plausible PostgreSQL and must encode a distinct interpretation of the user query."""


def generate_sql_candidates(
    record: Dict[str, Any],
    db_schema: str,
    external_knowledge: str,
    model: str = "gpt-4o-mini",
    num_candidates: int = 5,
    api_base: str = "",
) -> List[Dict[str, Any]]:
    query = record.get("amb_user_query") or record.get("query") or ""
    db_name = record.get("selected_database", "")
    prompt = f"""
Database: {db_name}

Ambiguous user query:
{query}

Database schema:
{db_schema}

Available external knowledge:
{external_knowledge}

Generate {num_candidates} diverse SQL candidates. For each candidate include:
- candidate_id: c1, c2, ...
- sql: PostgreSQL query
- assumption: the interpretation behind this SQL
- ambiguity_focus: short name of the ambiguity it resolves differently
- confidence: a number between 0 and 1

Return JSON with this shape:
{{
  "candidates": [
    {{
      "candidate_id": "c1",
      "sql": "SELECT ...",
      "assumption": "...",
      "ambiguity_focus": "...",
      "confidence": 0.6
    }}
  ]
}}
"""
    fallback = {"candidates": []}
    client = JsonChatClient(model=model, base_url=api_base or None, temperature=0.8)
    result = client.complete_json(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        fallback=fallback,
    )
    candidates = result.get("candidates", [])
    if not isinstance(candidates, list):
        return []
    normalized: List[Dict[str, Any]] = []
    for i, item in enumerate(candidates[:num_candidates], start=1):
        if not isinstance(item, dict):
            continue
        sql = str(item.get("sql", "")).strip()
        if not sql:
            continue
        normalized.append(
            {
                "candidate_id": str(item.get("candidate_id") or f"c{i}"),
                "sql": sql,
                "assumption": str(item.get("assumption", "")).strip(),
                "ambiguity_focus": str(item.get("ambiguity_focus", "")).strip(),
                "confidence": item.get("confidence", None),
            }
        )
    return normalized
