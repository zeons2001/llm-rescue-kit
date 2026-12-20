import pytest

from llm_rescue_kit import JSONRepairError, SchemaError, parse_llm_json, repair_json


@pytest.mark.parametrize(
    "broken, expected",
    [
        ('{"a": 1}', {"a": 1}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ('Sure! Here is the JSON:\n{"a": 1}\nHope this helps!', {"a": 1}),
        ('{"a": 1, "b": [1, 2, 3,],}', {"a": 1, "b": [1, 2, 3]}),
        ("{'name': 'Ali', 'ok': True, 'x': None}", {"name": "Ali", "ok": True, "x": None}),
        ('{name: "Ali", age: 30}', {"name": "Ali", "age": 30}),
        ('{"a": 1, // comment\n "b": 2 /* block */}', {"a": 1, "b": 2}),
        ('{"items": [{"id": 1}, {"id": 2', {"items": [{"id": 1}, {"id": 2}]}),
        ('{"text": "cut off here', {"text": "cut off here"}),
        ('{"a": 1, "b":', {"a": 1, "b": None}),
        ("{'quote': 'he said \"hi\"'}", {"quote": 'he said "hi"'}),
        ("{'it': 'it\\'s fine'}", {"it": "it's fine"}),
        ('[1, 2, 3', [1, 2, 3]),
        ('{"url": "http://x.com/a"}', {"url": "http://x.com/a"}),
    ],
)
def test_repair_cases(broken, expected):
    assert parse_llm_json(broken) == expected


def test_no_json_raises():
    with pytest.raises(JSONRepairError):
        repair_json("there is no json here")


def test_schema_ok():
    schema = {"type": "object", "required": ["name"],
              "properties": {"name": {"type": "string"},
                             "tags": {"type": "array", "items": {"type": "string"}}}}
    assert parse_llm_json('{"name": "x", "tags": ["a"]}', schema) == {"name": "x", "tags": ["a"]}


def test_schema_missing_key():
    with pytest.raises(SchemaError, match="missing required key 'name'"):
        parse_llm_json('{"age": 3}', {"type": "object", "required": ["name"]})


def test_schema_wrong_type_and_bool_is_not_number():
    with pytest.raises(SchemaError):
        parse_llm_json('{"age": "3"}', {"properties": {"age": {"type": "integer"}}})
    with pytest.raises(SchemaError):
        parse_llm_json('{"age": true}', {"properties": {"age": {"type": "number"}}})


def test_schema_enum():
    with pytest.raises(SchemaError):
        parse_llm_json('{"s": "maybe"}', {"properties": {"s": {"enum": ["yes", "no"]}}})


def test_callable_schema():
    assert parse_llm_json('{"a": 2}', lambda d: d["a"] * 10) == 20
