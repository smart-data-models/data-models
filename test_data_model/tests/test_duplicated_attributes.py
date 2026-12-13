#################################################################################
#  Licensed to the FIWARE Foundation (FF) under one                             #
#  or more contributor license agreements. The FF licenses this file            #
#  to you under the Apache License, Version 2.0 (the "License")                 #
#  you may not use this file except in compliance with the License.             #
#  You may obtain a copy of the License at                                      #
#                                                                               #
#      http://www.apache.org/licenses/LICENSE-2.0                               #
#                                                                               #
#  Unless required by applicable law or agreed to in writing, software          #
#  distributed under the License is distributed on an "AS IS" BASIS,            #
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.     #
#  See the License for the specific language governing permissions and          #
#  limitations under the License.                                               #
#  Author: Alberto Abella                                                       #
#################################################################################
# version 13/12/26 - 1
import json
import os
import jsonref
import urllib.request
import urllib.parse


def extract_attributes_from_payload(payload, parent_path=""):
    """
    Recursively extract all attributes from a JSON payload, including their full paths.
    """
    attributes = set()
    if isinstance(payload, dict):
        for key, value in payload.items():
            full_path = f"{parent_path}.{key}" if parent_path else key
            attributes.add(full_path)
            attributes.update(extract_attributes_from_payload(value, full_path))
    elif isinstance(payload, list):
        for item in payload:
            attributes.update(extract_attributes_from_payload(item, parent_path))
    return attributes


def extract_attributes_from_schema(schema, parent_path="", base_uri=""):
    """
    Recursively extract all attributes defined in a JSON schema, including their full paths.
    Handles $ref references properly by fully resolving them.
    """
    attributes = set()

    # If schema is already a reference that's been resolved by jsonref
    # it might be a proxy object with additional attributes
    schema_dict = dict(schema) if hasattr(schema, '__getitem__') else schema

    # Handle properties
    if "properties" in schema_dict:
        for key, value in schema_dict["properties"].items():
            full_path = f"{parent_path}.{key}" if parent_path else key
            attributes.add(full_path)
            if isinstance(value, dict) or hasattr(value, '__getitem__'):
                attributes.update(extract_attributes_from_schema(value, full_path, base_uri))

    # Handle nested arrays
    if "items" in schema_dict:
        if isinstance(schema_dict["items"], dict) or hasattr(schema_dict["items"], '__getitem__'):
            attributes.update(extract_attributes_from_schema(schema_dict["items"], parent_path, base_uri))
        elif isinstance(schema_dict["items"], list):
            for item in schema_dict["items"]:
                if isinstance(item, dict) or hasattr(item, '__getitem__'):
                    attributes.update(extract_attributes_from_schema(item, parent_path, base_uri))

    # Handle allOf, anyOf, oneOf
    for combiner in ["allOf", "anyOf", "oneOf"]:
        if combiner in schema_dict:
            for item in schema_dict[combiner]:
                attributes.update(extract_attributes_from_schema(item, parent_path, base_uri))

    # Handle additionalProperties if it's an object schema
    if "additionalProperties" in schema_dict and isinstance(schema_dict["additionalProperties"], dict):
        attributes.update(extract_attributes_from_schema(schema_dict["additionalProperties"], parent_path, base_uri))

    # removing languageMap for languageMap properties
    filtered_attributes = [item.replace('.languageMap', '') for item in attributes]

    return filtered_attributes


def extract_json_property_paths(schema, parent_path=""):
    """
    Return the paths of the attributes declared as JsonProperty ("JsonProperty. ..." description).
    Their content is raw JSON (ETSI GS CIM 009 V1.8.1, clause 4.5.24), never described by the schema,
    so the attributes found inside them in a payload must not be checked.
    """
    paths = set()
    schema_dict = dict(schema) if hasattr(schema, '__getitem__') else schema
    if not isinstance(schema_dict, dict):
        return paths
    if "properties" in schema_dict:
        for key, value in schema_dict["properties"].items():
            full_path = f"{parent_path}.{key}" if parent_path else key
            if hasattr(value, '__getitem__') and str(dict(value).get("description", "")).startswith("JsonProperty"):
                paths.add(full_path)
            elif isinstance(value, dict) or hasattr(value, '__getitem__'):
                paths.update(extract_json_property_paths(value, full_path))
    for combiner in ["allOf", "anyOf", "oneOf"]:
        if combiner in schema_dict:
            for item in schema_dict[combiner]:
                paths.update(extract_json_property_paths(item, parent_path))
    return paths


def test_duplicated_attributes(repo_to_test, options):
    """
    Test that all attributes in the JSON payload are defined in the schema.
    Returns:
        test_name (str): Name of the test.
        success (bool): True if all attributes are defined, False otherwise.
        output (list): List of messages describing the results of the test.
    """
    schema_file = os.path.join(repo_to_test, "schema.json")
    payload_file = os.path.join(repo_to_test, "examples/example.json")

    if not os.path.exists(schema_file):
        return "Checking that all payload attributes are defined in the schema", False, ["Schema file not found."]
    if not os.path.exists(payload_file):
        return "Checking that all payload attributes are defined in the schema", False, ["Payload file not found."]

    # Normalize the base URI to ensure proper resolution of references
    schema_dir = os.path.dirname(os.path.abspath(schema_file))
    base_uri = urllib.parse.urljoin('file:', urllib.request.pathname2url(schema_dir))

    # Load the schema and fully resolve all $ref references using jsonref
    with open(schema_file, 'r') as f:
        schema = jsonref.loads(
            json.dumps(json.load(f)),
            base_uri=base_uri,
            lazy_load=False,
            load_on_repr=True
        )

    # Load the payload
    with open(payload_file, 'r') as f:
        payload = json.load(f)

    output = []

    # Extract attributes from the payload and schema
    payload_attributes = extract_attributes_from_payload(payload)
    schema_attributes = extract_attributes_from_schema(schema, base_uri=base_uri)

    # The content of a JsonProperty is raw JSON not described by the schema: skip what is inside
    json_property_paths = extract_json_property_paths(schema)
    payload_attributes = {attribute for attribute in payload_attributes
                          if not any(attribute.startswith(path + ".") for path in json_property_paths)}

    # Debug information if needed
    output.append(f"Schema attributes: {sorted(schema_attributes)}")
    output.append(f"Payload attributes: {sorted(payload_attributes)}")

    # Check for attributes in the payload that are not in the schema
    undefined_attributes = []
    for attribute in payload_attributes:
        if attribute not in schema_attributes:
            undefined_attributes.append(attribute)

    if undefined_attributes:
        output.append("The following attributes in the payload are not defined in the schema:")
        for attribute in sorted(undefined_attributes):
            output.append(f"*** Attribute '{attribute}' in the payload is not defined in the schema.")

    # Determine if the test was successful
    success = len(undefined_attributes) == 0

    test_name = "Checking that all payload attributes are defined in the schema"
    return test_name, success, output