import os
import sys

# Import the package from this source tree, not from an installed release
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from pysmartdatamodels.utils.common_utils import entity_type_from_schema


def test_returns_the_enum_of_a_single_type():
    assert entity_type_from_schema({"type": "string", "enum": ["DeviceModel"]}) == "DeviceModel"


def test_returns_the_enum_inside_one_of_with_multi_typing():
    type_schema = {
        "oneOf": [
            {"type": "string", "enum": ["DeviceModel"]},
            {"type": "array", "items": {"type": "string"}, "contains": {"const": "DeviceModel"}},
        ]
    }
    assert entity_type_from_schema(type_schema) == "DeviceModel"


def test_returns_the_enum_inside_any_of_with_multi_typing():
    type_schema = {
        "anyOf": [
            {"type": "array", "items": {"type": "string"}, "contains": {"const": "AssetModel"}},
            {"type": "string", "enum": ["AssetModel"]},
        ]
    }
    assert entity_type_from_schema(type_schema) == "AssetModel"


def test_returns_none_when_no_enum_is_declared():
    assert entity_type_from_schema({"type": "string"}) is None
    assert entity_type_from_schema({"type": "array", "items": {"type": "string"}}) is None
