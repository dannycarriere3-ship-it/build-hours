"""One small wrapper around the Claude API that returns validated Pydantic objects."""

from __future__ import annotations

import copy
from typing import Any, TypeVar

from pydantic import BaseModel

MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

T = TypeVar("T", bound=BaseModel)


class ClaudeError(RuntimeError):
    pass


def get_client():
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover - depends on the machine
        raise ClaudeError("Install the SDK first: pip install anthropic") from exc
    # Reads ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
    return anthropic.Anthropic()


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Pydantic JSON schema tightened for strict structured outputs."""
    schema = copy.deepcopy(model.model_json_schema())

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"].keys())
            node.pop("title", None)
            node.pop("default", None)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(schema)
    return schema


def ask(
    system: str,
    prompt: str,
    output: type[T],
    *,
    client=None,
    effort: str = "medium",
    max_tokens: int = 16000,
) -> T:
    """Send one request and return the reply parsed as `output`."""
    client = client or get_client()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        betas=[FALLBACK_BETA],
        fallbacks="default",  # if a safety filter declines, the API retries on a fallback model
        thinking={"type": "adaptive"},
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": strict_schema(output)},
        },
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason == "refusal":
        raise ClaudeError("Claude declined this request. Check the brief for risky claims.")
    if response.stop_reason == "max_tokens":
        raise ClaudeError("The reply was cut off. Ask for fewer items or raise max_tokens.")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise ClaudeError("Claude returned no text.")
    return output.model_validate_json(text)
