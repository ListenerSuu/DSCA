# Ambiguity-First Framework Integration

This fork keeps the original BIRD-Interact data, budget, user simulator, and evaluation flow, and adds an optional ambiguity-first layer to both pipelines.

## Core Modules

- `ambiguity_injection/candidate_generation.py`: uses an OpenAI-compatible chat model, default `gpt-4o-mini`, to generate multiple plausible PostgreSQL candidates.
- `ambiguity_injection/sql_diff.py`: normalizes SQL and compares clause/signature-level differences across candidates. It runs without extra dependencies and can later be upgraded to `sqlglot`.
- `ambiguity_injection/prioritization.py`: ranks detected ambiguity types from SQL differences.
- `ambiguity_injection/clarification.py`: asks the LLM to turn high-priority ambiguities into concise user-facing clarification questions.
- `ambiguity_injection/final_sql.py`: formats user answers plus candidate SQLs as final SQL generation guidance.
- `ambiguity_injection/pipeline.py`: high-level orchestration and JSONL cache.

## Conv Pipeline

`bird_interact_conv/code/infer_api_system.py` has optional flags:

```bash
--use_ambiguity_framework
--ambiguity_model gpt-4o-mini
--num_sql_candidates 5
--ambiguity_api_base ""
--ambiguity_cache_path outputs/ambiguity_cache.jsonl
```

On turn 1, it loads schema and knowledge exactly as BIRD-Interact originally did, generates SQL candidates, detects ambiguity, and appends the analysis to the system prompt. On final turns it appends final SQL guidance using prior user simulator answers.

## Agent Pipeline

`bird_interact_agent/batch_run_bird_interact/main.py` has the same optional flags. During sample initialization it loads the original schema/knowledge files, prepares ambiguity context, stores it in `record["ambiguity_framework"]`, then the original prompt builder appends it to the initial agent prompt.

The original budget calculation, action costs, ask/submit/execute loop, encoder-decoder user simulator, and evaluation execution remain unchanged.
