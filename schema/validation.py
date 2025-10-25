"""
Schema validation utilities for FactSet extraction.
Validates JSON outputs against the strict schema.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

try:
    import jsonschema
    from jsonschema import validate, ValidationError, Draft7Validator
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


SCHEMA_PATH = Path(__file__).parent / "factset.schema.json"


@dataclass
class ValidationResult:
    """Result of schema validation"""
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    fact_count: int = 0
    dropped_span_count: int = 0


def load_schema() -> Dict[str, Any]:
    """Load the JSON Schema from file"""
    with open(SCHEMA_PATH, 'r') as f:
        return json.load(f)


def validate_factset(data: Dict[str, Any]) -> ValidationResult:
    """
    Validate a FactSet JSON object against the schema.

    Args:
        data: The FactSet JSON object to validate

    Returns:
        ValidationResult with validation status and any errors
    """
    if not HAS_JSONSCHEMA:
        return ValidationResult(
            is_valid=False,
            errors=["jsonschema library not installed. Run: pip install jsonschema"]
        )

    result = ValidationResult(is_valid=True)
    schema = load_schema()

    # Validate against JSON Schema
    try:
        validate(instance=data, schema=schema)
    except ValidationError as e:
        result.is_valid = False
        result.errors.append(f"Schema validation error: {e.message}")
        if e.path:
            result.errors.append(f"  at path: {' -> '.join(str(p) for p in e.path)}")
        return result

    # Additional semantic validations
    result.fact_count = len(data.get("facts", []))
    result.dropped_span_count = len(data.get("dropped_spans", []))

    # Check facts
    for i, fact in enumerate(data.get("facts", [])):
        # Check evidence span is not empty or too short
        evidence = fact.get("evidence", {})
        span = evidence.get("span", "")
        if len(span) < 10 and not span.strip():
            result.warnings.append(
                f"Fact {i}: evidence.span is very short or empty: '{span}'"
            )

        # Check that required qualifiers are present for certain predicates
        predicate = fact.get("predicate")
        qualifiers = fact.get("qualifiers", {})

        if predicate == "has_step" and "step_index" not in qualifiers:
            result.errors.append(
                f"Fact {i}: 'has_step' predicate requires 'step_index' qualifier"
            )
            result.is_valid = False

        if predicate == "has_range":
            if not all(k in qualifiers for k in ["range_min", "range_max", "unit"]):
                result.errors.append(
                    f"Fact {i}: 'has_range' requires 'range_min', 'range_max', and 'unit'"
                )
                result.is_valid = False

        if predicate == "angle" and "angle_deg" not in qualifiers:
            result.errors.append(
                f"Fact {i}: 'angle' predicate requires 'angle_deg' qualifier"
            )
            result.is_valid = False

        if predicate == "temperature" and "temperature_c" not in qualifiers:
            result.errors.append(
                f"Fact {i}: 'temperature' predicate requires 'temperature_c' qualifier"
            )
            result.is_valid = False

        if predicate == "reps" and "reps" not in qualifiers:
            result.errors.append(
                f"Fact {i}: 'reps' predicate requires 'reps' qualifier"
            )
            result.is_valid = False

        if predicate == "ratio" and "ratio" not in qualifiers:
            result.errors.append(
                f"Fact {i}: 'ratio' predicate requires 'ratio' qualifier"
            )
            result.is_valid = False

        # Check for pricing/currency in has_value (should be filtered)
        if predicate == "has_value":
            obj_text = fact.get("object_text", "")
            if any(symbol in obj_text for symbol in ["$", "€", "£", "USD", "EUR", "GBP"]):
                result.warnings.append(
                    f"Fact {i}: 'has_value' contains currency/pricing, should be dropped by gate"
                )

    # Check dropped spans
    for i, dropped in enumerate(data.get("dropped_spans", [])):
        if len(dropped.get("span", "")) < 5:
            result.warnings.append(
                f"Dropped span {i}: span is very short"
            )

    return result


def validate_factset_strict(data: Dict[str, Any]) -> Tuple[bool, list[str]]:
    """
    Strict validation - returns only boolean and error list.

    Args:
        data: The FactSet JSON object to validate

    Returns:
        (is_valid, errors)
    """
    result = validate_factset(data)
    return result.is_valid, result.errors


def validate_json_string(json_str: str) -> ValidationResult:
    """
    Validate a JSON string representing a FactSet.

    Args:
        json_str: JSON string to validate

    Returns:
        ValidationResult
    """
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        return ValidationResult(
            is_valid=False,
            errors=[f"Invalid JSON: {e.msg} at line {e.lineno}, col {e.colno}"]
        )

    return validate_factset(data)


def get_schema_summary() -> Dict[str, Any]:
    """Get a summary of the schema structure"""
    schema = load_schema()
    return {
        "title": schema.get("title"),
        "fact_classes": schema["$defs"]["Fact"]["properties"]["class"]["enum"],
        "predicates": schema["$defs"]["Fact"]["properties"]["predicate"]["enum"],
        "entity_types": schema["$defs"]["Fact"]["properties"]["subject_type"]["enum"],
        "max_facts": schema["properties"]["facts"]["maxItems"],
        "dropped_reasons": schema["$defs"]["Dropped"]["properties"]["reason"]["enum"],
    }


__all__ = [
    'ValidationResult',
    'load_schema',
    'validate_factset',
    'validate_factset_strict',
    'validate_json_string',
    'get_schema_summary',
    'SCHEMA_PATH',
]
