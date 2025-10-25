"""
Extraction Worker - Orchestrates the end-to-end fact extraction pipeline.

Pipeline steps (from spec section 12):
1. Chunk narrative+transcript → salience gate → kept spans
2. Call extractor (OpenAI/Claude) → JSON (schema-valid)
3. Canonicalize: entity link, normalize units, quantize, build canonical_str
4. Dedupe: compute signatures; ANN + LSH lookup; apply thresholds
5. Score: compute IVS; write fact_scores
6. Update creator daily metrics
"""

from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
import json

from workers.salience_gate import SalienceGate, filter_content
from workers.canonicalize import Canonicalizer, canonicalize_factset
from workers.dedupe import DeduplicationWorker
from workers.score import IVSScorer
from core.fingerprints import DuplicateDetector
from schema.validation import validate_factset


class ExtractionPipeline:
    """
    Orchestrates the complete extraction pipeline.
    """

    def __init__(
        self,
        llm_client,  # OpenAI or Anthropic client
        db_connection=None,
        embedding_model=None,
        pool_config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize extraction pipeline.

        Args:
            llm_client: LLM client (OpenAI or Anthropic)
            db_connection: Database connection
            embedding_model: Embedding model for vector generation
            pool_config: Per-pool configuration
        """
        self.llm_client = llm_client
        self.db = db_connection
        self.embedding_model = embedding_model
        self.pool_config = pool_config or {}

        # Initialize workers
        self.salience_gate = SalienceGate(pool_config=pool_config)
        self.canonicalizer = Canonicalizer()
        self.dedupe_worker = DeduplicationWorker(db_connection=db_connection)
        self.ivs_scorer = IVSScorer(db_connection=db_connection)
        self.duplicate_detector = DuplicateDetector()

        # Load prompts
        self._load_prompts()

    def _load_prompts(self):
        """Load extraction prompts from files"""
        prompt_dir = Path(__file__).parent.parent / "prompts"

        with open(prompt_dir / "extractor.system.txt", 'r') as f:
            self.system_prompt = f.read()

        with open(prompt_dir / "extractor.user.txt", 'r') as f:
            self.user_prompt_template = f.read()

    def extract_from_source(
        self,
        source_id: str,
        creator_id: str,
        pool_id: int,
        narrative: str,
        transcript: str,
        lang: str = "en",
        duration_s: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Extract facts from a single source (video).

        Args:
            source_id: Source identifier
            creator_id: Creator identifier
            pool_id: Pool ID
            narrative: Frame-aware description
            transcript: Speech transcript
            lang: Language code
            duration_s: Video duration in seconds

        Returns:
            Dict with extraction results and stats
        """
        results = {
            'source_id': source_id,
            'creator_id': creator_id,
            'pool_id': pool_id,
            'facts': [],
            'dropped_spans': [],
            'stats': {}
        }

        # Step 1: Salience gate
        filtered_narrative, filtered_transcript, dropped_spans = self.salience_gate.filter_combined(
            narrative, transcript
        )

        results['dropped_spans'] = dropped_spans
        results['stats']['spans_dropped'] = len(dropped_spans)
        results['stats']['spans_kept'] = 'unknown'  # Would need to count

        # Step 2: LLM extraction
        factset = self._extract_with_llm(
            source_id=source_id,
            creator_id=creator_id,
            pool_id=pool_id,
            narrative=filtered_narrative,
            transcript=filtered_transcript,
            lang=lang,
            duration_s=duration_s
        )

        # Step 3: Validate schema
        validation = validate_factset(factset)
        if not validation.is_valid:
            results['errors'] = validation.errors
            results['stats']['validation_failed'] = True
            return results

        results['stats']['facts_extracted'] = len(factset.get('facts', []))

        # Step 4: Canonicalize
        canonical_factset = canonicalize_factset(factset)

        # Step 5: Compute fingerprints
        facts_with_fingerprints = []
        for fact in canonical_factset.get('facts', []):
            canonical_str = fact.get('_canonical_str', '')

            # Compute simhash, minhash
            simhash, minhash_sig, _ = self.duplicate_detector.compute_fingerprints(canonical_str)

            # Compute embedding (if model available)
            embedding = None
            if self.embedding_model:
                embedding = self._compute_embedding(canonical_str)

            fact['_simhash'] = simhash
            fact['_minhash'] = minhash_sig
            fact['_embedding'] = embedding

            facts_with_fingerprints.append(fact)

        # Step 6: Dedupe check
        unique_facts = []
        duplicate_count = 0

        for fact in facts_with_fingerprints:
            dedupe_result = self.dedupe_worker.check_duplicate(
                canonical_str=fact.get('_canonical_str', ''),
                simhash=fact['_simhash'],
                minhash_sig=fact['_minhash'],
                embedding=fact.get('_embedding'),
                pool_id=pool_id
            )

            if dedupe_result.is_duplicate:
                # Merge into existing fact
                duplicate_count += 1
                # In production, would update database here
            else:
                unique_facts.append(fact)

        results['facts'] = unique_facts
        results['stats']['facts_unique'] = len(unique_facts)
        results['stats']['facts_duplicate'] = duplicate_count

        # Step 7: Compute IVS scores
        # (In production, would fetch pool stats from DB)
        pool_stats = {'n_creators': 100, 'df_fact': 1}

        for fact in unique_facts:
            ivs_score = self.ivs_scorer.compute_ivs(
                fact=fact,
                df_fact=pool_stats['df_fact'],
                n_creators=pool_stats['n_creators'],
                support_count=1
            )
            fact['_ivs_score'] = ivs_score

        results['stats']['avg_ivs'] = sum(
            f['_ivs_score'].ivs for f in unique_facts
        ) / len(unique_facts) if unique_facts else 0.0

        return results

    def _extract_with_llm(
        self,
        source_id: str,
        creator_id: str,
        pool_id: int,
        narrative: str,
        transcript: str,
        lang: str,
        duration_s: Optional[float]
    ) -> Dict[str, Any]:
        """
        Call LLM to extract facts.

        This is a placeholder - in production, would call OpenAI or Claude.

        Args:
            source_id: Source ID
            creator_id: Creator ID
            pool_id: Pool ID
            narrative: Filtered narrative
            transcript: Filtered transcript
            lang: Language
            duration_s: Duration

        Returns:
            FactSet JSON dict
        """
        # Format user prompt
        user_prompt = self.user_prompt_template.format(
            pool_id=pool_id,
            lang=lang,
            narrative=narrative,
            transcript=transcript
        )

        # Placeholder: would call LLM here
        # For OpenAI:
        # response = self.llm_client.chat.completions.create(
        #     model="gpt-4o-2024-08-06",
        #     messages=[
        #         {"role": "system", "content": self.system_prompt},
        #         {"role": "user", "content": user_prompt}
        #     ],
        #     response_format={
        #         "type": "json_schema",
        #         "json_schema": {"name": "FactSet", "schema": schema, "strict": True}
        #     },
        #     temperature=0.1
        # )
        # factset = json.loads(response.choices[0].message.content)

        # For Claude:
        # response = self.llm_client.messages.create(
        #     model="claude-3-5-sonnet-20250101",
        #     system=self.system_prompt,
        #     tools=[claude_tool],
        #     tool_choice={"type": "tool", "name": "emit_facts"},
        #     messages=[{"role": "user", "content": user_prompt}]
        # )
        # factset = response.content[0].input

        # Return empty factset for now
        return {
            "source": {
                "source_id": source_id,
                "creator_id": creator_id,
                "pool_id": pool_id,
                "lang": lang,
                "duration_s": duration_s
            },
            "facts": [],
            "dropped_spans": []
        }

    def _compute_embedding(self, text: str) -> List[float]:
        """
        Compute embedding for text.

        Placeholder - would call actual embedding model.

        Args:
            text: Input text

        Returns:
            Embedding vector
        """
        # Placeholder: would call embedding model
        # return self.embedding_model.encode(text).tolist()
        return [0.0] * 1024


class OpenAIExtractor(ExtractionPipeline):
    """Extractor using OpenAI Structured Outputs"""

    def __init__(self, api_key: str, **kwargs):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
        except ImportError:
            raise ImportError("openai package not installed. Run: pip install openai")

        super().__init__(llm_client=client, **kwargs)

    def _extract_with_llm(self, **kwargs) -> Dict[str, Any]:
        """Override to use OpenAI Structured Outputs"""
        # Load schema
        from schema.validation import load_schema
        schema = load_schema()

        user_prompt = self.user_prompt_template.format(
            pool_id=kwargs['pool_id'],
            lang=kwargs['lang'],
            narrative=kwargs['narrative'],
            transcript=kwargs['transcript']
        )

        try:
            response = self.llm_client.chat.completions.create(
                model="gpt-4o-2024-08-06",
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "FactSet",
                        "schema": schema,
                        "strict": True
                    }
                },
                temperature=0.1
            )

            factset = json.loads(response.choices[0].message.content)
            return factset

        except Exception as e:
            print(f"OpenAI extraction error: {e}")
            return {"facts": [], "dropped_spans": []}


