"""
Fingerprinting for deduplication: simhash, minhash, and embeddings.

Based on spec section 8: Dedupe & near-duplicate logic
"""

import hashlib
import struct
from typing import List, Set, Tuple, Optional
import re


class SimHash:
    """
    64-bit SimHash implementation for approximate duplicate detection.
    Uses Hamming distance to find near-duplicates.
    """

    def __init__(self, hash_bits: int = 64):
        self.hash_bits = hash_bits

    def compute(self, text: str) -> int:
        """
        Compute SimHash for text.

        Args:
            text: Input text

        Returns:
            64-bit integer hash
        """
        # Tokenize (5-grams of characters)
        tokens = self._tokenize(text)

        # Initialize bit vector
        v = [0] * self.hash_bits

        # For each token
        for token in tokens:
            # Hash the token
            h = self._hash_token(token)

            # Update bit vector
            for i in range(self.hash_bits):
                if h & (1 << i):
                    v[i] += 1
                else:
                    v[i] -= 1

        # Compute final hash
        fingerprint = 0
        for i in range(self.hash_bits):
            if v[i] > 0:
                fingerprint |= (1 << i)

        return fingerprint

    def hamming_distance(self, hash1: int, hash2: int) -> int:
        """
        Compute Hamming distance between two hashes.

        Args:
            hash1: First hash
            hash2: Second hash

        Returns:
            Number of differing bits
        """
        xor = hash1 ^ hash2
        # Count set bits
        distance = 0
        while xor:
            distance += 1
            xor &= xor - 1  # Remove rightmost set bit
        return distance

    def is_duplicate(self, hash1: int, hash2: int, threshold: int = 3) -> bool:
        """
        Check if two hashes represent duplicates.

        Args:
            hash1: First hash
            hash2: Second hash
            threshold: Maximum Hamming distance for duplicates (default 3)

        Returns:
            True if hashes are within threshold
        """
        return self.hamming_distance(hash1, hash2) <= threshold

    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text into 5-grams"""
        # Normalize
        text = text.lower()
        text = re.sub(r'\s+', ' ', text)

        # Generate 5-grams
        tokens = []
        for i in range(len(text) - 4):
            tokens.append(text[i:i+5])

        return tokens if tokens else [text]  # Fallback for very short text

    def _hash_token(self, token: str) -> int:
        """Hash a token to a 64-bit integer"""
        h = hashlib.md5(token.encode('utf-8')).digest()
        return struct.unpack('<Q', h[:8])[0]


class MinHash:
    """
    MinHash implementation for Jaccard similarity estimation.
    Uses multiple hash permutations.
    """

    def __init__(self, num_perm: int = 100, seed: int = 42):
        """
        Initialize MinHash.

        Args:
            num_perm: Number of permutation functions (default 100)
            seed: Random seed for hash functions
        """
        self.num_perm = num_perm
        self.seed = seed
        self._initialize_hash_functions()

    def _initialize_hash_functions(self):
        """Initialize hash function parameters"""
        # Use different seeds for each permutation
        import random
        random.seed(self.seed)

        # Generate random coefficients for hash functions
        # h(x) = (a * x + b) mod c
        max_hash = (1 << 32) - 1
        self.hash_funcs = [
            (random.randint(1, max_hash), random.randint(0, max_hash))
            for _ in range(self.num_perm)
        ]

    def compute(self, text: str) -> List[int]:
        """
        Compute MinHash signature for text.

        Args:
            text: Input text

        Returns:
            List of hash values (signature)
        """
        # Tokenize into 5-grams
        tokens = self._tokenize(text)

        if not tokens:
            return [0] * self.num_perm

        # Compute hash for each token
        token_hashes = set()
        for token in tokens:
            h = self._hash_token(token)
            token_hashes.add(h)

        # Compute MinHash signature
        signature = []
        max_hash = (1 << 32) - 1

        for a, b in self.hash_funcs:
            min_hash = max_hash + 1
            for token_hash in token_hashes:
                # Apply permutation
                h = (a * token_hash + b) % max_hash
                if h < min_hash:
                    min_hash = h
            signature.append(min_hash)

        return signature

    def jaccard_similarity(self, sig1: List[int], sig2: List[int]) -> float:
        """
        Estimate Jaccard similarity from MinHash signatures.

        Args:
            sig1: First signature
            sig2: Second signature

        Returns:
            Estimated Jaccard similarity [0, 1]
        """
        if len(sig1) != len(sig2):
            raise ValueError("Signatures must have same length")

        matches = sum(1 for i in range(len(sig1)) if sig1[i] == sig2[i])
        return matches / len(sig1)

    def to_bytes(self, signature: List[int]) -> bytes:
        """Convert signature to bytes for storage"""
        return struct.pack(f'{len(signature)}I', *signature)

    def from_bytes(self, data: bytes) -> List[int]:
        """Convert bytes back to signature"""
        return list(struct.unpack(f'{len(data)//4}I', data))

    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text into 5-grams"""
        text = text.lower()
        text = re.sub(r'\s+', ' ', text)

        tokens = []
        for i in range(len(text) - 4):
            tokens.append(text[i:i+5])

        return tokens if tokens else [text]

    def _hash_token(self, token: str) -> int:
        """Hash a token to a 32-bit integer"""
        h = hashlib.md5(token.encode('utf-8')).digest()
        return struct.unpack('<I', h[:4])[0]


