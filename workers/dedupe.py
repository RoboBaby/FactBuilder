"""
Deduplication Worker - Finds and merges duplicate facts.

Based on spec section 8: Dedupe & near-duplicate logic

Decision logic:
- same_fact if hamming(simhash) ≤ 3 OR (cosine ≥ 0.92 AND jaccard ≥ 0.65)
- near_variant if 0.85 ≤ cosine < 0.92
- On same_fact: do NOT insert another row; increment support_count, keep best evidence
- On near_variant: insert + link with relation="near_variant"
"""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

from core.fingerprints import DuplicateDetector, SimHash, MinHash


@dataclass
class DedupeResult:
    """Result of deduplication check"""
    is_duplicate: bool
    existing_fact_id: Optional[int]
    relation: str  # 'same_fact', 'near_variant', or 'distinct'
    similarity_score: float


class DeduplicationWorker:
    """
    Handles deduplication of facts using multiple fingerprinting methods.
    """

    def __init__(
        self,
        db_connection=None,
        embedding_model=None
    ):
        """
        Initialize deduplication worker.

        Args:
            db_connection: Database connection for querying existing facts
            embedding_model: Model for computing embeddings (optional)
        """
        self.detector = DuplicateDetector()
        self.db = db_connection
        self.embedding_model = embedding_model

    def check_duplicate(
        self,
        canonical_str: str,
        simhash: int,
        minhash_sig: List[int],
        embedding: Optional[List[float]] = None,
        pool_id: Optional[int] = None
    ) -> DedupeResult:
        """
        Check if a fact is a duplicate of an existing fact.

        Args:
            canonical_str: Canonical JSON string
            simhash: SimHash fingerprint
            minhash_sig: MinHash signature
            embedding: Optional embedding vector
            pool_id: Optional pool ID to restrict search

        Returns:
            DedupeResult indicating if duplicate found and what kind
        """
        # 1. Quick check: exact canonical_str match
        if self.db:
            exact_match = self._find_exact_match(canonical_str, pool_id)
            if exact_match:
                return DedupeResult(
                    is_duplicate=True,
                    existing_fact_id=exact_match,
                    relation='same_fact',
                    similarity_score=1.0
                )

        # 2. SimHash-based lookup (hamming distance ≤ 3)
        if self.db:
            simhash_candidates = self._find_simhash_candidates(simhash, pool_id, threshold=3)
        else:
            simhash_candidates = []

        # 3. MinHash + Embedding check for candidates
        for candidate in simhash_candidates:
            candidate_simhash = candidate['simhash']
            candidate_minhash = self._bytes_to_minhash(candidate['minhash'])
            candidate_embed = candidate.get('embedding')

            fingerprints1 = (simhash, minhash_sig, embedding)
            fingerprints2 = (candidate_simhash, candidate_minhash, candidate_embed)

            is_dup, relation = self.detector.is_duplicate(fingerprints1, fingerprints2)

            if is_dup or relation == 'near_variant':
                # Compute similarity score
                jaccard = self.detector.minhash.jaccard_similarity(minhash_sig, candidate_minhash)

                return DedupeResult(
                    is_duplicate=is_dup,
                    existing_fact_id=candidate['fact_id'],
                    relation=relation,
                    similarity_score=jaccard
                )

        # 4. If embeddings available, do ANN search
        if embedding and self.db:
            ann_candidates = self._find_embedding_candidates(embedding, pool_id, k=10)

            for candidate in ann_candidates:
                candidate_simhash = candidate['simhash']
                candidate_minhash = self._bytes_to_minhash(candidate['minhash'])
                candidate_embed = candidate.get('embedding')

                fingerprints1 = (simhash, minhash_sig, embedding)
                fingerprints2 = (candidate_simhash, candidate_minhash, candidate_embed)

                is_dup, relation = self.detector.is_duplicate(fingerprints1, fingerprints2)

                if is_dup or relation == 'near_variant':
                    cosine = self.detector._cosine_similarity(embedding, candidate_embed)

                    return DedupeResult(
                        is_duplicate=is_dup,
                        existing_fact_id=candidate['fact_id'],
                        relation=relation,
                        similarity_score=cosine
                    )

        # No duplicate found
        return DedupeResult(
            is_duplicate=False,
            existing_fact_id=None,
            relation='distinct',
            similarity_score=0.0
        )

    def merge_duplicate(
        self,
        existing_fact_id: int,
        new_fact: Dict[str, Any],
        new_evidence: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Merge a duplicate fact into an existing one.

        Updates:
        - Increment support_count
        - Keep best evidence (prefer longer span, higher confidence)

        Args:
            existing_fact_id: ID of existing fact
            new_fact: New fact dict
            new_evidence: Evidence from new fact

        Returns:
            Update instructions dict
        """
        if not self.db:
            raise ValueError("Database connection required for merging")

        # Fetch existing fact
        existing = self._fetch_fact(existing_fact_id)

        # Increment support count
        new_support_count = existing['support_count'] + 1

        # Determine best evidence
        existing_evidence = existing['evidence']
        best_evidence = self._choose_best_evidence(existing_evidence, new_evidence)

        # Return update instructions
        return {
            'fact_id': existing_fact_id,
            'support_count': new_support_count,
            'evidence': best_evidence,
            'updated_at': 'now()'
        }

    def link_variant(
        self,
        fact_id_a: int,
        fact_id_b: int,
        similarity_score: float
    ) -> Dict[str, Any]:
        """
        Create a link between near-variant facts.

        Args:
            fact_id_a: First fact ID
            fact_id_b: Second fact ID
            similarity_score: Similarity score

        Returns:
            Link record dict
        """
        return {
            'fact_id_a': min(fact_id_a, fact_id_b),
            'fact_id_b': max(fact_id_a, fact_id_b),
            'relation': 'near_variant',
            'score': similarity_score
        }

    # ========================================================================
    # Private helper methods
    # ========================================================================

    def _find_exact_match(self, canonical_str: str, pool_id: Optional[int]) -> Optional[int]:
        """Find exact match by canonical_str"""
        # Placeholder - would query database
        # SELECT fact_id FROM facts WHERE canonical_str = ? AND pool_id = ?
        return None

    def _find_simhash_candidates(
        self,
        simhash: int,
        pool_id: Optional[int],
        threshold: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Find candidate facts with similar simhash.

        In production, this would use a specialized index (e.g., LSH or bit-slicing).
        For now, returns empty list (placeholder).

        Args:
            simhash: SimHash value
            pool_id: Optional pool ID filter
            threshold: Hamming distance threshold

        Returns:
            List of candidate facts with fingerprints
        """
        # Placeholder implementation
        # In production, would query:
        # SELECT f.fact_id, fp.simhash, fp.minhash, fp.embed_vector
        # FROM facts f JOIN fact_fingerprints fp ON f.fact_id = fp.fact_id
        # WHERE f.pool_id = ? AND hamming_distance(fp.simhash, ?) <= ?

        return []

    def _find_embedding_candidates(
        self,
        embedding: List[float],
        pool_id: Optional[int],
        k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Find candidate facts using ANN search on embeddings.

        Args:
            embedding: Query embedding vector
            pool_id: Optional pool ID filter
            k: Number of nearest neighbors

        Returns:
            List of candidate facts with fingerprints
        """
        # Placeholder implementation
        # In production, would use pgvector or external FAISS/HNSW index:
        # SELECT f.fact_id, fp.simhash, fp.minhash, fp.embed_vector
        # FROM facts f JOIN fact_fingerprints fp ON f.fact_id = fp.fact_id
        # WHERE f.pool_id = ?
        # ORDER BY fp.embed_vector <=> ?::vector
        # LIMIT ?

        return []

    def _fetch_fact(self, fact_id: int) -> Dict[str, Any]:
        """Fetch a fact by ID"""
        # Placeholder
        return {
            'fact_id': fact_id,
            'support_count': 1,
            'evidence': {}
        }

    def _choose_best_evidence(
        self,
        evidence1: Dict[str, Any],
        evidence2: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Choose the best evidence between two options.

        Criteria:
        1. Prefer longer span
        2. Prefer evidence with time markers
        3. Prefer higher confidence (if available)

        Args:
            evidence1: First evidence dict
            evidence2: Second evidence dict

        Returns:
            Best evidence dict
        """
        span1 = evidence1.get('span', '')
        span2 = evidence2.get('span', '')

        # Prefer longer span
        if len(span2) > len(span1) * 1.2:  # 20% longer
            return evidence2
        elif len(span1) > len(span2) * 1.2:
            return evidence1

        # Prefer evidence with time markers
        has_time1 = evidence1.get('start_s') is not None
        has_time2 = evidence2.get('start_s') is not None

        if has_time2 and not has_time1:
            return evidence2
        elif has_time1 and not has_time2:
            return evidence1

        # Default to first
        return evidence1

    def _bytes_to_minhash(self, minhash_bytes: bytes) -> List[int]:
        """Convert minhash bytes to signature list"""
        mh = MinHash()
        return mh.from_bytes(minhash_bytes) if minhash_bytes else []


def deduplicate_facts(
    facts: List[Dict[str, Any]],
    pool_id: int,
    db_connection=None
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Deduplicate a list of facts.

    Args:
        facts: List of canonical facts with fingerprints
        pool_id: Pool ID
        db_connection: Database connection

    Returns:
        (unique_facts, merge_instructions)
    """
    worker = DeduplicationWorker(db_connection=db_connection)

    unique_facts = []
    merge_instructions = []

    for fact in facts:
        canonical_str = fact.get('_canonical_str', '')
        simhash = fact.get('_simhash', 0)
        minhash_sig = fact.get('_minhash', [])
        embedding = fact.get('_embedding')

        result = worker.check_duplicate(
            canonical_str=canonical_str,
            simhash=simhash,
            minhash_sig=minhash_sig,
            embedding=embedding,
            pool_id=pool_id
        )

        if result.is_duplicate:
            # Merge into existing
            merge_instr = worker.merge_duplicate(
                existing_fact_id=result.existing_fact_id,
                new_fact=fact,
                new_evidence=fact.get('evidence', {})
            )
            merge_instructions.append(merge_instr)
        elif result.relation == 'near_variant':
            # Insert as new but create link
            unique_facts.append(fact)
            merge_instructions.append({
                'action': 'link_variant',
                'fact_id_a': result.existing_fact_id,
                'fact_id_b': None,  # Will be filled after insertion
                'score': result.similarity_score
            })
        else:
            # Truly unique
            unique_facts.append(fact)

    return unique_facts, merge_instructions


__all__ = [
    'DeduplicationWorker',
    'DedupeResult',
    'deduplicate_facts',
]
