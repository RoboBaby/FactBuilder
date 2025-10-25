"""
Retrieval Re-ranker with IVS and Creator Depth.

Based on spec section 10: Retrieval re-ranker (so the agent "knows the difference")

Ranking formula:
Score = 0.60*SemSim + 0.25*IVS + 0.10*Depth(creator) - 0.05*DupPenaltySameCreator

Diversity: penalize if >2 facts from same creator in top-N
"""

from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass
from collections import Counter


@dataclass
class RankedFact:
    """A fact with ranking score and components"""
    fact: Dict[str, Any]
    rank: int
    score: float
    sem_sim: float
    ivs: float
    creator_depth: float
    dup_penalty: float


class RetrievalReranker:
    """
    Re-ranks facts from semantic search using IVS, creator depth, and diversity.
    """

    def __init__(
        self,
        sem_sim_weight: float = 0.60,
        ivs_weight: float = 0.25,
        depth_weight: float = 0.10,
        dup_penalty_weight: float = 0.05,
        max_per_creator: int = 2
    ):
        """
        Initialize re-ranker.

        Args:
            sem_sim_weight: Weight for semantic similarity (default 0.60)
            ivs_weight: Weight for IVS (default 0.25)
            depth_weight: Weight for creator depth (default 0.10)
            dup_penalty_weight: Weight for duplicate penalty (default 0.05)
            max_per_creator: Max facts from same creator before penalty (default 2)
        """
        self.sem_sim_weight = sem_sim_weight
        self.ivs_weight = ivs_weight
        self.depth_weight = depth_weight
        self.dup_penalty_weight = dup_penalty_weight
        self.max_per_creator = max_per_creator

    def rerank(
        self,
        candidates: List[Dict[str, Any]],
        top_k: int = 10,
        apply_diversity: bool = True
    ) -> List[RankedFact]:
        """
        Re-rank candidate facts.

        Args:
            candidates: List of facts with semantic similarity scores
                        Each fact should have:
                        - fact: the fact dict
                        - sem_sim: semantic similarity score [0, 1]
                        - ivs: information value score
                        - creator_id: creator ID
                        - creator_depth: creator depth score
            top_k: Number of top results to return
            apply_diversity: Whether to apply diversity penalty

        Returns:
            List of RankedFact, sorted by score descending
        """
        # Normalize IVS and depth scores across candidates
        ivs_scores = [c.get('ivs', 0) for c in candidates]
        depth_scores = [c.get('creator_depth', 0) for c in candidates]

        ivs_max = max(ivs_scores) if ivs_scores else 1.0
        depth_max = max(depth_scores) if depth_scores else 1.0

        # Track creators for diversity
        creator_counts = Counter()

        # Score each candidate
        scored = []
        for candidate in candidates:
            sem_sim = candidate.get('sem_sim', 0.0)
            ivs = candidate.get('ivs', 0.0)
            creator_depth = candidate.get('creator_depth', 0.0)
            creator_id = candidate.get('creator_id')

            # Normalize IVS and depth
            ivs_norm = ivs / ivs_max if ivs_max > 0 else 0.0
            depth_norm = creator_depth / depth_max if depth_max > 0 else 0.0

            # Duplicate penalty (if same creator already appears)
            dup_penalty = 0.0
            if apply_diversity and creator_id is not None:
                if creator_counts[creator_id] >= self.max_per_creator:
                    # Exponential penalty for additional facts from same creator
                    dup_penalty = 0.1 * (creator_counts[creator_id] - self.max_per_creator + 1)

            # Compute final score
            score = (
                self.sem_sim_weight * sem_sim +
                self.ivs_weight * ivs_norm +
                self.depth_weight * depth_norm -
                self.dup_penalty_weight * dup_penalty
            )

            scored.append({
                'fact': candidate.get('fact', candidate),
                'score': score,
                'sem_sim': sem_sim,
                'ivs': ivs,
                'creator_depth': creator_depth,
                'dup_penalty': dup_penalty,
                'creator_id': creator_id
            })

            # Track creator
            if creator_id is not None:
                creator_counts[creator_id] += 1

        # Sort by score descending
        scored.sort(key=lambda x: x['score'], reverse=True)

        # Take top-k
        top_facts = scored[:top_k]

        # Build RankedFact objects
        ranked = []
        for i, item in enumerate(top_facts):
            ranked.append(RankedFact(
                fact=item['fact'],
                rank=i + 1,
                score=item['score'],
                sem_sim=item['sem_sim'],
                ivs=item['ivs'],
                creator_depth=item['creator_depth'],
                dup_penalty=item['dup_penalty']
            ))

        return ranked

    def explain_ranking(self, ranked_fact: RankedFact) -> str:
        """
        Generate human-readable explanation for a fact's ranking.

        Args:
            ranked_fact: RankedFact to explain

        Returns:
            Explanation string
        """
        explanation = f"Rank #{ranked_fact.rank} (score: {ranked_fact.score:.3f})\n"
        explanation += f"  - Semantic similarity: {ranked_fact.sem_sim:.3f} " \
                       f"(weight: {self.sem_sim_weight}, contrib: {self.sem_sim_weight * ranked_fact.sem_sim:.3f})\n"
        explanation += f"  - Information value (IVS): {ranked_fact.ivs:.3f} " \
                       f"(weight: {self.ivs_weight})\n"
        explanation += f"  - Creator depth: {ranked_fact.creator_depth:.3f} " \
                       f"(weight: {self.depth_weight})\n"

        if ranked_fact.dup_penalty > 0:
            explanation += f"  - Duplicate penalty: -{ranked_fact.dup_penalty:.3f} " \
                           f"(weight: {self.dup_penalty_weight})\n"

        return explanation


