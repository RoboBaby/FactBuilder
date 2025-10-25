"""
SQLAlchemy models for the FactBuilder database.
Matches the schema defined in schema.sql
"""

from datetime import datetime, date
from typing import Optional, Dict, Any, List

from sqlalchemy import (
    Column, Integer, BigInteger, String, Text, Float, Boolean, DateTime, Date,
    ForeignKey, CheckConstraint, Index, ARRAY
)
from sqlalchemy.dialects.postgresql import JSONB, BYTEA
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

try:
    from pgvector.sqlalchemy import Vector
    HAS_PGVECTOR = True
except ImportError:
    # Fallback if pgvector not installed
    Vector = None
    HAS_PGVECTOR = False

Base = declarative_base()


class Creator(Base):
    __tablename__ = 'creators'

    creator_id = Column(BigInteger, primary_key=True, autoincrement=True)
    handle = Column(Text, unique=True, nullable=False)
    platform = Column(Text, nullable=False)
    lang = Column(Text)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    # Relationships
    sources = relationship("Source", back_populates="creator")
    facts = relationship("Fact", back_populates="creator")
    metrics = relationship("CreatorMetricDaily", back_populates="creator")

    def __repr__(self):
        return f"<Creator(id={self.creator_id}, handle='{self.handle}', platform='{self.platform}')>"


class Source(Base):
    __tablename__ = 'sources'

    source_id = Column(BigInteger, primary_key=True, autoincrement=True)
    creator_id = Column(BigInteger, ForeignKey('creators.creator_id', ondelete='SET NULL'))
    pool_id = Column(Integer, nullable=False)
    url = Column(Text)
    published_at = Column(DateTime(timezone=True))
    duration_s = Column(Integer)
    lang = Column(Text, nullable=False)
    narrative = Column(Text)
    transcript = Column(Text)
    metadata = Column(JSONB, default={})
    processed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=func.now())

    # Relationships
    creator = relationship("Creator", back_populates="sources")
    facts = relationship("Fact", back_populates="source")

    def __repr__(self):
        return f"<Source(id={self.source_id}, pool={self.pool_id}, creator_id={self.creator_id})>"


class Entity(Base):
    __tablename__ = 'entities'

    entity_id = Column(BigInteger, primary_key=True, autoincrement=True)
    canonical_name = Column(Text, nullable=False)
    kb_id = Column(Text)
    type = Column(Text, nullable=False)
    aliases = Column(ARRAY(Text), default=[])
    metadata = Column(JSONB, default={})
    created_at = Column(DateTime(timezone=True), default=func.now())

    def __repr__(self):
        return f"<Entity(id={self.entity_id}, name='{self.canonical_name}', type='{self.type}')>"


class Fact(Base):
    __tablename__ = 'facts'

    fact_id = Column(BigInteger, primary_key=True, autoincrement=True)
    source_id = Column(BigInteger, ForeignKey('sources.source_id', ondelete='CASCADE'))
    creator_id = Column(BigInteger, ForeignKey('creators.creator_id', ondelete='SET NULL'))
    pool_id = Column(Integer, nullable=False)

    # Core fact structure
    class_ = Column('class', Text, nullable=False)
    predicate = Column(Text, nullable=False)

    # Subject and object
    subject_text = Column(Text, nullable=False)
    subject_type = Column(Text, nullable=False)
    subject_entity_id = Column(BigInteger, ForeignKey('entities.entity_id', ondelete='SET NULL'))

    object_text = Column(Text)
    object_type = Column(Text)
    object_entity_id = Column(BigInteger, ForeignKey('entities.entity_id', ondelete='SET NULL'))

    # Qualifiers and evidence
    qualifiers = Column(JSONB, default={})
    evidence = Column(JSONB, nullable=False)
    confidence = Column(Float)

    # Deduplication
    canonical_str = Column(Text, nullable=False)
    support_count = Column(Integer, default=1)

    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    # Relationships
    source = relationship("Source", back_populates="facts")
    creator = relationship("Creator", back_populates="facts")
    fingerprint = relationship("FactFingerprint", back_populates="fact", uselist=False)
    scores = relationship("FactScore", back_populates="fact", uselist=False)

    # Links
    links_a = relationship(
        "FactLink",
        foreign_keys="[FactLink.fact_id_a]",
        back_populates="fact_a"
    )
    links_b = relationship(
        "FactLink",
        foreign_keys="[FactLink.fact_id_b]",
        back_populates="fact_b"
    )

    __table_args__ = (
        CheckConstraint(
            class_.in_(['definition', 'constraint', 'mechanism', 'procedure', 'measurement', 'exception']),
            name='facts_class_check'
        ),
        CheckConstraint(
            predicate.in_([
                'is_a', 'aka', 'part_of', 'requires',
                'must', 'should', 'avoid', 'contraindicated_for',
                'causes', 'prevents', 'increases', 'reduces', 'works_by',
                'has_step', 'precondition', 'postcondition',
                'has_value', 'has_range', 'angle', 'time', 'temperature', 'reps', 'ratio',
                'warning', 'failure_mode'
            ]),
            name='facts_predicate_check'
        ),
        CheckConstraint('confidence >= 0 AND confidence <= 1', name='facts_confidence_check'),
        CheckConstraint('support_count >= 1', name='facts_support_count_check'),
    )

    def __repr__(self):
        return f"<Fact(id={self.fact_id}, predicate='{self.predicate}', subject='{self.subject_text[:30]}...')>"


