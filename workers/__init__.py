"""
Worker modules for fact extraction pipeline.
"""

from .salience_gate import SalienceGate, DropReason, filter_content
from .canonicalize import Canonicalizer, canonicalize_fact, canonicalize_factset
from .dedupe import DeduplicationWorker, deduplicate_facts
from .score import IVSScorer, FactScore, CreatorMetrics, compute_fact_ivs, compute_creator_depth
from .reranker import RetrievalReranker, RankedFact, rerank_facts, apply_diversity
from .extractor import ExtractionPipeline, OpenAIExtractor, ClaudeExtractor

__all__ = [
    # Salience gate
    'SalienceGate',
    'DropReason',
    'filter_content',
    # Canonicalization
    'Canonicalizer',
    'canonicalize_fact',
    'canonicalize_factset',
    # Deduplication
    'DeduplicationWorker',
    'deduplicate_facts',
    # Scoring
    'IVSScorer',
    'FactScore',
    'CreatorMetrics',
    'compute_fact_ivs',
    'compute_creator_depth',
    # Re-ranking
    'RetrievalReranker',
    'RankedFact',
    'rerank_facts',
    'apply_diversity',
    # Extraction
    'ExtractionPipeline',
    'OpenAIExtractor',
    'ClaudeExtractor',
]
