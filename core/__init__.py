"""
Core data structures and utilities for FactBuilder.
"""

from .predicates import (
    FactClass,
    Predicate,
    PredicateSpec,
    PREDICATE_INVENTORY,
    get_predicate_class,
    validate_predicate_usage,
    get_predicates_by_class,
)

from .entity_types import (
    EntityType,
    Side,
    Plane,
    Audience,
    is_valid_entity_type,
    suggest_entity_type,
)

from .fingerprints import (
    SimHash,
    MinHash,
    DuplicateDetector,
    compute_simhash,
    compute_minhash,
)

__all__ = [
    # Predicates
    'FactClass',
    'Predicate',
    'PredicateSpec',
    'PREDICATE_INVENTORY',
    'get_predicate_class',
    'validate_predicate_usage',
    'get_predicates_by_class',
    # Entity types
    'EntityType',
    'Side',
    'Plane',
    'Audience',
    'is_valid_entity_type',
    'suggest_entity_type',
    # Fingerprints
    'SimHash',
    'MinHash',
    'DuplicateDetector',
    'compute_simhash',
    'compute_minhash',
]