class DuplicateDetector:
    """
    Combines SimHash, MinHash, and embeddings for duplicate detection.

    Decision logic from spec section 8:
    - same_fact if hamming(simhash) ≤ 3 OR (cosine ≥ 0.92 AND jaccard ≥ 0.65)
    - near_variant if 0.85 ≤ cosine < 0.92
    """

    def __init__(
        self,
        simhash_threshold: int = 3,
        cosine_same_threshold: float = 0.92,
        cosine_variant_threshold: float = 0.85,
        jaccard_threshold: float = 0.65
    ):
        self.simhash = SimHash()
        self.minhash = MinHash(num_perm=100)

        self.simhash_threshold = simhash_threshold
        self.cosine_same_threshold = cosine_same_threshold
        self.cosine_variant_threshold = cosine_variant_threshold
        self.jaccard_threshold = jaccard_threshold

    def compute_fingerprints(
        self,
        canonical_str: str,
        embedding: Optional[List[float]] = None
    ) -> Tuple[int, List[int], Optional[List[float]]]:
        """
        Compute all fingerprints for a fact.

        Args:
            canonical_str: Canonical JSON string
            embedding: Optional pre-computed embedding vector

        Returns:
            (simhash, minhash_sig, embedding)
        """
        simhash_val = self.simhash.compute(canonical_str)
        minhash_sig = self.minhash.compute(canonical_str)

        return simhash_val, minhash_sig, embedding

    def is_duplicate(
        self,
        fingerprints1: Tuple[int, List[int], Optional[List[float]]],
        fingerprints2: Tuple[int, List[int], Optional[List[float]]]
    ) -> Tuple[bool, str]:
        """
        Check if two facts are duplicates.

        Args:
            fingerprints1: (simhash, minhash_sig, embedding) for fact 1
            fingerprints2: (simhash, minhash_sig, embedding) for fact 2

        Returns:
            (is_duplicate, relation_type)
            relation_type is one of: 'same_fact', 'near_variant', or 'distinct'
        """
        simhash1, minhash1, embed1 = fingerprints1
        simhash2, minhash2, embed2 = fingerprints2

        # Check SimHash
        hamming_dist = self.simhash.hamming_distance(simhash1, simhash2)

        if hamming_dist <= self.simhash_threshold:
            return True, 'same_fact'

        # Check MinHash (Jaccard similarity)
        jaccard = self.minhash.jaccard_similarity(minhash1, minhash2)

        # Check embedding cosine similarity (if available)
        cosine = None
        if embed1 is not None and embed2 is not None:
            cosine = self._cosine_similarity(embed1, embed2)

            # Decision logic
            if cosine >= self.cosine_same_threshold and jaccard >= self.jaccard_threshold:
                return True, 'same_fact'
            elif cosine >= self.cosine_variant_threshold:
                return False, 'near_variant'

        # Not a duplicate
        return False, 'distinct'

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Compute cosine similarity between two vectors"""
        if len(vec1) != len(vec2):
            raise ValueError("Vectors must have same length")

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = sum(a * a for a in vec1) ** 0.5
        norm2 = sum(b * b for b in vec2) ** 0.5

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)


def compute_simhash(text: str) -> int:
    """Convenience function to compute SimHash"""
    sh = SimHash()
    return sh.compute(text)


def compute_minhash(text: str) -> List[int]:
    """Convenience function to compute MinHash"""
    mh = MinHash()
    return mh.compute(text)


__all__ = [
    'SimHash',
    'MinHash',
    'DuplicateDetector',
    'compute_simhash',
    'compute_minhash',
]
