"""
Tests for schema validation module.
"""

import pytest
from schema.validation import validate_factset, validate_json_string, ValidationResult


class TestSchemaValidation:
    """Test JSON Schema validation"""

    def test_valid_factset_minimal(self):
        """Test validation of minimal valid factset"""
        factset = {
            "facts": [],
            "dropped_spans": []
        }

        result = validate_factset(factset)

        assert result.is_valid
        assert len(result.errors) == 0
        assert result.fact_count == 0

    def test_valid_factset_with_facts(self):
        """Test validation of factset with facts"""
        factset = {
            "source": {
                "source_id": "video_123",
                "creator_id": "creator_456",
                "pool_id": 1,
                "lang": "en"
            },
            "facts": [
                {
                    "class": "constraint",
                    "predicate": "must",
                    "subject_text": "squat form",
                    "subject_type": "technique",
                    "object_text": "keep knees aligned",
                    "object_type": "other",
                    "qualifiers": {"angle_deg": 90},
                    "evidence": {"span": "Keep your knees aligned at 90 degrees."},
                    "confidence": 0.95
                }
            ],
            "dropped_spans": []
        }

        result = validate_factset(factset)

        assert result.is_valid
        assert result.fact_count == 1
        assert len(result.errors) == 0

    def test_invalid_predicate(self):
        """Test that invalid predicate is rejected"""
        factset = {
            "facts": [
                {
                    "class": "constraint",
                    "predicate": "invalid_predicate",  # Not in enum
                    "subject_text": "test",
                    "subject_type": "technique",
                    "evidence": {"span": "test span"}
                }
            ]
        }

        result = validate_factset(factset)

        assert not result.is_valid
        assert len(result.errors) > 0

    def test_invalid_class(self):
        """Test that invalid class is rejected"""
        factset = {
            "facts": [
                {
                    "class": "invalid_class",  # Not in enum
                    "predicate": "must",
                    "subject_text": "test",
                    "subject_type": "technique",
                    "evidence": {"span": "test span"}
                }
            ]
        }

        result = validate_factset(factset)

        assert not result.is_valid
        assert len(result.errors) > 0

    def test_missing_required_field(self):
        """Test that missing required fields are detected"""
        factset = {
            "facts": [
                {
                    "class": "constraint",
                    "predicate": "must",
                    # Missing subject_text (required)
                    "subject_type": "technique",
                    "evidence": {"span": "test span"}
                }
            ]
        }

        result = validate_factset(factset)

        assert not result.is_valid
        assert len(result.errors) > 0

    def test_has_step_requires_step_index(self):
        """Test that has_step predicate requires step_index qualifier"""
        factset = {
            "facts": [
                {
                    "class": "procedure",
                    "predicate": "has_step",
                    "subject_text": "recipe",
                    "subject_type": "procedure",
                    "object_text": "mix ingredients",
                    "object_type": "step",
                    "qualifiers": {},  # Missing step_index
                    "evidence": {"span": "First, mix the ingredients."}
                }
            ]
        }

        result = validate_factset(factset)

        assert not result.is_valid
        assert any("step_index" in error for error in result.errors)

    def test_has_range_requires_qualifiers(self):
        """Test that has_range requires range_min, range_max, unit"""
        factset = {
            "facts": [
                {
                    "class": "measurement",
                    "predicate": "has_range",
                    "subject_text": "temperature",
                    "subject_type": "parameter",
                    "qualifiers": {"range_min": 50},  # Missing range_max and unit
                    "evidence": {"span": "Temperature should be 50-100°C."}
                }
            ]
        }

        result = validate_factset(factset)

        assert not result.is_valid
        assert any("has_range" in error for error in result.errors)

    def test_warning_for_pricing_in_has_value(self):
        """Test that pricing in has_value generates warning"""
        factset = {
            "facts": [
                {
                    "class": "measurement",
                    "predicate": "has_value",
                    "subject_text": "product price",
                    "subject_type": "parameter",
                    "object_text": "$29.99",  # Contains currency
                    "object_type": "other",
                    "evidence": {"span": "The price is $29.99."}
                }
            ]
        }

        result = validate_factset(factset)

        # Should be valid but with warning
        assert result.is_valid
        assert len(result.warnings) > 0
        assert any("currency" in warning.lower() for warning in result.warnings)

    def test_validate_json_string(self):
        """Test validation from JSON string"""
        json_str = '{"facts": [], "dropped_spans": []}'

        result = validate_json_string(json_str)

        assert result.is_valid
        assert result.fact_count == 0

    def test_validate_invalid_json_string(self):
        """Test validation of invalid JSON string"""
        json_str = '{invalid json}'

        result = validate_json_string(json_str)

        assert not result.is_valid
        assert len(result.errors) > 0
        assert any("JSON" in error for error in result.errors)

    def test_dropped_spans_validation(self):
        """Test that dropped spans are validated"""
        factset = {
            "facts": [],
            "dropped_spans": [
                {
                    "reason": "pricing",
                    "span": "Get 50% off today!"
                },
                {
                    "reason": "cta_promo",
                    "span": "Subscribe and hit the bell!"
                }
            ]
        }

        result = validate_factset(factset)

        assert result.is_valid
        assert result.dropped_span_count == 2

    def test_invalid_dropped_span_reason(self):
        """Test that invalid dropped span reason is rejected"""
        factset = {
            "facts": [],
            "dropped_spans": [
                {
                    "reason": "invalid_reason",  # Not in enum
                    "span": "Some text"
                }
            ]
        }

        result = validate_factset(factset)

        assert not result.is_valid
        assert len(result.errors) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