class FactFingerprint(Base):
    __tablename__ = 'fact_fingerprints'

    fact_id = Column(BigInteger, ForeignKey('facts.fact_id', ondelete='CASCADE'), primary_key=True)
    simhash = Column(BigInteger, nullable=False)
    minhash = Column(BYTEA)
    embed_vector = Column(Vector(1024) if HAS_PGVECTOR else Text)
    created_at = Column(DateTime(timezone=True), default=func.now())

    # Relationship
    fact = relationship("Fact", back_populates="fingerprint")

    def __repr__(self):
        return f"<FactFingerprint(fact_id={self.fact_id}, simhash={self.simhash})>"


class FactLink(Base):
    __tablename__ = 'fact_links'

    fact_id_a = Column(BigInteger, ForeignKey('facts.fact_id', ondelete='CASCADE'), primary_key=True)
    fact_id_b = Column(BigInteger, ForeignKey('facts.fact_id', ondelete='CASCADE'), primary_key=True)
    relation = Column(Text, nullable=False)
    score = Column(Float)
    created_at = Column(DateTime(timezone=True), default=func.now())

    # Relationships
    fact_a = relationship("Fact", foreign_keys=[fact_id_a], back_populates="links_a")
    fact_b = relationship("Fact", foreign_keys=[fact_id_b], back_populates="links_b")

    __table_args__ = (
        CheckConstraint(
            relation.in_(['near_variant', 'contradicts', 'supports']),
            name='fact_links_relation_check'
        ),
        CheckConstraint('score >= 0 AND score <= 1', name='fact_links_score_check'),
    )

    def __repr__(self):
        return f"<FactLink({self.fact_id_a} --{self.relation}--> {self.fact_id_b})>"


class FactScore(Base):
    __tablename__ = 'fact_scores'

    fact_id = Column(BigInteger, ForeignKey('facts.fact_id', ondelete='CASCADE'), primary_key=True)
    rarity = Column(Float, nullable=False)
    specificity = Column(Float, nullable=False)
    support_w = Column(Float, nullable=False)
    trust = Column(Float, nullable=False)
    ivs = Column(Float, nullable=False)
    computed_at = Column(DateTime(timezone=True), default=func.now())

    # Relationship
    fact = relationship("Fact", back_populates="scores")

    def __repr__(self):
        return f"<FactScore(fact_id={self.fact_id}, ivs={self.ivs:.3f})>"


class CreatorMetricDaily(Base):
    __tablename__ = 'creator_metrics_daily'

    creator_id = Column(BigInteger, ForeignKey('creators.creator_id', ondelete='CASCADE'), primary_key=True)
    date = Column(Date, nullable=False, primary_key=True)
    pool_id = Column(Integer, primary_key=True)

    # Metrics
    ufr = Column(Float)
    rw_ufr = Column(Float)
    depth = Column(Float)
    facts_count = Column(Integer, default=0)
    avg_ivs = Column(Float)

    created_at = Column(DateTime(timezone=True), default=func.now())

    # Relationship
    creator = relationship("Creator", back_populates="metrics")

    def __repr__(self):
        return f"<CreatorMetric(creator_id={self.creator_id}, date={self.date}, depth={self.depth})>"


class PoolConfig(Base):
    __tablename__ = 'pool_configs'

    pool_id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)
    description = Column(Text)
    domain_qualifiers = Column(JSONB, default={})
    salience_patterns = Column(JSONB, default={})
    entity_whitelist = Column(ARRAY(Text), default=[])
    price_allowed = Column(Boolean, default=False)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<PoolConfig(id={self.pool_id}, name='{self.name}')>"


class FactDF(Base):
    """Fact document frequencies for IDF calculation"""
    __tablename__ = 'fact_df'

    canonical_str = Column(Text, primary_key=True)
    pool_id = Column(Integer, nullable=False)
    df_count = Column(Integer, default=1)
    total_occurrences = Column(Integer, default=1)
    last_seen = Column(DateTime(timezone=True), default=func.now())

    def __repr__(self):
        return f"<FactDF(pool={self.pool_id}, df={self.df_count}, total={self.total_occurrences})>"


__all__ = [
    'Base',
    'Creator',
    'Source',
    'Entity',
    'Fact',
    'FactFingerprint',
    'FactLink',
    'FactScore',
    'CreatorMetricDaily',
    'PoolConfig',
    'FactDF',
]
