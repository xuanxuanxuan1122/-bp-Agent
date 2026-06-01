import json
import re
from typing import Any


class JSONParseError(ValueError):
    pass


def strip_json_fence(text: str) -> str:
    content = text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", content, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else content


def parse_json_object(text: str) -> dict[str, Any]:
    content = strip_json_fence(text)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        value = _extract_first_object(content)
    if not isinstance(value, dict):
        raise JSONParseError("LLM output is not a JSON object.")
    return value


def _extract_first_object(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    raise JSONParseError("No valid JSON object found in LLM output.")
