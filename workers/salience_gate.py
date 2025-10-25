"""
Salience Gate - Filters non-useful content before extraction.
Implements rule-based pattern matching with hooks for ML classifier.

Based on spec section 6: Salience gate (what to keep vs. drop)
"""

import re
from typing import List, Tuple, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class DropReason(str, Enum):
    """Reasons for dropping a text span"""
    PRICING = "pricing"
    CTA_PROMO = "cta_promo"
    PLATFORM_META = "platform_meta"
    SCHEDULE_LOGISTICS = "schedule_logistics"
    GREETING_SMALLTALK = "greeting_smalltalk"
    OFF_TOPIC = "off_topic"
    HEDGED_UNCERTAIN = "hedged_uncertain"


@dataclass
class TextSpan:
    """A span of text with position information"""
    text: str
    start_char: int
    end_char: int
    start_s: Optional[float] = None
    end_s: Optional[float] = None


@dataclass
class SalienceResult:
    """Result of salience filtering"""
    kept_spans: List[TextSpan]
    dropped_spans: List[Tuple[TextSpan, DropReason]]
    positive_score: float  # Aggregate score of positive cues
    negative_score: float  # Aggregate score of negative cues


class SalienceGate:
    """
    Filters text spans to keep only useful knowledge.

    Positive cues (boost):
        - Causal markers: because, therefore, so that, leads to
        - Constraints: must, should, avoid, never
        - Procedure/ordering: first, next, then, step
        - Quantities: measurements with domain units

    Negative cues (drop):
        - Prices and currencies
        - Promo/CTA: subscribe, link in bio, sale, shipping
        - Platform meta: algorithm, shorts, comments
        - Event logistics: launch Friday, pre-order
        - Pure chit-chat/greetings
    """

    # Positive patterns (increase salience)
    CAUSAL_MARKERS = [
        r'\b(because|therefore|so that|leads to|results in|causes?|due to)\b',
        r'\b(if .+ then|when .+ will|prevents?|reduces?|increases?)\b',
    ]

    CONSTRAINT_MARKERS = [
        r'\b(must|should|need to|have to|require[sd]?|essential)\b',
        r'\b(avoid|never|don\'t|do not|shouldn\'t|cannot)\b',
        r'\b(always|make sure|ensure|important to)\b',
    ]

    PROCEDURE_MARKERS = [
        r'\b(first|second|third|next|then|after|before|finally|step \d+)\b',
        r'\b(start by|begin with|follow(ed)? by|once .+ then)\b',
    ]

    QUANTITY_MARKERS = [
        r'\b\d+\s*(degrees?|°|deg)\b',  # angles
        r'\b\d+\s*(seconds?|minutes?|hours?|s|min|h)\b',  # time
        r'\b\d+\s*(celsius|fahrenheit|°C|°F|C|F)\b',  # temperature
        r'\b\d+\s*(reps?|sets?|repetitions?)\b',  # exercise
        r'\b\d+\s*(kg|lbs?|pounds?|grams?|g)\b',  # weight
        r'\b\d+\s*:\s*\d+\b',  # ratios (e.g., 2:1)
        r'\b\d+\s*(cm|mm|meters?|m|inches?|in)\b',  # distance
    ]

    # Negative patterns (decrease salience / drop)
    PRICING_PATTERNS = [
        r'[\$£€¥]\s*\d+',
        r'\b\d+\s*(USD|EUR|GBP|dollars?|euros?|pounds?)\b',
        r'\b\d+%\s*off\b',
        r'\b(price|pricing|cost|costs?|sale|discount)\b',
    ]

    CTA_PROMO_PATTERNS = [
        r'\b(subscribe|like|comment|share|follow)\b',
        r'\b(link in (bio|description)|check out my|visit my)\b',
        r'\b(promo code|coupon|discount code|use code)\b',
        r'\b(limited time|act now|don\'t miss|hurry)\b',
        r'\b(buy now|shop now|order now|get yours)\b',
        r'\b(free shipping|shipping|delivery)\b',
    ]

    PLATFORM_META_PATTERNS = [
        r'\b(algorithm|youtube|tiktok|instagram|facebook)\b',
        r'\b(views?|likes?|comments?|subscribers?|followers?)\b',
        r'\b(shorts?|reels?|stories|posts?|videos?)\b(?! (show|demonstrate|explain))',  # "video" in "video shows" is OK
        r'\b(upload|uploading|posted|posting)\b',
    ]

    SCHEDULE_LOGISTICS_PATTERNS = [
        r'\b(launches?|launching|drops?|dropping|releases?|releasing)\b',
        r'\b(pre-?order|coming soon|available (on|in)|ships? in)\b',
        r'\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
        r'\b(next (week|month)|this (week|month))\b',
    ]

    GREETING_SMALLTALK_PATTERNS = [
        r'^\s*(hi|hello|hey|what\'?s up|good morning|good afternoon|good evening)',
        r'\b(hope you\'?re (doing )?well|hope you (like|enjoy))\b',
        r'\b(thank you for watching|thanks for (watching|tuning in))\b',
        r'\b(see you (next time|later)|catch you|until next time)\b',
    ]

    HEDGED_UNCERTAIN_PATTERNS = [
        r'\b(I think|I guess|maybe|perhaps|possibly|probably|might be)\b',
        r'\b(not sure|unclear|uncertain|don\'t know|no idea)\b',
        r'\b(seems? like|appears? to|looks? like|sounds? like)\b',
    ]

    def __init__(
        self,
        pool_config: Optional[Dict[str, Any]] = None,
        min_span_length: int = 10
    ):
        """
        Initialize salience gate.

        Args:
            pool_config: Per-pool configuration with custom patterns
            min_span_length: Minimum character length for a span to be considered
        """
        self.pool_config = pool_config or {}
        self.min_span_length = min_span_length

        # Compile patterns
        self._compile_patterns()

    def _compile_patterns(self):
        """Compile all regex patterns for efficiency"""
        self.positive_patterns = [
            re.compile(p, re.IGNORECASE)
            for group in [self.CAUSAL_MARKERS, self.CONSTRAINT_MARKERS,
                          self.PROCEDURE_MARKERS, self.QUANTITY_MARKERS]
            for p in group
        ]

        self.negative_patterns = {
            DropReason.PRICING: [re.compile(p, re.IGNORECASE) for p in self.PRICING_PATTERNS],
            DropReason.CTA_PROMO: [re.compile(p, re.IGNORECASE) for p in self.CTA_PROMO_PATTERNS],
            DropReason.PLATFORM_META: [re.compile(p, re.IGNORECASE) for p in self.PLATFORM_META_PATTERNS],
            DropReason.SCHEDULE_LOGISTICS: [re.compile(p, re.IGNORECASE) for p in self.SCHEDULE_LOGISTICS_PATTERNS],
            DropReason.GREETING_SMALLTALK: [re.compile(p, re.IGNORECASE) for p in self.GREETING_SMALLTALK_PATTERNS],
            DropReason.HEDGED_UNCERTAIN: [re.compile(p, re.IGNORECASE) for p in self.HEDGED_UNCERTAIN_PATTERNS],
        }

    def score_span(self, span: TextSpan) -> Tuple[float, float, Optional[DropReason]]:
        """
        Score a text span for salience.

        Returns:
            (positive_score, negative_score, drop_reason)
            drop_reason is None if span should be kept
        """
        text = span.text

        # Check minimum length
        if len(text.strip()) < self.min_span_length:
            return 0.0, 1.0, DropReason.OFF_TOPIC

        # Count positive cues
        positive_score = 0.0
        for pattern in self.positive_patterns:
            matches = pattern.findall(text)
            positive_score += len(matches) * 0.25  # Each positive match adds 0.25

        # Count negative cues by category
        negative_scores = {}
        for reason, patterns in self.negative_patterns.items():
            score = 0.0
            for pattern in patterns:
                matches = pattern.findall(text)
                score += len(matches) * 0.5  # Each negative match adds 0.5
            if score > 0:
                negative_scores[reason] = score

        # Determine if we should drop this span
        if not negative_scores:
            # No negative cues - keep it
            return positive_score, 0.0, None

        # Find strongest negative cue
        max_negative_reason = max(negative_scores.items(), key=lambda x: x[1])
        max_negative_score = max_negative_reason[1]

        # Decision logic:
        # - If negative score > 1.5 and positive score < 0.5, drop it
        # - If negative score > 0.5 and positive score == 0, drop it
        # - Otherwise, keep it (positive cues override weak negatives)

        if max_negative_score > 1.5 and positive_score < 0.5:
            return positive_score, max_negative_score, max_negative_reason[0]
        elif max_negative_score > 0.5 and positive_score == 0:
            return positive_score, max_negative_score, max_negative_reason[0]
        else:
            # Positive cues override - keep it
            return positive_score, max_negative_score, None

    def filter_text(
        self,
        text: str,
        time_aligned: bool = False,
        sentence_split: bool = True
    ) -> SalienceResult:
        """
        Filter a block of text, returning kept and dropped spans.

        Args:
            text: Input text to filter
            time_aligned: If True, expects text with time markers [00:00]
            sentence_split: If True, split by sentences; else by paragraphs

        Returns:
            SalienceResult with kept and dropped spans
        """
        # Split into spans
        if sentence_split:
            spans = self._split_sentences(text)
        else:
            spans = self._split_paragraphs(text)

        kept_spans = []
        dropped_spans = []
        total_positive = 0.0
        total_negative = 0.0

        for span in spans:
            pos_score, neg_score, drop_reason = self.score_span(span)
            total_positive += pos_score
            total_negative += neg_score

            if drop_reason is None:
                kept_spans.append(span)
            else:
                dropped_spans.append((span, drop_reason))

        return SalienceResult(
            kept_spans=kept_spans,
            dropped_spans=dropped_spans,
            positive_score=total_positive,
            negative_score=total_negative
        )

    def _split_sentences(self, text: str) -> List[TextSpan]:
        """Split text into sentence spans"""
        # Simple sentence splitter (can be improved with nltk/spacy)
        sentence_endings = re.compile(r'([.!?]+\s+)')
        parts = sentence_endings.split(text)

        spans = []
        current_pos = 0

        # Rejoin sentences with their punctuation
        sentences = []
        for i in range(0, len(parts), 2):
            if i + 1 < len(parts):
                sentences.append(parts[i] + parts[i + 1])
            else:
                sentences.append(parts[i])

        for sentence in sentences:
            if sentence.strip():
                spans.append(TextSpan(
                    text=sentence,
                    start_char=current_pos,
                    end_char=current_pos + len(sentence)
                ))
            current_pos += len(sentence)

        return spans

    def _split_paragraphs(self, text: str) -> List[TextSpan]:
        """Split text into paragraph spans"""
        paragraphs = text.split('\n\n')
        spans = []
        current_pos = 0

        for para in paragraphs:
            if para.strip():
                spans.append(TextSpan(
                    text=para,
                    start_char=current_pos,
                    end_char=current_pos + len(para)
                ))
            current_pos += len(para) + 2  # +2 for '\n\n'

        return spans

    def filter_combined(
        self,
        narrative: str,
        transcript: str
    ) -> Tuple[str, str, List[Dict[str, Any]]]:
        """
        Filter both narrative and transcript, returning kept text and dropped spans.

        Args:
            narrative: Frame-aware description
            transcript: Speech transcript

        Returns:
            (filtered_narrative, filtered_transcript, dropped_spans_list)
        """
        # Filter narrative
        narrative_result = self.filter_text(narrative, sentence_split=True)
        filtered_narrative = '\n'.join(span.text for span in narrative_result.kept_spans)

        # Filter transcript
        transcript_result = self.filter_text(transcript, sentence_split=True)
        filtered_transcript = '\n'.join(span.text for span in transcript_result.kept_spans)

        # Combine dropped spans
        dropped_spans_list = []

        for span, reason in narrative_result.dropped_spans:
            dropped_spans_list.append({
                "reason": reason.value,
                "span": span.text[:200]  # Truncate to 200 chars
            })

        for span, reason in transcript_result.dropped_spans:
            dropped_spans_list.append({
                "reason": reason.value,
                "span": span.text[:200]
            })

        return filtered_narrative, filtered_transcript, dropped_spans_list


# Convenience function
def filter_content(
    narrative: str,
    transcript: str,
    pool_config: Optional[Dict[str, Any]] = None
) -> Tuple[str, str, List[Dict[str, Any]]]:
    """
    Filter narrative and transcript content.

    Args:
        narrative: Frame-aware description
        transcript: Speech transcript
        pool_config: Per-pool configuration

    Returns:
        (filtered_narrative, filtered_transcript, dropped_spans)
    """
    gate = SalienceGate(pool_config=pool_config)
    return gate.filter_combined(narrative, transcript)


__all__ = [
    'SalienceGate',
    'DropReason',
    'TextSpan',
    'SalienceResult',
    'filter_content',
]
