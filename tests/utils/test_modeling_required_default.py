"""Regression tests for issue 08: a `required` property with a `default`
annotation must stay required and must not accept `None` unless the schema
explicitly allows null.
"""

import pytest
from pydantic import ValidationError

from mcpadapt.utils.modeling import create_model_from_json_schema


def _model(properties, required):
    return create_model_from_json_schema(
        {"type": "object", "properties": properties, "required": required}
    )


def test_required_with_default_stays_required_and_rejects_null():
    M = _model({"limit": {"type": "integer", "default": 10}}, ["limit"])

    field = M.model_fields["limit"]
    assert field.is_required()

    with pytest.raises(ValidationError):
        M.model_validate({})
    with pytest.raises(ValidationError):
        M.model_validate({"limit": None})

    assert M.model_validate({"limit": 20}).limit == 20


def test_required_with_default_type_list_does_not_add_nullability():
    M = _model({"name": {"type": ["string", "integer"], "default": "x"}}, ["name"])

    field = M.model_fields["name"]
    assert field.is_required()

    with pytest.raises(ValidationError):
        M.model_validate({})
    with pytest.raises(ValidationError):
        M.model_validate({"name": None})


def test_required_nullable_anyof_accepts_null_but_not_missing():
    M = _model(
        {"phone": {"anyOf": [{"type": "string"}, {"type": "null"}]}}, ["phone"]
    )

    field = M.model_fields["phone"]
    assert field.is_required()

    assert M.model_validate({"phone": None}).phone is None
    assert M.model_validate({"phone": "123"}).phone == "123"
    with pytest.raises(ValidationError):
        M.model_validate({})


def test_required_nullable_type_list_accepts_null_but_not_missing():
    M = _model({"contact": {"type": ["string", "null"]}}, ["contact"])

    field = M.model_fields["contact"]
    assert field.is_required()

    assert M.model_validate({"contact": None}).contact is None
    with pytest.raises(ValidationError):
        M.model_validate({})


def test_optional_property_with_default_remains_optional():
    M = _model({"limit": {"type": "integer", "default": 10}}, [])

    field = M.model_fields["limit"]
    assert not field.is_required()
    assert field.default == 10
    assert M.model_validate({}).limit == 10
    assert M.model_validate({"limit": 20}).limit == 20
