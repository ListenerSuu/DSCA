import json
import os
import re
import time
from typing import Any, Dict, List, Optional

from openai import OpenAI


def _extract_json_object(text: str) -> Dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


class JsonChatClient:
    """Small OpenAI-compatible JSON chat wrapper used by the extension."""

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        base_url: Optional[str] = None,
        api_key_env: str = "OPENAI_API_KEY",
        temperature: float = 0.7,
        max_retries: int = 3,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.max_retries = max_retries
        if model.startswith("deepseek"):
            api_key_env = "DEEPSEEK_API_KEY"
            base_url = base_url or "https://api.deepseek.com"
        api_key = os.environ.get(api_key_env) or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                f"Missing API key. Set {api_key_env} before enabling ambiguity framework."
            )
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def complete_json(self, messages: List[Dict[str, str]], fallback: Dict[str, Any]) -> Dict[str, Any]:
        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or "{}"
                return _extract_json_object(content)
            except Exception as exc:
                last_error = exc
                time.sleep(2 * (attempt + 1))
        result = dict(fallback)
        result["error"] = str(last_error) if last_error else "unknown LLM error"
        return result