class ClaudeExtractor(ExtractionPipeline):
    """Extractor using Claude tool-use"""

    def __init__(self, api_key: str, **kwargs):
        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=api_key)
        except ImportError:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")

        super().__init__(llm_client=client, **kwargs)

        # Load Claude tool definition
        tool_path = Path(__file__).parent.parent / "prompts" / "claude_tool.json"
        with open(tool_path, 'r') as f:
            self.claude_tool = json.load(f)

    def _extract_with_llm(self, **kwargs) -> Dict[str, Any]:
        """Override to use Claude tool-use"""
        user_prompt = self.user_prompt_template.format(
            pool_id=kwargs['pool_id'],
            lang=kwargs['lang'],
            narrative=kwargs['narrative'],
            transcript=kwargs['transcript']
        )

        try:
            response = self.llm_client.messages.create(
                model="claude-3-5-sonnet-20250101",
                system=self.system_prompt,
                tools=[self.claude_tool],
                tool_choice={"type": "tool", "name": "emit_facts"},
                max_tokens=4096,
                messages=[{"role": "user", "content": user_prompt}]
            )

            # Extract tool use content
            for block in response.content:
                if block.type == "tool_use" and block.name == "emit_facts":
                    return block.input

            return {"facts": [], "dropped_spans": []}

        except Exception as e:
            print(f"Claude extraction error: {e}")
            return {"facts": [], "dropped_spans": []}


__all__ = [
    'ExtractionPipeline',
    'OpenAIExtractor',
    'ClaudeExtractor',
]
