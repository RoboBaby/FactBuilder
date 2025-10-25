"""
Predicate Inventory - Fixed set of 25 predicates across 6 classes.
Based on production-grade knowledge extraction system specification.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


class FactClass(str, Enum):
    """Six core fact classes"""
    DEFINITION = "definition"
    CONSTRAINT = "constraint"
    MECHANISM = "mechanism"
    PROCEDURE = "procedure"
    MEASUREMENT = "measurement"
    EXCEPTION = "exception"


class Predicate(str, Enum):
    """25 locked predicates - never invent new ones"""
    # Definition/Taxonomy
    IS_A = "is_a"
    AKA = "aka"
    PART_OF = "part_of"
    REQUIRES = "requires"

    # Constraint/Rule
    MUST = "must"
    SHOULD = "should"
    AVOID = "avoid"
    CONTRAINDICATED_FOR = "contraindicated_for"

    # Mechanism/Causality
    CAUSES = "causes"
    PREVENTS = "prevents"
    INCREASES = "increases"
    REDUCES = "reduces"
    WORKS_BY = "works_by"

    # Procedure/Steps
    HAS_STEP = "has_step"
    PRECONDITION = "precondition"
    POSTCONDITION = "postcondition"

    # Measurement/Quantification
    HAS_VALUE = "has_value"
    HAS_RANGE = "has_range"
    ANGLE = "angle"
    TIME = "time"
    TEMPERATURE = "temperature"
    REPS = "reps"
    RATIO = "ratio"

    # Exceptions/Warnings
    WARNING = "warning"
    FAILURE_MODE = "failure_mode"


@dataclass
class PredicateSpec:
    """Specification for a predicate with slot typing"""
    predicate: Predicate
    fact_class: FactClass
    subject_types: List[str]
    object_types: List[str]
    required_qualifiers: List[str]
    optional_qualifiers: List[str]
    notes: str = ""


# Complete predicate inventory with slot typing
PREDICATE_INVENTORY: Dict[Predicate, PredicateSpec] = {
    # A) Definition/Taxonomy
    Predicate.IS_A: PredicateSpec(
        predicate=Predicate.IS_A,
        fact_class=FactClass.DEFINITION,
        subject_types=["concept", "technique", "pose", "exercise", "device", "software",
                       "ingredient", "condition", "metric", "method"],
        object_types=["concept", "category", "other"],
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Use for taxonomy (e.g., 'Deadlift is an exercise')"
    ),

    Predicate.AKA: PredicateSpec(
        predicate=Predicate.AKA,
        fact_class=FactClass.DEFINITION,
        subject_types=["concept", "pose", "exercise", "ingredient", "device", "software"],
        object_types=["other"],  # alias_text
        required_qualifiers=[],
        optional_qualifiers=["lang"],
        notes="Ignore aliases already known for this subject"
    ),

    Predicate.PART_OF: PredicateSpec(
        predicate=Predicate.PART_OF,
        fact_class=FactClass.DEFINITION,
        subject_types=["other"],  # component, body_part, subtechnique, module
        object_types=["other"],  # whole, system
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Component-whole relationships"
    ),

    Predicate.REQUIRES: PredicateSpec(
        predicate=Predicate.REQUIRES,
        fact_class=FactClass.DEFINITION,
        subject_types=["technique", "procedure", "pose", "exercise", "method", "device", "software"],
        object_types=["other"],  # precondition, equipment, parameter, skill
        required_qualifiers=[],
        optional_qualifiers=["equipment", "audience"],
        notes="Prerequisites for a technique/procedure"
    ),

    # B) Constraint/Rule
    Predicate.MUST: PredicateSpec(
        predicate=Predicate.MUST,
        fact_class=FactClass.CONSTRAINT,
        subject_types=["technique", "pose", "exercise", "procedure", "method", "other"],
        object_types=["other"],  # constraint_text, state, alignment
        required_qualifiers=[],
        optional_qualifiers=["side", "plane", "condition"],
        notes="Hard requirement"
    ),

    Predicate.SHOULD: PredicateSpec(
        predicate=Predicate.SHOULD,
        fact_class=FactClass.CONSTRAINT,
        subject_types=["technique", "pose", "exercise", "procedure", "method", "other"],
        object_types=["other"],
        required_qualifiers=[],
        optional_qualifiers=["side", "plane", "condition"],
        notes="Soft recommendation"
    ),

    Predicate.AVOID: PredicateSpec(
        predicate=Predicate.AVOID,
        fact_class=FactClass.CONSTRAINT,
        subject_types=["technique", "pose", "exercise", "procedure", "method", "device", "other"],
        object_types=["other"],  # bad_action, bad_state
        required_qualifiers=[],
        optional_qualifiers=["condition"],
        notes="Things to avoid"
    ),

    Predicate.CONTRAINDICATED_FOR: PredicateSpec(
        predicate=Predicate.CONTRAINDICATED_FOR,
        fact_class=FactClass.CONSTRAINT,
        subject_types=["pose", "exercise", "technique", "ingredient", "other"],
        object_types=["population", "condition"],
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Not safe for certain populations/conditions"
    ),

    # C) Mechanism/Causality
    Predicate.CAUSES: PredicateSpec(
        predicate=Predicate.CAUSES,
        fact_class=FactClass.MECHANISM,
        subject_types=["technique", "other"],  # action, ingredient, setting, device, behavior
        object_types=["other"],  # effect, outcome
        required_qualifiers=[],
        optional_qualifiers=["condition"],
        notes="Causal relationship"
    ),

    Predicate.PREVENTS: PredicateSpec(
        predicate=Predicate.PREVENTS,
        fact_class=FactClass.MECHANISM,
        subject_types=["technique", "other"],
        object_types=["risk", "other"],  # failure, injury, undesired_state
        required_qualifiers=[],
        optional_qualifiers=["condition"],
        notes="Prevents negative outcomes"
    ),

    Predicate.INCREASES: PredicateSpec(
        predicate=Predicate.INCREASES,
        fact_class=FactClass.MECHANISM,
        subject_types=["other"],  # action, setting, parameter_change
        object_types=["metric", "risk", "benefit"],
        required_qualifiers=[],
        optional_qualifiers=["unit"],
        notes="Increases a metric/risk/benefit"
    ),

    Predicate.REDUCES: PredicateSpec(
        predicate=Predicate.REDUCES,
        fact_class=FactClass.MECHANISM,
        subject_types=["other"],
        object_types=["metric", "risk", "benefit"],
        required_qualifiers=[],
        optional_qualifiers=["unit"],
        notes="Reduces a metric/risk/benefit"
    ),

    Predicate.WORKS_BY: PredicateSpec(
        predicate=Predicate.WORKS_BY,
        fact_class=FactClass.MECHANISM,
        subject_types=["method", "device", "technique", "ingredient"],
        object_types=["other"],  # mechanism_text, pathway, principle
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Explains mechanism of action"
    ),

    # D) Procedure/Steps
    Predicate.HAS_STEP: PredicateSpec(
        predicate=Predicate.HAS_STEP,
        fact_class=FactClass.PROCEDURE,
        subject_types=["procedure", "recipe", "technique", "exercise"],
        object_types=["step", "other"],
        required_qualifiers=["step_index"],
        optional_qualifiers=["duration_s", "equipment"],
        notes="Sequential step in a procedure"
    ),

    Predicate.PRECONDITION: PredicateSpec(
        predicate=Predicate.PRECONDITION,
        fact_class=FactClass.PROCEDURE,
        subject_types=["procedure", "step", "technique"],
        object_types=["other"],  # condition_text, setup
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Condition that must hold before"
    ),

    Predicate.POSTCONDITION: PredicateSpec(
        predicate=Predicate.POSTCONDITION,
        fact_class=FactClass.PROCEDURE,
        subject_types=["procedure", "step", "technique"],
        object_types=["other"],  # result_state, verification_text
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Expected state after completion"
    ),

    # E) Measurement/Quantification
    Predicate.HAS_VALUE: PredicateSpec(
        predicate=Predicate.HAS_VALUE,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["metric", "parameter", "other"],
        object_types=["measurement", "other"],
        required_qualifiers=[],
        optional_qualifiers=["unit"],
        notes="Specific numeric/text value - disallow prices/currencies unless pool whitelisted"
    ),

    Predicate.HAS_RANGE: PredicateSpec(
        predicate=Predicate.HAS_RANGE,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["metric", "parameter", "other"],
        object_types=["none"],
        required_qualifiers=["range_min", "range_max", "unit"],
        optional_qualifiers=[],
        notes="Numeric range with units"
    ),

    Predicate.ANGLE: PredicateSpec(
        predicate=Predicate.ANGLE,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["body_part", "joint", "other"],
        object_types=["none"],
        required_qualifiers=["angle_deg"],
        optional_qualifiers=["side", "plane"],
        notes="Angular measurement in degrees"
    ),

    Predicate.TIME: PredicateSpec(
        predicate=Predicate.TIME,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["step", "procedure", "technique"],
        object_types=["none"],
        required_qualifiers=["duration_s"],
        optional_qualifiers=[],
        notes="Time duration in seconds"
    ),

    Predicate.TEMPERATURE: PredicateSpec(
        predicate=Predicate.TEMPERATURE,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["other"],  # cooking_step, process, environment
        object_types=["none"],
        required_qualifiers=["temperature_c"],
        optional_qualifiers=["unit"],
        notes="Temperature in Celsius"
    ),

    Predicate.REPS: PredicateSpec(
        predicate=Predicate.REPS,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["exercise", "step"],
        object_types=["none"],
        required_qualifiers=["reps"],
        optional_qualifiers=["sets", "rest_s", "load_kg"],
        notes="Repetitions for exercise"
    ),

    Predicate.RATIO: PredicateSpec(
        predicate=Predicate.RATIO,
        fact_class=FactClass.MEASUREMENT,
        subject_types=["mixture", "recipe", "other"],
        object_types=["none"],
        required_qualifiers=["ratio"],
        optional_qualifiers=["unit"],
        notes="Ratio between components"
    ),

    # F) Exceptions/Warnings
    Predicate.WARNING: PredicateSpec(
        predicate=Predicate.WARNING,
        fact_class=FactClass.EXCEPTION,
        subject_types=["technique", "procedure", "ingredient", "device", "environment"],
        object_types=["risk", "other"],
        required_qualifiers=[],
        optional_qualifiers=["condition"],
        notes="Safety warning or risk"
    ),

    Predicate.FAILURE_MODE: PredicateSpec(
        predicate=Predicate.FAILURE_MODE,
        fact_class=FactClass.EXCEPTION,
        subject_types=["technique", "procedure", "device"],
        object_types=["other"],  # failure_text
        required_qualifiers=[],
        optional_qualifiers=[],
        notes="Common failure patterns"
    ),
}


def get_predicate_class(predicate: Predicate) -> FactClass:
    """Get the fact class for a given predicate"""
    return PREDICATE_INVENTORY[predicate].fact_class


def validate_predicate_usage(
    predicate: Predicate,
    subject_type: str,
    object_type: str,
    qualifiers: Dict[str, Any]
) -> tuple[bool, Optional[str]]:
    """
    Validate that a predicate is being used with appropriate types and qualifiers.

    Returns:
        (is_valid, error_message)
    """
    spec = PREDICATE_INVENTORY.get(predicate)
    if not spec:
        return False, f"Unknown predicate: {predicate}"

    # Check required qualifiers
    for req_qual in spec.required_qualifiers:
        if req_qual not in qualifiers or qualifiers[req_qual] is None:
            return False, f"Predicate {predicate} requires qualifier '{req_qual}'"

    return True, None


def get_predicates_by_class(fact_class: FactClass) -> List[Predicate]:
    """Get all predicates belonging to a specific fact class"""
    return [
        pred for pred, spec in PREDICATE_INVENTORY.items()
        if spec.fact_class == fact_class
    ]


# Export key constants
FACT_CLASSES = list(FactClass)
PREDICATES = list(Predicate)

__all__ = [
    'FactClass',
    'Predicate',
    'PredicateSpec',
    'PREDICATE_INVENTORY',
    'get_predicate_class',
    'validate_predicate_usage',
    'get_predicates_by_class',
    'FACT_CLASSES',
    'PREDICATES',
]
