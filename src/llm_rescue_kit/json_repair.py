"""Repair broken JSON returned by LLMs.

LLMs often return JSON that is *almost* valid:

* wrapped in markdown code fences (```json ... ```)
* surrounded by chatty text ("Sure! Here is the JSON: ...")
* with trailing commas, single quotes, comments or unquoted keys
* with Python literals (True / False / None)
* cut off mid-way because of ``max_tokens`` (unclosed strings / brackets)

``repair_json`` fixes these cases and ``parse_llm_json`` returns the parsed
Python object, optionally validated against a simple schema.
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Dict, Optional, Union

__all__ = [
    "JSONRepairError",
    "SchemaError",
    "repair_json",
    "parse_llm_json",
    "validate_schema",
]


class JSONRepairError(ValueError):
    """Raised when the text cannot be turned into valid JSON."""


class SchemaError(ValueError):
    """Raised when parsed JSON does not match the expected schema."""


_FENCE_RE = re.compile(r"```(?:json|JSON|javascript|js)?\s*\n?(.*?)(?:```|$)", re.DOTALL)
_LITERALS = {"True": "true", "False": "false", "None": "null",
             "true": "true", "false": "false", "null": "null"}


def _strip_fences(text: str) -> str:
    match = _FENCE_RE.search(text)
    if match and match.group(1).strip():
        return match.group(1)
    return text


def _find_start(text: str) -> int:
    positions = [p for p in (text.find("{"), text.find("[")) if p != -1]
    if not positions:
        raise JSONRepairError("No JSON object or array found in the text.")
    return min(positions)


def _strip_trailing_comma(out: list) -> None:
    """Remove a trailing comma (and whitespace after it) from the output buffer."""
    i = len(out) - 1
    while i >= 0 and out[i].isspace():
        i -= 1
    if i >= 0 and out[i] == ",":
        del out[i:]


def _next_non_space(text: str, i: int) -> str:
    while i < len(text) and text[i].isspace():
        i += 1
    return text[i] if i < len(text) else ""


def repair_json(text: str) -> str:
    """Return a repaired JSON string.

    Raises :class:`JSONRepairError` if the result still is not valid JSON.
    """
    if not isinstance(text, str):
        raise TypeError("repair_json expects a string")

    # Fast path: already valid.
    stripped = text.strip()
    try:
        json.loads(stripped)
        return stripped
    except (json.JSONDecodeError, ValueError):
        pass

    text = _strip_fences(text)
    text = text[_find_start(text):]

    out: list = []
    stack: list = []
    i = 0
    n = len(text)
    in_string = False
    quote = ""

    while i < n:
        ch = text[i]

        if in_string:
            if ch == "\\" and i + 1 < n:
                nxt = text[i + 1]
                if quote == "'" and nxt == "'":
                    out.append("'")  # \' is not valid JSON, plain ' is fine
                else:
                    out.append(ch + nxt)
                i += 2
                continue
            if ch == quote:
                out.append('"')
                in_string = False
            elif ch == '"':  # double quote inside a single-quoted string
                out.append('\\"')
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\t":
                out.append("\\t")
            else:
                out.append(ch)
            i += 1
            continue

        # Outside a string
        if ch in "\"'":
            in_string = True
            quote = ch
            out.append('"')
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            end = text.find("\n", i)
            i = n if end == -1 else end
            continue
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
            out.append(ch)
        elif ch in "}]":
            if not stack:
                break
            _strip_trailing_comma(out)
            out.append(stack.pop())
            if not stack:
                break  # top-level value finished: ignore trailing prose
        elif ch.isalpha() or ch == "_":
            j = i
            while j < n and (text[j].isalnum() or text[j] in "_$-"):
                j += 1
            word = text[i:j]
            if _next_non_space(text, j) == ":" and stack and stack[-1] == "}":
                out.append(json.dumps(word))  # unquoted key
            elif word in _LITERALS:
                out.append(_LITERALS[word])
            else:
                out.append(word)
            i = j
            continue
        else:
            out.append(ch)
        i += 1

    # Output was cut off: close what is still open.
    if in_string:
        out.append('"')
    if stack:
        _strip_trailing_comma(out)
        # a dangling "key": with no value
        tail = "".join(out).rstrip()
        if tail.endswith(":"):
            out.append(" null")
        while stack:
            _strip_trailing_comma(out)
            out.append(stack.pop())

    result = "".join(out).strip()
    try:
        json.loads(result)
    except (json.JSONDecodeError, ValueError) as exc:
        raise JSONRepairError(f"Could not repair JSON: {exc}") from exc
    return result


_TYPE_MAP = {
    "string": str, "str": str,
    "number": (int, float), "float": (int, float),
    "integer": int, "int": int,
    "boolean": bool, "bool": bool,
    "array": list, "list": list,
    "object": dict, "dict": dict,
    "null": type(None),
}

SchemaLike = Union[Dict[str, Any], Callable[[Any], Any], type]


def validate_schema(data: Any, schema: Dict[str, Any], path: str = "$") -> None:
    """Validate ``data`` against a tiny, dependency-free schema.

    Schema format (a small subset of JSON Schema)::

        {"type": "object",
         "required": ["name", "age"],
         "properties": {"name": {"type": "string"},
                        "age": {"type": "integer"},
                        "tags": {"type": "array", "items": {"type": "string"}}}}
    """
    expected = schema.get("type")
    if expected:
        types = expected if isinstance(expected, list) else [expected]
        py_types = tuple(t for name in types for t in
                         (_TYPE_MAP[name] if isinstance(_TYPE_MAP[name], tuple) else (_TYPE_MAP[name],)))
        ok = isinstance(data, py_types)
        # bool is a subclass of int in Python; don't accept it as a number
        if ok and isinstance(data, bool) and not any(t in ("boolean", "bool") for t in types):
            ok = False
        if not ok:
            raise SchemaError(f"{path}: expected {expected}, got {type(data).__name__}")

    if "enum" in schema and data not in schema["enum"]:
        raise SchemaError(f"{path}: {data!r} is not one of {schema['enum']!r}")

    if isinstance(data, dict):
        for key in schema.get("required", []):
            if key not in data:
                raise SchemaError(f"{path}: missing required key '{key}'")
        for key, sub in schema.get("properties", {}).items():
            if key in data:
                validate_schema(data[key], sub, f"{path}.{key}")
    if isinstance(data, list) and "items" in schema:
        for idx, item in enumerate(data):
            validate_schema(item, schema["items"], f"{path}[{idx}]")


def parse_llm_json(text: str, schema: Optional[SchemaLike] = None) -> Any:
    """Repair, parse and (optionally) validate JSON produced by an LLM.

    ``schema`` can be:

    * a dict schema (see :func:`validate_schema`)
    * a Pydantic model class (``model_validate`` is used if present)
    * any callable that takes the parsed data and returns / raises
    """
    data = json.loads(repair_json(text))
    if schema is None:
        return data
    if isinstance(schema, dict):
        validate_schema(data, schema)
        return data
    if hasattr(schema, "model_validate"):  # Pydantic v2
        return schema.model_validate(data)
    if hasattr(schema, "parse_obj"):  # Pydantic v1
        return schema.parse_obj(data)
    if callable(schema):
        return schema(data)
    raise TypeError("schema must be a dict, a Pydantic model or a callable")
