"""
Entity Type System - Global type enum with per-pool plugin support.
"""

from enum import Enum
from typing import Dict, List, Optional, Any


class EntityType(str, Enum):
    """Global entity type enum for subject_type and object_type"""
    CONCEPT = "concept"
    CATEGORY = "category"
    POSE = "pose"
    EXERCISE = "exercise"
    TECHNIQUE = "technique"
    PROCEDURE = "procedure"
    STEP = "step"
    MOVEMENT = "movement"
    BODY_PART = "body_part"
    JOINT = "joint"
    MUSCLE = "muscle"
    INGREDIENT = "ingredient"
    FOOD = "food"
    MIXTURE = "mixture"
    TOOL = "tool"
    EQUIPMENT = "equipment"
    DEVICE = "device"
    SOFTWARE = "software"
    DATASET = "dataset"
    MODEL = "model"
    METHOD = "method"
    METRIC = "metric"
    PARAMETER = "parameter"
    MEASUREMENT = "measurement"
    CONDITION = "condition"
    SYMPTOM = "symptom"
    RISK = "risk"
    BENEFIT = "benefit"
    POPULATION = "population"
    PRODUCT = "product"
    BRAND = "brand"
    ORGANIZATION = "organization"
    PERSON = "person"
    LOCATION = "location"
    ENVIRONMENT = "environment"
    MATERIAL = "material"
    CHEMICAL = "chemical"
    RECIPE = "recipe"
    EVENT = "event"
    OTHER = "other"
    NONE = "none"


# Type groups for validation and suggestions
TYPE_GROUPS: Dict[str, List[EntityType]] = {
    "physical": [
        EntityType.BODY_PART, EntityType.JOINT, EntityType.MUSCLE,
        EntityType.EQUIPMENT, EntityType.DEVICE, EntityType.TOOL,
        EntityType.INGREDIENT, EntityType.FOOD, EntityType.MATERIAL
    ],
    "abstract": [
        EntityType.CONCEPT, EntityType.CATEGORY, EntityType.METHOD,
        EntityType.TECHNIQUE, EntityType.METRIC, EntityType.PARAMETER
    ],
    "procedural": [
        EntityType.PROCEDURE, EntityType.STEP, EntityType.RECIPE,
        EntityType.TECHNIQUE, EntityType.EXERCISE, EntityType.MOVEMENT
    ],
    "human": [
        EntityType.PERSON, EntityType.POPULATION, EntityType.ORGANIZATION
    ],
    "medical": [
        EntityType.CONDITION, EntityType.SYMPTOM, EntityType.RISK,
        EntityType.BENEFIT, EntityType.POPULATION
    ],
    "computational": [
        EntityType.SOFTWARE, EntityType.DATASET, EntityType.MODEL,
        EntityType.DEVICE, EntityType.METHOD
    ]
}


class Side(str, Enum):
    """Anatomical side qualifier"""
    LEFT = "left"
    RIGHT = "right"
    BOTH = "both"
    NA = "n/a"


class Plane(str, Enum):
    """Anatomical plane qualifier"""
    SAGITTAL = "sagittal"
    CORONAL = "coronal"
    TRANSVERSE = "transverse"
    NA = "n/a"


class Audience(str, Enum):
    """Skill level/audience qualifier"""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    GENERAL = "general"


def is_valid_entity_type(entity_type: str) -> bool:
    """Check if an entity type is valid"""
    try:
        EntityType(entity_type)
        return True
    except ValueError:
        return False


def suggest_entity_type(text: str) -> EntityType:
    """
    Suggest an entity type based on text content.
    This is a simple heuristic-based suggester.
    """
    text_lower = text.lower()

    # Physical body parts
    if any(word in text_lower for word in ["hip", "knee", "elbow", "shoulder", "ankle", "wrist"]):
        return EntityType.JOINT
    if any(word in text_lower for word in ["quadricep", "hamstring", "bicep", "tricep", "deltoid", "glute"]):
        return EntityType.MUSCLE
    if any(word in text_lower for word in ["spine", "chest", "back", "core", "leg", "arm"]):
        return EntityType.BODY_PART

    # Exercises and movements
    if any(word in text_lower for word in ["squat", "press", "curl", "row", "lunge", "deadlift"]):
        return EntityType.EXERCISE
    if any(word in text_lower for word in ["pose", "asana", "position", "stance"]):
        return EntityType.POSE

    # Cooking/food
    if any(word in text_lower for word in ["cook", "bake", "fry", "boil", "steam", "grill"]):
        return EntityType.TECHNIQUE
    if any(word in text_lower for word in ["flour", "sugar", "salt", "pepper", "oil", "butter"]):
        return EntityType.INGREDIENT
    if any(word in text_lower for word in ["sauce", "soup", "stew", "dough", "batter"]):
        return EntityType.MIXTURE

    # Equipment
    if any(word in text_lower for word in ["barbell", "dumbbell", "kettlebell", "band", "mat"]):
        return EntityType.EQUIPMENT
    if any(word in text_lower for word in ["blender", "mixer", "oven", "stove", "pan", "pot"]):
        return EntityType.TOOL

    # Default
    return EntityType.OTHER


def get_type_group(entity_type: EntityType) -> Optional[str]:
    """Get the group(s) an entity type belongs to"""
    groups = []
    for group_name, types in TYPE_GROUPS.items():
        if entity_type in types:
            groups.append(group_name)
    return groups[0] if groups else None


# Export all
ENTITY_TYPES = list(EntityType)

__all__ = [
    'EntityType',
    'Side',
    'Plane',
    'Audience',
    'TYPE_GROUPS',
    'is_valid_entity_type',
    'suggest_entity_type',
    'get_type_group',
    'ENTITY_TYPES',
]
