import json
import os
from typing import Any, Dict, List, Optional, Tuple


def get_db_name(record: Dict[str, Any]) -> str:
    return record.get("selected_database") or record.get("db_id") or record.get("database", "")


def load_schema_from_template(db_name: str, schema_path_template: str) -> str:
    path = schema_path_template.replace("[[DB_name]]", db_name)
    with open(path, "r", encoding="utf-8") as file:
        return file.read()


def load_knowledge_from_template(
    record: Dict[str, Any],
    kg_path_template: str,
    exclude_masked: bool = True,
) -> Tuple[str, List[Dict[str, Any]]]:
    db_name = get_db_name(record)
    path = kg_path_template.replace("[[DB_name]]", db_name)
    exclude_ids = set()
    if exclude_masked:
        for item in record.get("knowledge_ambiguity", []):
            if "deleted_knowledge" in item:
                exclude_ids.add(item["deleted_knowledge"])

    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            obj = json.loads(line)
            if obj.get("id") in exclude_ids:
                continue
            rows.append(obj)
    return "\n".join(json.dumps(row, ensure_ascii=False) for row in rows), rows


def load_schema_and_knowledge_from_data_base(
    record: Dict[str, Any],
    data_path_base: str,
    exclude_masked: bool = True,
) -> Tuple[str, str, List[Dict[str, Any]]]:
    db_name = get_db_name(record)
    db_dir = os.path.join(data_path_base, db_name)
    schema_path = os.path.join(db_dir, f"{db_name}_schema.txt")
    kg_path = os.path.join(db_dir, f"{db_name}_kb.jsonl")

    with open(schema_path, "r", encoding="utf-8") as file:
        schema = file.read()

    exclude_ids = set()
    if exclude_masked:
        for item in record.get("knowledge_ambiguity", []):
            if "deleted_knowledge" in item:
                exclude_ids.add(item["deleted_knowledge"])

    rows: List[Dict[str, Any]] = []
    if os.path.exists(kg_path):
        with open(kg_path, "r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                obj = json.loads(line)
                if obj.get("id") in exclude_ids:
                    continue
                rows.append(obj)

    knowledge = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    return schema, knowledge, rows


def golden_ambiguity_summary(record: Dict[str, Any]) -> Dict[str, Any]:
    user_amb = record.get("user_query_ambiguity", {})
    return {
        "critical_user_ambiguity": user_amb.get("critical_ambiguity", []),
        "non_critical_user_ambiguity": user_amb.get("non_critical_ambiguity", []),
        "knowledge_ambiguity": record.get("knowledge_ambiguity", []),
        "gold_sql": record.get("sol_sql", ""),
    }
