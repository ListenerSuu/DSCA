from typing import Any, Dict, List

from .llm_client import JsonChatClient


SYSTEM_PROMPT = """You write concise user-facing clarification questions for text-to-SQL ambiguity.
Do not mention ASTs, SQL candidates, internal candidate ids, or implementation details.
Ask the most decision-changing ambiguity first. Return only JSON."""


def generate_clarification_questions(
    record: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    prioritized_ambiguities: List[Dict[str, Any]],
    model: str = "gpt-4o-mini",
    api_base: str = "",
    max_questions: int = 3,
) -> List[Dict[str, Any]]:
    query = record.get("amb_user_query") or record.get("query") or ""
    prompt = f"""
Ambiguous user query:
{query}

SQL candidate interpretations:
{candidates}

Prioritized ambiguity evidence:
{prioritized_ambiguities}

Write up to {max_questions} clarification questions. Each question should:
- be answerable by the user in one sentence
- distinguish between multiple SQL interpretations
- avoid database/table/column names unless needed for clarity

Return JSON:
{{
  "questions": [
    {{
      "question": "...?",
      "why": "What ambiguity this resolves",
      "targets": ["filter_or_threshold_ambiguity"]
    }}
  ]
}}
"""
    fallback = {"questions": []}
    client = JsonChatClient(model=model, base_url=api_base or None, temperature=0.4)
    result = client.complete_json(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        fallback=fallback,
    )
    questions = result.get("questions", [])
    if not isinstance(questions, list):
        return []
    normalized = []
    for item in questions[:max_questions]:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        if not question:
            continue
        normalized.append(
            {
                "question": question,
                "why": str(item.get("why", "")).strip(),
                "targets": item.get("targets", []),
            }
        )
    return normalized
