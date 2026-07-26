import re
from collections import Counter
from typing import Any, Dict, Iterable, List, Tuple


CLAUSE_ORDER = ["select", "from", "where", "group", "having", "order", "limit"]
CLAUSE_PATTERN = re.compile(
    r"\b(select|from|where|group\s+by|having|order\s+by|limit)\b",
    flags=re.IGNORECASE,
)


def normalize_sql(sql: str) -> str:
    sql = re.sub(r"--.*?$", " ", sql, flags=re.MULTILINE)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql = re.sub(r"\s+", " ", sql).strip()
    return sql.rstrip(";")


def split_top_level_csv(text: str) -> List[str]:
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    quote = ""
    for char in text:
        if quote:
            buf.append(char)
            if char == quote:
                quote = ""
            continue
        if char in ["'", '"']:
            quote = char
            buf.append(char)
            continue
        if char == "(":
            depth += 1
        elif char == ")" and depth > 0:
            depth -= 1
        if char == "," and depth == 0:
            part = "".join(buf).strip()
            if part:
                parts.append(part)
            buf = []
        else:
            buf.append(char)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _clause_key(raw: str) -> str:
    return raw.lower().replace(" by", "")


def extract_clauses(sql: str) -> Dict[str, str]:
    normalized = normalize_sql(sql)
    matches = list(CLAUSE_PATTERN.finditer(normalized))
    clauses: Dict[str, str] = {}
    for idx, match in enumerate(matches):
        key = _clause_key(match.group(1))
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(normalized)
        clauses[key] = normalized[start:end].strip()
    return clauses


def _tokens(text: str) -> List[str]:
    return re.findall(r"[A-Za-z_][A-Za-z0-9_\.]*|'[^']*'|[0-9]+(?:\.[0-9]+)?|[<>=!]+", text.lower())


def _columns_from_select(select_text: str) -> List[str]:
    cols = []
    for item in split_top_level_csv(select_text):
        item = re.sub(r"\s+as\s+\w+$", "", item, flags=re.IGNORECASE).strip()
        cols.append(item.lower())
    return cols


def _aggregates(text: str) -> List[str]:
    return re.findall(r"\b(count|sum|avg|min|max|stddev|variance)\s*\(", text.lower())


def _predicates(where_text: str) -> List[str]:
    if not where_text:
        return []
    return [part.strip().lower() for part in re.split(r"\s+(?:and|or)\s+", where_text, flags=re.IGNORECASE) if part.strip()]


def _tables(sql: str) -> List[str]:
    found = re.findall(
        r"\bfrom\s+([A-Za-z_][A-Za-z0-9_]*)|\bjoin\s+([A-Za-z_][A-Za-z0-9_]*)",
        " " + normalize_sql(sql),
        re.IGNORECASE,
    )
    tables = []
    for left, right in found:
        table = left or right
        if table:
            tables.append(table.lower())
    return tables


def sql_signature(sql: str) -> Dict[str, Any]:
    clauses = extract_clauses(sql)
    select = clauses.get("select", "")
    where = clauses.get("where", "")
    from_clause = clauses.get("from", "")
    return {
        "normalized_sql": normalize_sql(sql),
        "clauses": clauses,
        "columns": sorted(set(_columns_from_select(select))),
        "tables": sorted(set(_tables(sql))),
        "aggregates": sorted(_aggregates(select + " " + clauses.get("having", ""))),
        "predicates": sorted(_predicates(where)),
        "join_tokens": sorted(tok for tok in _tokens(from_clause) if tok in {"join", "left", "right", "inner", "outer", "full"}),
        "order": _tokens(clauses.get("order", "")),
        "group": _tokens(clauses.get("group", "")),
    }


def _as_hashable_list(values: Iterable[Any]) -> List[str]:
    return sorted(str(v) for v in values)


def compare_signatures(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    changed = []
    for key in ["columns", "tables", "aggregates", "predicates", "join_tokens", "order", "group"]:
        if _as_hashable_list(a.get(key, [])) != _as_hashable_list(b.get(key, [])):
            changed.append(key)
    a_clauses = a.get("clauses", {})
    b_clauses = b.get("clauses", {})
    for clause in CLAUSE_ORDER:
        if a_clauses.get(clause, "") != b_clauses.get(clause, ""):
            changed.append(clause)
    return sorted(set(changed))


def ambiguity_type_from_changes(changes: List[str]) -> str:
    types = ambiguity_types_from_changes(changes)
    return types[0] if types else "other_sql_interpretation_ambiguity"


def ambiguity_types_from_changes(changes: List[str]) -> List[str]:
    change_set = set(changes)
    types = []
    if {"where", "predicates"} & change_set:
        types.append("filter_or_threshold_ambiguity")
    if {"aggregates", "group", "having"} & change_set:
        types.append("aggregation_or_metric_ambiguity")
    if {"columns", "select"} & change_set:
        types.append("projection_or_metric_ambiguity")
    if {"tables", "from"} & change_set:
        types.append("schema_linking_ambiguity")
    if {"join_tokens"} & change_set:
        types.append("join_path_ambiguity")
    if {"order"} & change_set:
        types.append("sort_or_ranking_ambiguity")
    return types or ["other_sql_interpretation_ambiguity"]


def diff_candidates(candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    signatures = {item["candidate_id"]: sql_signature(item.get("sql", "")) for item in candidates}
    pairwise = []
    clause_votes: Counter = Counter()
    type_votes: Counter = Counter()
    for i, left in enumerate(candidates):
        for right in candidates[i + 1 :]:
            left_id = left["candidate_id"]
            right_id = right["candidate_id"]
            changes = compare_signatures(signatures[left_id], signatures[right_id])
            for change in changes:
                clause_votes[change] += 1
            amb_types = ambiguity_types_from_changes(changes)
            for amb_type in amb_types:
                type_votes[amb_type] += 1
            pairwise.append(
                {
                    "left": left_id,
                    "right": right_id,
                    "changed_clauses": changes,
                    "ambiguity_type": amb_types[0],
                    "ambiguity_types": amb_types,
                }
            )
    return {
        "signatures": signatures,
        "pairwise_comparisons": pairwise,
        "changed_clause_votes": dict(clause_votes.most_common()),
        "ambiguity_type_votes": dict(type_votes.most_common()),
    }
