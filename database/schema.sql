-- FactBuilder Database Schema
-- Production-grade knowledge extraction system
-- Requires PostgreSQL 12+ with pgvector extension

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS pgvector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- For text similarity

-- ============================================================================
-- CREATORS
-- ============================================================================

CREATE TABLE creators (
  creator_id BIGSERIAL PRIMARY KEY,
  handle TEXT UNIQUE NOT NULL,
  platform TEXT NOT NULL,  -- e.g., 'youtube', 'tiktok', 'instagram'
  lang TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_creators_platform ON creators(platform);
CREATE INDEX idx_creators_lang ON creators(lang);
CREATE INDEX idx_creators_handle ON creators(handle);

-- ============================================================================
-- SOURCES
-- ============================================================================

CREATE TABLE sources (
  source_id BIGSERIAL PRIMARY KEY,
  creator_id BIGINT REFERENCES creators(creator_id) ON DELETE SET NULL,
  pool_id INT NOT NULL,
  url TEXT,
  published_at TIMESTAMPTZ,
  duration_s INT,
  lang TEXT NOT NULL,
  narrative TEXT,  -- Frame-aware description
  transcript TEXT,  -- Speech transcript
  metadata JSONB DEFAULT '{}',
  processed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_sources_creator ON sources(creator_id);
CREATE INDEX idx_sources_pool ON sources(pool_id);
CREATE INDEX idx_sources_lang ON sources(lang);
CREATE INDEX idx_sources_published ON sources(published_at DESC);
CREATE INDEX idx_sources_processed ON sources(processed_at);
CREATE INDEX idx_sources_pool_creator ON sources(pool_id, creator_id);

-- ============================================================================
-- ENTITIES (for entity linking)
-- ============================================================================

CREATE TABLE entities (
  entity_id BIGSERIAL PRIMARY KEY,
  canonical_name TEXT NOT NULL,
  kb_id TEXT,  -- External or internal knowledge base ID
  type TEXT NOT NULL,  -- EntityType enum value
  aliases TEXT[] DEFAULT '{}',
  metadata JSONB DEFAULT '{}',
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_entities_type ON entities(type);
CREATE INDEX idx_entities_kb_id ON entities(kb_id);
CREATE INDEX idx_entities_canonical_name ON entities(canonical_name);
CREATE INDEX idx_entities_aliases ON entities USING GIN(aliases);

-- ============================================================================
-- FACTS
-- ============================================================================

CREATE TABLE facts (
  fact_id BIGSERIAL PRIMARY KEY,
  source_id BIGINT REFERENCES sources(source_id) ON DELETE CASCADE,
  creator_id BIGINT REFERENCES creators(creator_id) ON DELETE SET NULL,
  pool_id INT NOT NULL,

  -- Core fact structure
  class TEXT NOT NULL CHECK (class IN (
    'definition', 'constraint', 'mechanism', 'procedure', 'measurement', 'exception'
  )),
  predicate TEXT NOT NULL CHECK (predicate IN (
    'is_a', 'aka', 'part_of', 'requires',
    'must', 'should', 'avoid', 'contraindicated_for',
    'causes', 'prevents', 'increases', 'reduces', 'works_by',
    'has_step', 'precondition', 'postcondition',
    'has_value', 'has_range', 'angle', 'time', 'temperature', 'reps', 'ratio',
    'warning', 'failure_mode'
  )),

  -- Subject and object
  subject_text TEXT NOT NULL,
  subject_type TEXT NOT NULL,
  subject_entity_id BIGINT REFERENCES entities(entity_id) ON DELETE SET NULL,

  object_text TEXT,
  object_type TEXT,
  object_entity_id BIGINT REFERENCES entities(entity_id) ON DELETE SET NULL,

  -- Qualifiers and evidence
  qualifiers JSONB DEFAULT '{}',
  evidence JSONB NOT NULL,  -- [{start_s, end_s, span, start_char, end_char}]
  confidence REAL CHECK (confidence >= 0 AND confidence <= 1),

  -- Deduplication
  canonical_str TEXT NOT NULL,  -- Normalized JSON string for deduplication
  support_count INT DEFAULT 1 CHECK (support_count >= 1),

  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for facts
CREATE INDEX idx_facts_source ON facts(source_id);
CREATE INDEX idx_facts_creator ON facts(creator_id);
CREATE INDEX idx_facts_pool ON facts(pool_id);
CREATE INDEX idx_facts_class ON facts(class);
CREATE INDEX idx_facts_predicate ON facts(predicate);
CREATE INDEX idx_facts_subject_type ON facts(subject_type);
CREATE INDEX idx_facts_object_type ON facts(object_type);
CREATE INDEX idx_facts_pool_creator ON facts(pool_id, creator_id);
CREATE INDEX idx_facts_pool_predicate ON facts(pool_id, predicate);
CREATE INDEX idx_facts_canonical_str ON facts(canonical_str);
CREATE INDEX idx_facts_support_count ON facts(support_count DESC);

-- GIN index for qualifiers JSONB
CREATE INDEX idx_facts_qualifiers ON facts USING GIN(qualifiers);

-- Text search indexes
CREATE INDEX idx_facts_subject_text ON facts USING GIN(subject_text gin_trgm_ops);
CREATE INDEX idx_facts_object_text ON facts USING GIN(object_text gin_trgm_ops);

-- ============================================================================
-- FACT FINGERPRINTS (for deduplication)
-- ============================================================================

CREATE TABLE fact_fingerprints (
  fact_id BIGINT PRIMARY KEY REFERENCES facts(fact_id) ON DELETE CASCADE,
  simhash BIGINT NOT NULL,  -- 64-bit simhash
  minhash BYTEA,  -- Binary representation of minhash signature
  embed_vector VECTOR(1024),  -- Embedding vector (adjust dimension as needed)
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for similarity search
CREATE INDEX idx_fingerprints_simhash ON fact_fingerprints(simhash);

-- Vector similarity index (using HNSW for approximate nearest neighbor)
-- Note: Adjust the distance metric as needed (L2, cosine, inner product)
CREATE INDEX idx_fingerprints_vector ON fact_fingerprints
  USING hnsw (embed_vector vector_cosine_ops);

-- ============================================================================
-- FACT LINKS (relationships between facts)
-- ============================================================================

CREATE TABLE fact_links (
  fact_id_a BIGINT REFERENCES facts(fact_id) ON DELETE CASCADE,
  fact_id_b BIGINT REFERENCES facts(fact_id) ON DELETE CASCADE,
  relation TEXT NOT NULL CHECK (relation IN ('near_variant', 'contradicts', 'supports')),
  score REAL CHECK (score >= 0 AND score <= 1),
  created_at TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY (fact_id_a, fact_id_b)
);

CREATE INDEX idx_fact_links_a ON fact_links(fact_id_a);
CREATE INDEX idx_fact_links_b ON fact_links(fact_id_b);
CREATE INDEX idx_fact_links_relation ON fact_links(relation);

-- ============================================================================
-- FACT SCORES (IVS and components)
-- ============================================================================

CREATE TABLE fact_scores (
  fact_id BIGINT PRIMARY KEY REFERENCES facts(fact_id) ON DELETE CASCADE,
  rarity REAL NOT NULL,  -- ln(1 + N_creators / (1 + df_fact))
  specificity REAL NOT NULL,  -- Computed from qualifiers/conditions
  support_w REAL NOT NULL,  -- min(1.0 + 0.1*(support_count-1), 1.2)
  trust REAL NOT NULL,  -- ASR confidence * narration quality
  ivs REAL NOT NULL,  -- rarity * specificity * support_w * trust
  computed_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_fact_scores_ivs ON fact_scores(ivs DESC);
CREATE INDEX idx_fact_scores_rarity ON fact_scores(rarity DESC);
CREATE INDEX idx_fact_scores_specificity ON fact_scores(specificity DESC);

-- ============================================================================
-- CREATOR METRICS (daily aggregates)
-- ============================================================================

CREATE TABLE creator_metrics_daily (
  creator_id BIGINT REFERENCES creators(creator_id) ON DELETE CASCADE,
  date DATE NOT NULL,
  pool_id INT,

  -- Metrics
  ufr REAL,  -- Unique Fact Rate (share of facts with df_fact==1)
  rw_ufr REAL,  -- Rarity-Weighted UFR
  depth REAL,  -- Creator depth score
  facts_count INT DEFAULT 0,
  avg_ivs REAL,

  created_at TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY (creator_id, date, pool_id)
);

CREATE INDEX idx_creator_metrics_date ON creator_metrics_daily(date DESC);
CREATE INDEX idx_creator_metrics_pool ON creator_metrics_daily(pool_id);
CREATE INDEX idx_creator_metrics_depth ON creator_metrics_daily(depth DESC NULLS LAST);
CREATE INDEX idx_creator_metrics_ufr ON creator_metrics_daily(ufr DESC NULLS LAST);

-- ============================================================================
-- POOL CONFIGURATIONS (per-pool settings)
-- ============================================================================

CREATE TABLE pool_configs (
  pool_id INT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT,
  domain_qualifiers JSONB DEFAULT '{}',  -- Per-pool qualifiers
  salience_patterns JSONB DEFAULT '{}',  -- Positive/negative patterns
  entity_whitelist TEXT[] DEFAULT '{}',  -- Whitelisted entity types
  price_allowed BOOLEAN DEFAULT FALSE,  -- Allow has_value with pricing
  active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- ============================================================================
-- FACT DOCUMENT FREQUENCIES (for IDF calculation)
-- ============================================================================

CREATE TABLE fact_df (
  canonical_str TEXT PRIMARY KEY,
  pool_id INT NOT NULL,
  df_count INT DEFAULT 1,  -- Number of distinct creators who mentioned this fact
  total_occurrences INT DEFAULT 1,  -- Total times this fact appeared
  last_seen TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_fact_df_pool ON fact_df(pool_id);
CREATE INDEX idx_fact_df_count ON fact_df(df_count);

-- ============================================================================
-- VIEWS
-- ============================================================================

-- View: Facts with enriched information
CREATE VIEW facts_enriched AS
SELECT
  f.fact_id,
  f.source_id,
  f.creator_id,
  c.handle AS creator_handle,
  c.platform AS creator_platform,
  f.pool_id,
  f.class,
  f.predicate,
  f.subject_text,
  f.subject_type,
  f.object_text,
  f.object_type,
  f.qualifiers,
  f.evidence,
  f.confidence,
  f.support_count,
  fs.ivs,
  fs.rarity,
  fs.specificity,
  f.created_at
FROM facts f
LEFT JOIN creators c ON f.creator_id = c.creator_id
LEFT JOIN fact_scores fs ON f.fact_id = fs.fact_id;

-- View: Creator statistics
CREATE VIEW creator_stats AS
SELECT
  c.creator_id,
  c.handle,
  c.platform,
  COUNT(DISTINCT f.fact_id) AS total_facts,
  COUNT(DISTINCT f.source_id) AS total_sources,
  AVG(fs.ivs) AS avg_ivs,
  MAX(cmd.depth) AS current_depth,
  MAX(cmd.ufr) AS current_ufr
FROM creators c
LEFT JOIN facts f ON c.creator_id = f.creator_id
LEFT JOIN fact_scores fs ON f.fact_id = fs.fact_id
LEFT JOIN LATERAL (
  SELECT depth, ufr
  FROM creator_metrics_daily
  WHERE creator_id = c.creator_id
  ORDER BY date DESC
  LIMIT 1
) cmd ON TRUE
GROUP BY c.creator_id, c.handle, c.platform;

-- ============================================================================
-- FUNCTIONS
-- ============================================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updated_at
CREATE TRIGGER update_creators_updated_at BEFORE UPDATE ON creators
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_facts_updated_at BEFORE UPDATE ON facts
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_pool_configs_updated_at BEFORE UPDATE ON pool_configs
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- INITIAL POOL CONFIGURATIONS
-- ============================================================================

INSERT INTO pool_configs (pool_id, name, description, price_allowed) VALUES
(1, 'fitness', 'Fitness, exercise, and mobility content', FALSE),
(2, 'cooking', 'Cooking, recipes, and culinary techniques', FALSE),
(3, 'diy', 'DIY, home improvement, and maker projects', FALSE),
(4, 'skincare', 'Skincare, beauty, and personal care', FALSE),
(5, 'programming', 'Programming, software development, and tech', FALSE)
ON CONFLICT (pool_id) DO NOTHING;

-- ============================================================================
-- COMMENTS
-- ============================================================================

COMMENT ON TABLE facts IS 'Core fact storage with 25 fixed predicates across 6 classes';
COMMENT ON TABLE fact_fingerprints IS 'Deduplication signatures: simhash, minhash, embeddings';
COMMENT ON TABLE fact_scores IS 'Information Value Score (IVS) and components';
COMMENT ON TABLE creator_metrics_daily IS 'Daily creator metrics: UFR, depth, quality';
COMMENT ON COLUMN facts.canonical_str IS 'Stable JSON serialization for deduplication';
COMMENT ON COLUMN facts.support_count IS 'Number of times this fact was seen (deduplicated)';
COMMENT ON COLUMN fact_scores.ivs IS 'rarity × specificity × support_w × trust';
