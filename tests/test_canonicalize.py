"""
Tests for canonicalization module.
"""

import pytest
from workers.canonicalize import Canonicalizer, canonicalize_fact


class TestCanonicalizer:
    """Test canonicalization functionality"""

    def setup_method(self):
        """Set up test fixtures"""
        self.canonicalizer = Canonicalizer()

    def test_quantize_angle(self):
        """Test angle quantization to nearest 5 degrees"""
        assert self.canonicalizer._quantize_angle(43) == 45
        assert self.canonicalizer._quantize_angle(47) == 45
        assert self.canonicalizer._quantize_angle(48) == 50
        assert self.canonicalizer._quantize_angle(92) == 90

    def test_quantize_time_short(self):
        """Test time quantization for times < 120s"""
        assert self.canonicalizer._quantize_time(12) == 10
        assert self.canonicalizer._quantize_time(13) == 15
        assert self.canonicalizer._quantize_time(47) == 45
        assert self.canonicalizer._quantize_time(119) == 120

    def test_quantize_time_long(self):
        """Test time quantization for times >= 120s"""
        assert self.canonicalizer._quantize_time(120) == 120
        assert self.canonicalizer._quantize_time(127) == 120
        assert self.canonicalizer._quantize_time(135) == 135
        assert self.canonicalizer._quantize_time(180) == 180

    def test_quantize_ratio(self):
        """Test ratio quantization to 2 sig figs"""
        assert self.canonicalizer._quantize_ratio(1.234) == 1.2
        assert self.canonicalizer._quantize_ratio(12.34) == 12.0
        assert self.canonicalizer._quantize_ratio(0.456) == 0.46

    def test_canonicalize_qualifiers_angle(self):
        """Test angle qualifier canonicalization"""
        qualifiers = {"angle_deg": 47.3, "side": "left"}

        canonical = self.canonicalizer._canonicalize_qualifiers(qualifiers, "angle")

        assert canonical["angle_deg"] == 45, "Should round to nearest 5 degrees"
        assert canonical["side"] == "left"

    def test_canonicalize_qualifiers_temperature(self):
        """Test temperature canonicalization"""
        qualifiers = {"temperature_c": 180.7}

        canonical = self.canonicalizer._canonicalize_qualifiers(qualifiers, "temperature")

        assert canonical["temperature_c"] == 180.7, "Should round to 1 decimal"

    def test_canonicalize_qualifiers_duration(self):
        """Test duration canonicalization"""
        qualifiers = {"duration_s": 47}

        canonical = self.canonicalizer._canonicalize_qualifiers(qualifiers, "time")

        assert canonical["duration_s"] == 45, "Should quantize to nearest 5s"

    def test_canonicalize_qualifiers_range(self):
        """Test range normalization"""
        qualifiers = {"range_min": 45.678, "range_max": 90.123, "unit": "degrees"}

        canonical = self.canonicalizer._canonicalize_qualifiers(qualifiers, "has_range")

        assert canonical["range_min"] == 45.68
        assert canonical["range_max"] == 90.12
        assert canonical["unit"] == "degrees"

    def test_canonicalize_qualifiers_range_swap(self):
        """Test that min/max are swapped if inverted"""
        qualifiers = {"range_min": 90, "range_max": 45, "unit": "degrees"}

        canonical = self.canonicalizer._canonicalize_qualifiers(qualifiers, "has_range")

        assert canonical["range_min"] == 45, "Should swap to ensure min <= max"
        assert canonical["range_max"] == 90

    def test_canonical_string_generation(self):
        """Test canonical string creation"""
        fact = {
            "class": "constraint",
            "predicate": "must",
            "subject_text": "Squat Form",
            "subject_type": "technique",
            "object_text": "keep knees aligned",
            "object_type": "other",
            "qualifiers": {"angle_deg": 90, "side": "both"}
        }

        canonical_str = self.canonicalizer._create_canonical_string(fact)

        # Should be valid JSON
        import json
        parsed = json.loads(canonical_str)

        assert parsed["class"] == "constraint"
        assert parsed["predicate"] == "must"
        # Text should be normalized (lowercase)
        assert "squat form" in parsed["subject_text"].lower()

    def test_canonical_string_stable(self):
        """Test that canonical string is stable across runs"""
        fact = {
            "class": "measurement",
            "predicate": "angle",
            "subject_text": "Knee Angle",
            "subject_type": "joint",
            "qualifiers": {"angle_deg": 90, "side": "left"}
        }

        str1 = self.canonicalizer._create_canonical_string(fact)
        str2 = self.canonicalizer._create_canonical_string(fact)

        assert str1 == str2, "Canonical string should be deterministic"

    def test_normalize_text(self):
        """Test text normalization"""
        text = "  Proper  SQUAT   Form  "
        normalized = self.canonicalizer._normalize_text(text)

        assert normalized == "proper squat form"
        assert normalized.islower()
        assert "  " not in normalized

    def test_canonicalize_fact_full(self):
        """Test full fact canonicalization"""
        fact = {
            "class": "measurement",
            "predicate": "angle",
            "subject_text": "Hip Joint",
            "subject_type": "joint",
            "object_text": "",
            "object_type": "none",
            "qualifiers": {
                "angle_deg": 92.7,
                "side": "left",
                "plane": "sagittal"
            },
            "evidence": {
                "span": "The hip joint should be at 92 degrees.",
                "start_s": 10.5,
                "end_s": 13.2
            }
        }

        result = canonicalize_fact(fact)

        assert result.canonical_str is not None
        assert result.fact["qualifiers"]["angle_deg"] == 90  # Quantized
        assert "hip joint" in result.canonical_str.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
