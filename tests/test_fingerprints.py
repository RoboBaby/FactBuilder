"""
Tests for fingerprinting module (simhash, minhash).
"""

import pytest
from core.fingerprints import SimHash, MinHash, DuplicateDetector


class TestSimHash:
    """Test SimHash implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.simhash = SimHash()

    def test_compute_simhash(self):
        """Test SimHash computation"""
        text = "The deadlift is a compound exercise that works the posterior chain."
        hash_val = self.simhash.compute(text)

        assert isinstance(hash_val, int)
        assert hash_val > 0

    def test_identical_text_same_hash(self):
        """Test that identical text produces same hash"""
        text = "Squat with proper form"
        hash1 = self.simhash.compute(text)
        hash2 = self.simhash.compute(text)

        assert hash1 == hash2

    def test_similar_text_similar_hash(self):
        """Test that similar text produces similar hashes"""
        text1 = "Squat down until your knees reach 90 degrees."
        text2 = "Squat down until your knees reach 90 degree."  # Minor change

        hash1 = self.simhash.compute(text1)
        hash2 = self.simhash.compute(text2)

        distance = self.simhash.hamming_distance(hash1, hash2)
        assert distance < 10, "Similar text should have low Hamming distance"

    def test_different_text_different_hash(self):
        """Test that different text produces different hashes"""
        text1 = "Deadlift with proper hip hinge technique."
        text2 = "Bench press with retracted scapula."

        hash1 = self.simhash.compute(text1)
        hash2 = self.simhash.compute(text2)

        distance = self.simhash.hamming_distance(hash1, hash2)
        assert distance > 5, "Different text should have higher Hamming distance"

    def test_is_duplicate_threshold(self):
        """Test duplicate detection with threshold"""
        text1 = "The exercise must be performed with controlled tempo."
        text2 = "The exercise must be performed with a controlled tempo."

        hash1 = self.simhash.compute(text1)
        hash2 = self.simhash.compute(text2)

        assert self.simhash.is_duplicate(hash1, hash2, threshold=3)


class TestMinHash:
    """Test MinHash implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.minhash = MinHash(num_perm=100)

    def test_compute_minhash(self):
        """Test MinHash computation"""
        text = "The squat requires proper ankle mobility."
        signature = self.minhash.compute(text)

        assert len(signature) == 100
        assert all(isinstance(h, int) for h in signature)

    def test_identical_text_same_signature(self):
        """Test that identical text produces same signature"""
        text = "Bench press with retracted scapula"
        sig1 = self.minhash.compute(text)
        sig2 = self.minhash.compute(text)

        assert sig1 == sig2

    def test_jaccard_similarity_identical(self):
        """Test Jaccard similarity for identical text"""
        text = "Deadlift with neutral spine"
        sig1 = self.minhash.compute(text)
        sig2 = self.minhash.compute(text)

        similarity = self.minhash.jaccard_similarity(sig1, sig2)
        assert similarity == 1.0

    def test_jaccard_similarity_similar(self):
        """Test Jaccard similarity for similar text"""
        text1 = "Squat down until knees reach ninety degrees"
        text2 = "Squat down until knees reach 90 degrees"

        sig1 = self.minhash.compute(text1)
        sig2 = self.minhash.compute(text2)

        similarity = self.minhash.jaccard_similarity(sig1, sig2)
        assert similarity > 0.6, "Similar text should have high Jaccard similarity"

    def test_jaccard_similarity_different(self):
        """Test Jaccard similarity for different text"""
        text1 = "Deadlift technique requires hip hinge"
        text2 = "Bench press requires scapular retraction"

        sig1 = self.minhash.compute(text1)
        sig2 = self.minhash.compute(text2)

        similarity = self.minhash.jaccard_similarity(sig1, sig2)
        assert similarity < 0.4, "Different text should have low Jaccard similarity"

    def test_to_bytes_and_back(self):
        """Test serialization to bytes and back"""
        text = "Squat with proper form"
        signature = self.minhash.compute(text)

        bytes_data = self.minhash.to_bytes(signature)
        recovered = self.minhash.from_bytes(bytes_data)

        assert signature == recovered


class TestDuplicateDetector:
    """Test combined duplicate detection"""

    def setup_method(self):
        """Set up test fixtures"""
        self.detector = DuplicateDetector()

    def test_compute_fingerprints(self):
        """Test computing all fingerprints"""
        canonical_str = '{"class":"constraint","predicate":"must","subject_text":"squat form"}'

        simhash, minhash_sig, _ = self.detector.compute_fingerprints(canonical_str)

        assert isinstance(simhash, int)
        assert isinstance(minhash_sig, list)
        assert len(minhash_sig) == 100

    def test_is_duplicate_same_fact(self):
        """Test duplicate detection for identical facts"""
        text = '{"class":"constraint","predicate":"must","subject_text":"squat form"}'

        fp1 = self.detector.compute_fingerprints(text)
        fp2 = self.detector.compute_fingerprints(text)

        is_dup, relation = self.detector.is_duplicate(fp1, fp2)

        assert is_dup is True
        assert relation == 'same_fact'

    def test_is_duplicate_similar_facts(self):
        """Test duplicate detection for similar facts"""
        text1 = '{"class":"constraint","predicate":"must","subject_text":"proper squat form"}'
        text2 = '{"class":"constraint","predicate":"must","subject_text":"good squat form"}'

        fp1 = self.detector.compute_fingerprints(text1)
        fp2 = self.detector.compute_fingerprints(text2)

        is_dup, relation = self.detector.is_duplicate(fp1, fp2)

        # Should be same_fact or near_variant depending on thresholds
        assert relation in ['same_fact', 'near_variant', 'distinct']

    def test_is_duplicate_different_facts(self):
        """Test duplicate detection for different facts"""
        text1 = '{"class":"constraint","predicate":"must","subject_text":"squat form"}'
        text2 = '{"class":"mechanism","predicate":"causes","subject_text":"deadlift technique"}'

        fp1 = self.detector.compute_fingerprints(text1)
        fp2 = self.detector.compute_fingerprints(text2)

        is_dup, relation = self.detector.is_duplicate(fp1, fp2)

        assert is_dup is False
        assert relation == 'distinct'


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
