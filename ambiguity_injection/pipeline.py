import json
import os
from typing import Any, Dict, List, Optional

from .candidate_generation import generate_sql_candidates
from .clarification import generate_clarification_questions
from .final_sql import build_final_sql_guidance
from .prioritization import prioritize_ambiguities
from .resources import golden_ambiguity_summary
from .sql_diff import diff_candidates


def _cache_key(record: Dict[str, Any], model: str, num_candidates: int) -> str:
    return f"{record.get('instance_id', record.get('id', 'unknown'))}::{model}::{num_candidates}"


def _load_cache(cache_path: str) -> Dict[str, Dict[str, Any]]:
    if not cache_path or not os.path.exists(cache_path):
        return {}
    cache: Dict[str, Dict[str, Any]] = {}
    with open(cache_path, "r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            item = json.loads(line)
            key = item.get("_cache_key")
            if key:
                cache[key] = item
    return cache


def _append_cache(cache_path: str, item: Dict[str, Any]) -> None:
    if not cache_path:
        return
    directory = os.path.dirname(cache_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(cache_path, "a", encoding="utf-8") as file:
        file.write(json.dumps(item, ensure_ascii=False) + "\n")


def prepare_ambiguity_context(
    record: Dict[str, Any],
    db_schema: str,
    external_knowledge: str,
    model: str = "gpt-4o-mini",
    num_candidates: int = 5,
    api_base: str = "",
    cache_path: str = "",
) -> Dict[str, Any]:
    key = _cache_key(record, model, num_candidates)
    cache = _load_cache(cache_path)
    if key in cache:
        return cache[key]

    candidates = generate_sql_candidates(
        record=record,
        db_schema=db_schema,
        external_knowledge=external_knowledge,
        model=model,
        num_candidates=num_candidates,
        api_base=api_base,
    )
    diff_result = diff_candidates(candidates)
    prioritized = prioritize_ambiguities(diff_result)
    questions = generate_clarification_questions(
        record=record,
        candidates=candidates,
        prioritized_ambiguities=prioritized,
        model=model,
        api_base=api_base,
    )
    context = {
        "_cache_key": key,
        "instance_id": record.get("instance_id"),
        "model": model,
        "num_candidates": num_candidates,
        "candidates": candidates,
        "sql_diff": diff_result,
        "prioritized_ambiguities": prioritized,
        "clarification_questions": questions,
        "golden_ambiguity": golden_ambiguity_summary(record),
    }
    _append_cache(cache_path, context)
    return context


def build_prompt_context(context: Dict[str, Any], max_candidates: int = 5) -> str:
    if not context:
        return ""
    candidates = context.get("candidates", [])[:max_candidates]
    prioritized = context.get("prioritized_ambiguities", [])
    questions = context.get("clarification_questions", [])
    clause_votes = context.get("sql_diff", {}).get("changed_clause_votes", {})
    type_votes = context.get("sql_diff", {}).get("ambiguity_type_votes", {})

    candidate_lines = []
    for item in candidates:
        candidate_lines.append(
            f"- {item.get('candidate_id')}: {item.get('assumption', '')}\n  SQL: {item.get('sql', '')}"
        )
    priority_lines = [
        f"- {item.get('ambiguity_type')}: score={item.get('priority_score')}, evidence={item.get('evidence')}"
        for item in prioritized
    ]
    question_lines = [
        f"- {item.get('question')} (resolves: {', '.join(item.get('targets', []))})"
        for item in questions
    ]

    return f"""

### Ambiguity-First SQL Candidate Analysis
Several plausible SQL interpretations were generated before asking the user. Use this analysis to decide which clarification to ask first, and later use the user's answers to select or adapt the final SQL.

Candidate SQL interpretations:
{chr(10).join(candidate_lines) if candidate_lines else "- No candidate SQL generated."}

Detected ambiguity votes from SQL signature differences:
- ambiguity types: {json.dumps(type_votes, ensure_ascii=False)}
- changed SQL parts: {json.dumps(clause_votes, ensure_ascii=False)}

Priority order:
{chr(10).join(priority_lines) if priority_lines else "- No prioritized ambiguity found."}

Recommended clarification questions:
{chr(10).join(question_lines) if question_lines else "- No generated clarification question."}

Instruction: ask the highest-priority unresolved clarification question first when budget allows. Do not mention SQL candidates, ASTs, or internal ids to the user.
"""


def collect_user_answers_from_conv(
    data_user_dict: Dict[str, Dict[str, Any]],
    instance_id: str,
    turn_i: int,
) -> List[Dict[str, str]]:
    data_user = data_user_dict.get(instance_id, {})
    answers: List[Dict[str, str]] = []
    for t in range(1, turn_i):
        answer = data_user.get(f"prediction_turn_{t}", "")
        if answer:
            answers.append({"question": f"turn_{t}", "answer": str(answer)})
    return answers


def generate_final_sql_guidance(
    context: Optional[Dict[str, Any]],
    user_answers: List[Dict[str, str]],
) -> str:
    return build_final_sql_guidance(context or {}, user_answers)
