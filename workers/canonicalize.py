"""
Canonicalization - Normalize units, quantize values, and create canonical strings.

Based on spec section 7: Canonicalization & quantization (post-LLM)
"""

import json
import re
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class CanonicalizedFact:
    """A fact with canonicalized qualifiers and canonical string"""
    fact: Dict[str, Any]
    canonical_str: str
    entity_links: Dict[str, Optional[int]]  # {subject_entity_id, object_entity_id}


class Canonicalizer:
    """
    Canonicalizes facts by:
    - Normalizing units to canonical values
    - Quantizing numeric values
    - Creating stable canonical strings for deduplication
    """

    # Unit conversions to canonical units
    TEMPERATURE_CONVERSIONS = {
        'fahrenheit': lambda f: (f - 32) * 5/9,
        'f': lambda f: (f - 32) * 5/9,
        '°f': lambda f: (f - 32) * 5/9,
        'celsius': lambda c: c,
        'c': lambda c: c,
        '°c': lambda c: c,
    }

    TIME_CONVERSIONS = {
        'minutes': lambda m: m * 60,
        'min': lambda m: m * 60,
        'hours': lambda h: h * 3600,
        'h': lambda h: h * 3600,
        'seconds': lambda s: s,
        's': lambda s: s,
    }

    WEIGHT_CONVERSIONS = {
        'lbs': lambda lb: lb * 0.453592,
        'lb': lambda lb: lb * 0.453592,
        'pounds': lambda lb: lb * 0.453592,
        'kg': lambda kg: kg,
        'kilograms': lambda kg: kg,
        'g': lambda g: g / 1000,
        'grams': lambda g: g / 1000,
    }

    DISTANCE_CONVERSIONS = {
        'inches': lambda inch: inch * 0.0254,
        'in': lambda inch: inch * 0.0254,
        'feet': lambda ft: ft * 0.3048,
        'ft': lambda ft: ft * 0.3048,
        'meters': lambda m: m,
        'm': lambda m: m,
        'cm': lambda cm: cm / 100,
        'mm': lambda mm: mm / 1000,
    }

    def __init__(self):
        pass

    def canonicalize_fact(
        self,
        fact: Dict[str, Any],
        entity_linker: Optional[Any] = None
    ) -> CanonicalizedFact:
        """
        Canonicalize a fact.

        Args:
            fact: Raw fact dict from LLM extraction
            entity_linker: Optional entity linking service

        Returns:
            CanonicalizedFact with normalized values and canonical string
        """
        # Deep copy to avoid mutating input
        fact_copy = json.loads(json.dumps(fact))

        # Normalize qualifiers
        if 'qualifiers' in fact_copy and fact_copy['qualifiers']:
            fact_copy['qualifiers'] = self._canonicalize_qualifiers(
                fact_copy['qualifiers'],
                fact_copy.get('predicate')
            )

        # Entity linking (placeholder - would call actual entity linker)
        entity_links = {}
        if entity_linker:
            # subject_entity_id = entity_linker.link(fact_copy['subject_text'], fact_copy['subject_type'])
            # object_entity_id = entity_linker.link(fact_copy.get('object_text'), fact_copy.get('object_type'))
            pass
        else:
            entity_links = {'subject_entity_id': None, 'object_entity_id': None}

        # Create canonical string
        canonical_str = self._create_canonical_string(fact_copy)

        return CanonicalizedFact(
            fact=fact_copy,
            canonical_str=canonical_str,
            entity_links=entity_links
        )

    def _canonicalize_qualifiers(
        self,
        qualifiers: Dict[str, Any],
        predicate: Optional[str]
    ) -> Dict[str, Any]:
        """
        Canonicalize qualifiers: normalize units, quantize values.

        Quantization rules:
        - Angles → nearest 5°
        - Times: <120s → nearest 5s; ≥120s → nearest 15s
        - Ratios → 2 sig figs
        - Ranges → normalize (min, max); merge if overlap ≥ 80%
        """
        canonical = qualifiers.copy()

        # Temperature: always store in Celsius
        if 'temperature_c' in canonical:
            temp = canonical['temperature_c']
            # Round to 1 decimal place
            canonical['temperature_c'] = round(temp, 1)

        # If temperature given in qualifiers as a dict with unit
        if 'temperature' in canonical and isinstance(canonical['temperature'], dict):
            temp_dict = canonical['temperature']
            value = temp_dict.get('value')
            unit = temp_dict.get('unit', 'c').lower()

            if value and unit in self.TEMPERATURE_CONVERSIONS:
                temp_c = self.TEMPERATURE_CONVERSIONS[unit](value)
                canonical['temperature_c'] = round(temp_c, 1)
                canonical.pop('temperature', None)

        # Time: always store in seconds
        if 'duration_s' in canonical:
            duration = canonical['duration_s']
            canonical['duration_s'] = self._quantize_time(duration)

        if 'time_s' in canonical:
            time = canonical['time_s']
            canonical['time_s'] = self._quantize_time(time)

        if 'rest_s' in canonical:
            rest = canonical['rest_s']
            canonical['rest_s'] = self._quantize_time(rest)

        # Angles: round to nearest 5 degrees
        if 'angle_deg' in canonical:
            angle = canonical['angle_deg']
            canonical['angle_deg'] = self._quantize_angle(angle)

        # Weight: always store in kg
        if 'load_kg' in canonical:
            weight = canonical['load_kg']
            canonical['load_kg'] = round(weight, 2)

        if 'weight_kg' in canonical:
            weight = canonical['weight_kg']
            canonical['weight_kg'] = round(weight, 2)

        # Distance: always store in meters
        if 'distance_m' in canonical:
            distance = canonical['distance_m']
            canonical['distance_m'] = round(distance, 3)

        # Ratios: 2 significant figures
        if 'ratio' in canonical:
            ratio = canonical['ratio']
            canonical['ratio'] = self._quantize_ratio(ratio)

        # Ranges: normalize
        if 'range_min' in canonical and 'range_max' in canonical:
            range_min = canonical['range_min']
            range_max = canonical['range_max']
            # Ensure min <= max
            if range_min > range_max:
                canonical['range_min'], canonical['range_max'] = range_max, range_min
            # Round to 2 decimal places
            canonical['range_min'] = round(canonical['range_min'], 2)
            canonical['range_max'] = round(canonical['range_max'], 2)

        # Clean up empty or None values
        canonical = {k: v for k, v in canonical.items() if v is not None}

        return canonical

    def _quantize_angle(self, angle: float) -> int:
        """Round angle to nearest 5 degrees"""
        return int(round(angle / 5.0) * 5)

    def _quantize_time(self, time_s: float) -> float:
        """
        Quantize time:
        - < 120s → nearest 5s
        - ≥ 120s → nearest 15s
        """
        if time_s < 120:
            return round(time_s / 5.0) * 5
        else:
            return round(time_s / 15.0) * 15

    def _quantize_ratio(self, ratio: float) -> float:
        """Round ratio to 2 significant figures"""
        if ratio == 0:
            return 0.0

        # Calculate order of magnitude
        import math
        order = math.floor(math.log10(abs(ratio)))
        scale = 10 ** (order - 1)  # 2 sig figs

        return round(ratio / scale) * scale

    def _create_canonical_string(self, fact: Dict[str, Any]) -> str:
        """
        Create a stable canonical JSON string for deduplication.

        Rules:
        - Sort all keys alphabetically
        - Normalize whitespace in text fields
        - Exclude non-semantic fields (confidence, evidence.start_s, etc.)
        - Lowercase text for case-insensitive matching
        """
        # Build canonical representation
        canonical_dict = {
            'class': fact.get('class'),
            'predicate': fact.get('predicate'),
            'subject_text': self._normalize_text(fact.get('subject_text', '')),
            'subject_type': fact.get('subject_type'),
            'object_text': self._normalize_text(fact.get('object_text', '')),
            'object_type': fact.get('object_type'),
            'qualifiers': self._sort_dict(fact.get('qualifiers', {})),
        }

        # Remove None/empty values
        canonical_dict = {k: v for k, v in canonical_dict.items() if v}

        # Serialize with sorted keys
        return json.dumps(canonical_dict, sort_keys=True, separators=(',', ':'))

    def _normalize_text(self, text: str) -> str:
        """Normalize text for canonical representation"""
        if not text:
            return ''

        # Lowercase
        text = text.lower()

        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text)

        # Strip leading/trailing whitespace
        text = text.strip()

        return text

    def _sort_dict(self, d: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively sort dict keys"""
        if not isinstance(d, dict):
            return d

        return {k: self._sort_dict(v) if isinstance(v, dict) else v
                for k, v in sorted(d.items())}


def canonicalize_fact(fact: Dict[str, Any]) -> CanonicalizedFact:
    """
    Convenience function to canonicalize a fact.

    Args:
        fact: Raw fact dict from LLM extraction

    Returns:
        CanonicalizedFact
    """
    canonicalizer = Canonicalizer()
    return canonicalizer.canonicalize_fact(fact)


def canonicalize_factset(factset: Dict[str, Any]) -> Dict[str, Any]:
    """
    Canonicalize all facts in a FactSet.

    Args:
        factset: FactSet dict with 'facts' array

    Returns:
        FactSet with canonicalized facts and canonical_str added to each fact
    """
    canonicalizer = Canonicalizer()

    canonicalized_facts = []
    for fact in factset.get('facts', []):
        canonical = canonicalizer.canonicalize_fact(fact)
        # Add canonical_str to the fact
        fact_with_canonical = canonical.fact.copy()
        fact_with_canonical['_canonical_str'] = canonical.canonical_str
        canonicalized_facts.append(fact_with_canonical)

    result = factset.copy()
    result['facts'] = canonicalized_facts

    return result


__all__ = [
    'Canonicalizer',
    'CanonicalizedFact',
    'canonicalize_fact',
    'canonicalize_factset',
]
