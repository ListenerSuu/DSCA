from typing import Any, Dict, List


def build_final_sql_guidance(
    context: Dict[str, Any],
    user_answers: List[Dict[str, str]],
) -> str:
    if not context:
        return ""
    answers = "\n".join(
        f"- Asked: {item.get('question', '')}\n  User answered: {item.get('answer', '')}"
        for item in user_answers
    ) or "- No clarification answer has been collected yet."
    candidates = context.get("candidates", [])
    candidate_lines = []
    for candidate in candidates:
        candidate_lines.append(
            f"- {candidate.get('candidate_id')}: assumption={candidate.get('assumption', '')}; SQL={candidate.get('sql', '')}"
        )
    return f"""

### Ambiguity Framework: Final SQL Guidance
Use the clarification answers below to choose or adapt the most consistent SQL candidate.
If none of the candidates fully matches the answers, synthesize a corrected PostgreSQL query from the candidate set, schema, knowledge, and interaction history.

Clarification answers:
{answers}

Candidate SQL interpretations:
{chr(10).join(candidate_lines)}
"""
