"""
Information Value Score (IVS) and Creator Metrics.

Based on spec section 9: Information Value Score (IVS) & creator depth

IVS = rarity × specificity × support_w × trust

Where:
- rarity = ln(1 + N_creators / (1 + df_fact))
- specificity = 1 + bonuses for numeric/condition/causal/step/entity
- support_w = min(1.0 + 0.1*(support_count-1), 1.2)
- trust = clip(asr_confidence * narration_quality, 0.6, 1.0)
"""

import math
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from datetime import date


@dataclass
class FactScore:
    """Computed score components for a fact"""
    rarity: float
    specificity: float
    support_w: float
    trust: float
    ivs: float  # Final IVS score


@dataclass
class CreatorMetrics:
    """Daily creator metrics"""
    creator_id: int
    date: date
    pool_id: int
    ufr: float  # Unique Fact Rate
    rw_ufr: float  # Rarity-Weighted UFR
    depth: float  # Overall depth score
    facts_count: int
    avg_ivs: float


class IVSScorer:
    """
    Computes Information Value Score (IVS) for facts.
    """

    def __init__(self, db_connection=None):
        """
        Initialize IVS scorer.

        Args:
            db_connection: Database connection for computing rarity
        """
        self.db = db_connection

    def compute_ivs(
        self,
        fact: Dict[str, Any],
        df_fact: int,
        n_creators: int,
        support_count: int = 1,
        asr_confidence: float = 0.9,
        narration_quality: float = 0.95
    ) -> FactScore:
        """
        Compute IVS for a fact.

        Args:
            fact: Fact dict with class, predicate, qualifiers, etc.
            df_fact: Document frequency (number of creators who mentioned this)
            n_creators: Total number of creators in pool
            support_count: Number of times this fact was seen
            asr_confidence: ASR transcription confidence
            narration_quality: Narration quality score

        Returns:
            FactScore with all components
        """
        # 1. Rarity (rolling IDF)
        rarity = self._compute_rarity(df_fact, n_creators)

        # 2. Specificity
        specificity = self._compute_specificity(fact)

        # 3. Support weight
        support_w = min(1.0 + 0.1 * (support_count - 1), 1.2)

        # 4. Trust
        trust = max(min(asr_confidence * narration_quality, 1.0), 0.6)

        # 5. Final IVS
        ivs = rarity * specificity * support_w * trust

        return FactScore(
            rarity=rarity,
            specificity=specificity,
            support_w=support_w,
            trust=trust,
            ivs=ivs
        )

    def _compute_rarity(self, df_fact: int, n_creators: int) -> float:
        """
        Compute rarity score.

        rarity = ln(1 + N_creators / (1 + df_fact))

        Higher rarity = fewer creators mentioned this fact (more unique)

        Args:
            df_fact: Document frequency (creators who mentioned this)
            n_creators: Total creators in pool

        Returns:
            Rarity score
        """
        if n_creators == 0:
            return 0.0

        return math.log(1 + n_creators / (1 + df_fact))

    def _compute_specificity(self, fact: Dict[str, Any]) -> float:
        """
        Compute specificity score.

        specificity = 1 + 0.20*(has_numeric)
                        + 0.20*(has_condition)
                        + 0.25*(is_causal_or_constraint)
                        + 0.15*(has_step_index)
                        + 0.10*(mentions_named_entity)

        Args:
            fact: Fact dict

        Returns:
            Specificity score [1.0, 1.9]
        """
        score = 1.0

        qualifiers = fact.get('qualifiers', {})
        predicate = fact.get('predicate', '')
        fact_class = fact.get('class', '')

        # Has numeric qualifiers
        numeric_keys = ['angle_deg', 'duration_s', 'temperature_c', 'reps', 'sets',
                        'load_kg', 'weight_kg', 'distance_m', 'ratio', 'range_min', 'range_max']
        has_numeric = any(qualifiers.get(k) is not None for k in numeric_keys)
        if has_numeric:
            score += 0.20

        # Has condition qualifier
        if qualifiers.get('condition'):
            score += 0.20

        # Is causal or constraint predicate
        causal_predicates = {'causes', 'prevents', 'increases', 'reduces'}
        constraint_predicates = {'must', 'should', 'avoid', 'contraindicated_for'}
        if predicate in causal_predicates or predicate in constraint_predicates:
            score += 0.25

        # Has step index (procedural)
        if qualifiers.get('step_index') is not None:
            score += 0.15

        # Mentions named entity (heuristic: check for proper nouns or brand names)
        # This is a simple heuristic; in production, use NER
        subject_text = fact.get('subject_text', '')
        object_text = fact.get('object_text', '')
        has_named_entity = (
            subject_text and subject_text[0].isupper() or
            object_text and object_text[0].isupper()
        )
        if has_named_entity:
            score += 0.10

        return score

    def compute_creator_metrics(
        self,
        creator_id: int,
        pool_id: int,
        facts: List[Dict[str, Any]],
        fact_scores: List[FactScore],
        target_date: date
    ) -> CreatorMetrics:
        """
        Compute daily creator metrics.

        Metrics:
        - UFR: share of facts with df_fact == 1 (unique this window)
        - RW_UFR: rarity-weighted version
        - Depth: composite score of creator's content depth

        Args:
            creator_id: Creator ID
            pool_id: Pool ID
            facts: List of facts from this creator
            fact_scores: Corresponding IVS scores
            target_date: Date for metrics

        Returns:
            CreatorMetrics
        """
        if not facts:
            return CreatorMetrics(
                creator_id=creator_id,
                date=target_date,
                pool_id=pool_id,
                ufr=0.0,
                rw_ufr=0.0,
                depth=0.0,
                facts_count=0,
                avg_ivs=0.0
            )

        n_facts = len(facts)

        # UFR: share of facts with df_fact == 1
        unique_facts = sum(1 for f in facts if f.get('_df_fact', 1) == 1)
        ufr = unique_facts / n_facts if n_facts > 0 else 0.0

        # RW_UFR: rarity-weighted UFR
        total_rarity = sum(score.rarity for score in fact_scores)
        rw_ufr = total_rarity / n_facts if n_facts > 0 else 0.0

        # Depth score components
        avg_qualifiers = sum(
            len(f.get('qualifiers', {})) for f in facts
        ) / n_facts

        # Average steps per procedure
        procedure_facts = [f for f in facts if f.get('class') == 'procedure']
        avg_steps = 0.0
        if procedure_facts:
            total_steps = sum(
                1 for f in procedure_facts
                if f.get('qualifiers', {}).get('step_index') is not None
            )
            avg_steps = total_steps / len(procedure_facts)

        # Rate of causal/constraint predicates
        causal_constraint_predicates = {
            'causes', 'prevents', 'increases', 'reduces',
            'must', 'should', 'avoid', 'contraindicated_for'
        }
        causal_constraint_rate = sum(
            1 for f in facts if f.get('predicate') in causal_constraint_predicates
        ) / n_facts

        # Median IVS of top-50 facts
        sorted_ivs = sorted([s.ivs for s in fact_scores], reverse=True)
        top_50_ivs = sorted_ivs[:50]
        median_top_ivs = self._median(top_50_ivs) if top_50_ivs else 0.0

        # Compute depth with weights from spec
        # Depth = α*(avg qualifiers/fact) + β*(avg steps/procedure) +
        #         γ*(rate of causal/constraint) + δ*(median IVS top-50)
        # α=0.35, β=0.25, γ=0.25, δ=0.15
        depth = (
            0.35 * min(avg_qualifiers / 3.0, 1.0) +  # Normalize by 3 qualifiers
            0.25 * min(avg_steps / 5.0, 1.0) +  # Normalize by 5 steps
            0.25 * causal_constraint_rate +
            0.15 * min(median_top_ivs / 2.0, 1.0)  # Normalize by IVS=2.0
        )

        # Average IVS
        avg_ivs = sum(s.ivs for s in fact_scores) / n_facts

        return CreatorMetrics(
            creator_id=creator_id,
            date=target_date,
            pool_id=pool_id,
            ufr=ufr,
            rw_ufr=rw_ufr,
            depth=depth,
            facts_count=n_facts,
            avg_ivs=avg_ivs
        )

    def _median(self, values: List[float]) -> float:
        """Compute median of a list"""
        if not values:
            return 0.0

        sorted_values = sorted(values)
        n = len(sorted_values)

        if n % 2 == 0:
            return (sorted_values[n//2 - 1] + sorted_values[n//2]) / 2
        else:
            return sorted_values[n//2]


def compute_fact_ivs(
    fact: Dict[str, Any],
    pool_stats: Dict[str, Any],
    support_count: int = 1,
    asr_confidence: float = 0.9,
    narration_quality: float = 0.95
) -> FactScore:
    """
    Convenience function to compute IVS for a fact.

    Args:
        fact: Fact dict
        pool_stats: Dict with 'df_fact' and 'n_creators'
        support_count: Support count
        asr_confidence: ASR confidence
        narration_quality: Narration quality

    Returns:
        FactScore
    """
    scorer = IVSScorer()
    return scorer.compute_ivs(
        fact=fact,
        df_fact=pool_stats.get('df_fact', 1),
        n_creators=pool_stats.get('n_creators', 100),
        support_count=support_count,
        asr_confidence=asr_confidence,
        narration_quality=narration_quality
    )


def compute_creator_depth(
    creator_id: int,
    pool_id: int,
    facts: List[Dict[str, Any]],
    fact_scores: List[FactScore],
    target_date: date
) -> CreatorMetrics:
    """
    Convenience function to compute creator metrics.

    Args:
        creator_id: Creator ID
        pool_id: Pool ID
        facts: List of facts
        fact_scores: List of scores
        target_date: Target date

    Returns:
        CreatorMetrics
    """
    scorer = IVSScorer()
    return scorer.compute_creator_metrics(
        creator_id=creator_id,
        pool_id=pool_id,
        facts=facts,
        fact_scores=fact_scores,
        target_date=target_date
    )


__all__ = [
    'IVSScorer',
    'FactScore',
    'CreatorMetrics',
    'compute_fact_ivs',
    'compute_creator_depth',
]
