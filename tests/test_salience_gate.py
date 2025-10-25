"""
Tests for salience gate module.
"""

import pytest
from workers.salience_gate import SalienceGate, DropReason, TextSpan


class TestSalienceGate:
    """Test salience gate filtering"""

    def setup_method(self):
        """Set up test fixtures"""
        self.gate = SalienceGate()

    def test_positive_cues_causal(self):
        """Test that causal markers increase salience"""
        span = TextSpan(
            text="This exercise causes muscle activation because of proper form.",
            start_char=0,
            end_char=70
        )
        pos_score, neg_score, drop_reason = self.gate.score_span(span)

        assert pos_score > 0, "Should detect causal marker"
        assert drop_reason is None, "Should not drop causal content"

    def test_positive_cues_constraint(self):
        """Test that constraint markers increase salience"""
        span = TextSpan(
            text="You must keep your back straight and avoid rounding your spine.",
            start_char=0,
            end_char=64
        )
        pos_score, neg_score, drop_reason = self.gate.score_span(span)

        assert pos_score > 0, "Should detect constraint markers"
        assert drop_reason is None, "Should not drop constraint content"

    def test_negative_cues_pricing(self):
        """Test that pricing content is dropped"""
        span = TextSpan(
            text="Get this supplement for only $29.99 with 50% off today!",
            start_char=0,
            end_char=56
        )
        pos_score, neg_score, drop_reason = self.gate.score_span(span)

        assert neg_score > 0, "Should detect pricing pattern"
        assert drop_reason == DropReason.PRICING, "Should drop for pricing"

    def test_negative_cues_cta(self):
        """Test that CTA content is dropped"""
        span = TextSpan(
            text="Don't forget to subscribe and hit the bell icon! Link in bio.",
            start_char=0,
            end_char=62
        )
        pos_score, neg_score, drop_reason = self.gate.score_span(span)

        assert neg_score > 0, "Should detect CTA pattern"
        assert drop_reason == DropReason.CTA_PROMO, "Should drop for CTA"

    def test_mixed_cues_positive_wins(self):
        """Test that strong positive cues override weak negative"""
        span = TextSpan(
            text="Subscribe for more! Now, you must keep 90 degrees at the knee because this prevents injury.",
            start_char=0,
            end_char=92
        )
        pos_score, neg_score, drop_reason = self.gate.score_span(span)

        # Should keep because of strong causal/constraint content
        assert drop_reason is None, "Strong positive should override weak negative"

    def test_filter_text_sentence_split(self):
        """Test filtering with sentence splitting"""
        text = """
        First, position your feet shoulder-width apart. This causes better stability.
        Don't forget to like and subscribe! Visit my website for more.
        Next, bend your knees to 90 degrees because this activates the quads.
        """

        result = self.gate.filter_text(text, sentence_split=True)

        assert len(result.kept_spans) > 0, "Should keep some spans"
        assert len(result.dropped_spans) > 0, "Should drop some spans"

        # Check that useful content was kept
        kept_text = ' '.join(s.text for s in result.kept_spans)
        assert "position your feet" in kept_text or "bend your knees" in kept_text

        # Check that CTA was dropped
        dropped_reasons = [reason for _, reason in result.dropped_spans]
        assert DropReason.CTA_PROMO in dropped_reasons

    def test_filter_combined(self):
        """Test filtering both narrative and transcript"""
        narrative = "The instructor demonstrates proper squat form with 90-degree knee bend."
        transcript = "Hey everyone! Like and subscribe! Now, squat down until your knees reach 90 degrees."

        filtered_narrative, filtered_transcript, dropped_spans = self.gate.filter_combined(
            narrative, transcript
        )

        assert len(filtered_narrative) > 0, "Should keep narrative content"
        assert len(dropped_spans) > 0, "Should drop some spans"

        # Check dropped reasons
        reasons = [s['reason'] for s in dropped_spans]
        assert 'cta_promo' in reasons or 'greeting_smalltalk' in reasons

    def test_quantity_markers_boost_salience(self):
        """Test that quantity markers increase salience"""
        span = TextSpan(
            text="Hold the plank for 60 seconds at 45 degrees angle.",
            start_char=0,
            end_char=51
        )
        pos_score, neg_score, drop_reason = self.gate.score_span(span)

        assert pos_score > 0, "Should detect quantity markers"
        assert drop_reason is None, "Should keep quantity-rich content"

    def test_min_length_filter(self):
        """Test that very short spans are dropped"""
        short_span = TextSpan(text="Hi!", start_char=0, end_char=3)
        pos_score, neg_score, drop_reason = self.gate.score_span(short_span)

        assert drop_reason is not None, "Should drop very short span"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