class DiversityFilter:
    """
    Applies diversity constraints to fact lists.
    """

    def __init__(self, max_per_creator: int = 2):
        self.max_per_creator = max_per_creator

    def filter(self, facts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter facts to ensure diversity (max N per creator).

        Args:
            facts: List of facts, each with 'creator_id'

        Returns:
            Filtered list of facts
        """
        creator_counts = Counter()
        filtered = []

        for fact in facts:
            creator_id = fact.get('creator_id')

            if creator_id is None:
                # No creator info - always include
                filtered.append(fact)
            elif creator_counts[creator_id] < self.max_per_creator:
                # Under limit - include
                filtered.append(fact)
                creator_counts[creator_id] += 1
            # else: skip (over limit)

        return filtered

    def diversify_by_predicate(
        self,
        facts: List[Dict[str, Any]],
        max_per_predicate: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Diversify by predicate type.

        Args:
            facts: List of facts
            max_per_predicate: Max facts per predicate

        Returns:
            Diversified list
        """
        predicate_counts = Counter()
        diversified = []

        for fact in facts:
            predicate = fact.get('predicate')

            if predicate is None:
                diversified.append(fact)
            elif predicate_counts[predicate] < max_per_predicate:
                diversified.append(fact)
                predicate_counts[predicate] += 1

        return diversified


def rerank_facts(
    candidates: List[Dict[str, Any]],
    top_k: int = 10,
    apply_diversity: bool = True
) -> List[RankedFact]:
    """
    Convenience function to re-rank facts.

    Args:
        candidates: List of candidate facts with scores
        top_k: Number of top results
        apply_diversity: Apply diversity penalty

    Returns:
        List of RankedFact
    """
    reranker = RetrievalReranker()
    return reranker.rerank(candidates, top_k=top_k, apply_diversity=apply_diversity)


def apply_diversity(
    facts: List[Dict[str, Any]],
    max_per_creator: int = 2
) -> List[Dict[str, Any]]:
    """
    Apply diversity filter to facts.

    Args:
        facts: List of facts
        max_per_creator: Max facts per creator

    Returns:
        Filtered facts
    """
    filter = DiversityFilter(max_per_creator=max_per_creator)
    return filter.filter(facts)


__all__ = [
    'RetrievalReranker',
    'DiversityFilter',
    'RankedFact',
    'rerank_facts',
    'apply_diversity',
]
