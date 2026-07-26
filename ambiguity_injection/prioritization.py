from typing import Any, Dict, List


TYPE_PRIORITY = {
    "filter_or_threshold_ambiguity": 100,
    "schema_linking_ambiguity": 95,
    "aggregation_or_metric_ambiguity": 90,
    "projection_or_metric_ambiguity": 80,
    "join_path_ambiguity": 75,
    "sort_or_ranking_ambiguity": 65,
    "other_sql_interpretation_ambiguity": 40,
}


def prioritize_ambiguities(diff_result: Dict[str, Any], max_items: int = 5) -> List[Dict[str, Any]]:
    votes = diff_result.get("ambiguity_type_votes", {})
    clause_votes = diff_result.get("changed_clause_votes", {})
    items = []
    for amb_type, vote in votes.items():
        score = TYPE_PRIORITY.get(amb_type, 30) + float(vote)
        related = []
        if "filter" in amb_type:
            related = ["where", "predicates"]
        elif "aggregation" in amb_type:
            related = ["aggregates", "group", "having"]
        elif "projection" in amb_type:
            related = ["select", "columns"]
        elif "schema" in amb_type:
            related = ["from", "tables"]
        elif "join" in amb_type:
            related = ["join_tokens"]
        elif "sort" in amb_type:
            related = ["order"]
        evidence = {key: clause_votes.get(key, 0) for key in related if key in clause_votes}
        items.append(
            {
                "ambiguity_type": amb_type,
                "priority_score": score,
                "pairwise_vote_count": vote,
                "evidence": evidence,
            }
        )
    items.sort(key=lambda row: row["priority_score"], reverse=True)
    return items[:max_items]
