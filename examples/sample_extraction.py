"""
Sample extraction example - demonstrates the complete FactBuilder pipeline.

This example shows how to:
1. Load a pool configuration
2. Initialize the extractor
3. Extract facts from video content
4. Inspect results and metrics
"""

import json
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from workers.extractor import OpenAIExtractor, ClaudeExtractor
from schema.validation import validate_factset


def load_pool_config(pool_name: str) -> dict:
    """Load pool configuration"""
    config_path = Path(__file__).parent.parent / "plugins" / f"{pool_name}.json"
    with open(config_path) as f:
        return json.load(f)


def example_fitness_extraction():
    """Example: Extract facts from fitness content"""
    print("=" * 80)
    print("EXAMPLE: Fitness Content Extraction")
    print("=" * 80)

    # Load fitness pool configuration
    fitness_config = load_pool_config("fitness")
    print(f"\n✓ Loaded pool config: {fitness_config['name']}")

    # Sample content
    narrative = """
    The instructor demonstrates proper squat form with emphasis on knee alignment.
    The camera shows a close-up of the knee joint at 90 degrees angle.
    Text overlay shows "3 sets × 10 reps" for the workout protocol.
    """

    transcript = """
    Hey everyone, welcome back to the channel! Don't forget to subscribe and hit that bell!

    Today we're going to focus on squat technique. This is super important because
    proper form prevents knee injuries and maximizes muscle activation.

    You must keep your knees aligned over your toes. This causes better stability
    and reduces stress on the knee joint. The ideal knee angle at the bottom is 90 degrees.

    For beginners, I recommend starting with 3 sets of 10 reps with bodyweight only.
    As you progress, you can add load - maybe 20 to 30 kg to start.

    One thing you should avoid is letting your knees cave inward. This increases injury risk.

    Check out my supplement guide - link in the bio! Use code SQUAT20 for 20% off.
    """

    # NOTE: This is a demonstration. In production, you would use:
    # extractor = OpenAIExtractor(api_key="your-key", pool_config=fitness_config)
    # OR
    # extractor = ClaudeExtractor(api_key="your-key", pool_config=fitness_config)

    print("\n✓ Sample narrative and transcript loaded")
    print(f"  - Narrative length: {len(narrative)} chars")
    print(f"  - Transcript length: {len(transcript)} chars")

    # Demonstrate salience gate
    from workers.salience_gate import SalienceGate

    gate = SalienceGate(pool_config=fitness_config)
    filtered_narrative, filtered_transcript, dropped_spans = gate.filter_combined(
        narrative, transcript
    )

    print(f"\n✓ Salience gate applied")
    print(f"  - Dropped {len(dropped_spans)} spans:")
    for span in dropped_spans[:3]:  # Show first 3
        print(f"    • [{span['reason']}] {span['span'][:60]}...")

    print(f"\n  - Kept narrative: {len(filtered_narrative)} chars")
    print(f"  - Kept transcript: {len(filtered_transcript)} chars")

    # Show what would be extracted (mock facts)
    print("\n✓ Expected facts (example - would come from LLM):")

    sample_facts = [
        {
            "class": "constraint",
            "predicate": "must",
            "subject_text": "squat form",
            "subject_type": "technique",
            "object_text": "keep knees aligned over toes",
            "object_type": "other",
            "qualifiers": {"side": "both"},
            "evidence": {"span": "You must keep your knees aligned over your toes."},
            "confidence": 0.95
        },
        {
            "class": "mechanism",
            "predicate": "causes",
            "subject_text": "knee alignment",
            "subject_type": "technique",
            "object_text": "better stability",
            "object_type": "benefit",
            "qualifiers": {},
            "evidence": {"span": "This causes better stability"},
            "confidence": 0.92
        },
        {
            "class": "measurement",
            "predicate": "angle",
            "subject_text": "knee",
            "subject_type": "joint",
            "object_text": "",
            "object_type": "none",
            "qualifiers": {"angle_deg": 90, "side": "both", "plane": "sagittal"},
            "evidence": {"span": "The ideal knee angle at the bottom is 90 degrees."},
            "confidence": 0.98
        },
        {
            "class": "measurement",
            "predicate": "reps",
            "subject_text": "squat workout",
            "subject_type": "exercise",
            "object_text": "",
            "object_type": "none",
            "qualifiers": {"reps": 10, "sets": 3, "audience": "beginner"},
            "evidence": {"span": "3 sets of 10 reps with bodyweight"},
            "confidence": 0.99
        },
        {
            "class": "constraint",
            "predicate": "avoid",
            "subject_text": "squat technique",
            "subject_type": "technique",
            "object_text": "knees caving inward",
            "object_type": "other",
            "qualifiers": {},
            "evidence": {"span": "One thing you should avoid is letting your knees cave inward."},
            "confidence": 0.93
        },
    ]

    for i, fact in enumerate(sample_facts, 1):
        print(f"\n  Fact {i}:")
        print(f"    Class: {fact['class']}")
        print(f"    Predicate: {fact['predicate']}")
        print(f"    Subject: {fact['subject_text']} ({fact['subject_type']})")
        if fact['object_text']:
            print(f"    Object: {fact['object_text']}")
        if fact['qualifiers']:
            print(f"    Qualifiers: {fact['qualifiers']}")
        print(f"    Evidence: \"{fact['evidence']['span'][:60]}...\"")

    # Demonstrate canonicalization
    from workers.canonicalize import canonicalize_fact

    print("\n✓ Canonicalization:")
    canonical = canonicalize_fact(sample_facts[2])  # The angle fact
    print(f"  - Original angle: 90°")
    print(f"  - Canonical angle: {canonical.fact['qualifiers']['angle_deg']}°")
    print(f"  - Canonical string: {canonical.canonical_str[:80]}...")

    # Demonstrate IVS scoring
    from workers.score import compute_fact_ivs

    print("\n✓ IVS Scoring:")
    pool_stats = {"n_creators": 100, "df_fact": 5}
    for fact in sample_facts[:3]:
        ivs = compute_fact_ivs(fact, pool_stats, support_count=1)
        print(f"  - {fact['predicate']}: IVS={ivs.ivs:.3f} "
              f"(rarity={ivs.rarity:.2f}, specificity={ivs.specificity:.2f})")

    print("\n" + "=" * 80)
    print("✓ Example complete! In production, use OpenAIExtractor or ClaudeExtractor.")
    print("=" * 80)


def example_cooking_extraction():
    """Example: Extract facts from cooking content"""
    print("\n" + "=" * 80)
    print("EXAMPLE: Cooking Content Extraction")
    print("=" * 80)

    cooking_config = load_pool_config("cooking")
    print(f"\n✓ Loaded pool config: {cooking_config['name']}")

    transcript = """
    Today we're making the perfect steak. First, you need to bring it to room temperature.
    This takes about 30 minutes.

    Heat your pan to high heat. Once it's smoking hot, add the steak.

    For medium-rare, cook for 3 minutes on each side. The internal temperature
    should reach 55°C. If you prefer medium, go for 60°C.

    After cooking, let it rest for 5 minutes. This allows the juices to redistribute.

    Season with salt and pepper to taste. The ratio I use is about 3 parts salt to 1 part pepper.
    """

    print("\n✓ Sample transcript loaded")
    print(f"  - Length: {len(transcript)} chars")

    from workers.salience_gate import SalienceGate
    gate = SalienceGate(pool_config=cooking_config)

    result = gate.filter_text(transcript)
    print(f"\n✓ Salience gate: kept {len(result.kept_spans)} spans, dropped {len(result.dropped_spans)}")

    print("\n✓ Expected domain-specific qualifiers:")
    print("  - doneness: 'medium_rare'")
    print("  - internal_temp_c: 55")
    print("  - heat_level: 'high'")
    print("  - resting_time_min: 5")

    print("\n" + "=" * 80)


def main():
    """Run all examples"""
    print("\n╔══════════════════════════════════════════════════════════════════════════╗")
    print("║                   FactBuilder - Sample Extraction Examples               ║")
    print("╚══════════════════════════════════════════════════════════════════════════╝\n")

    example_fitness_extraction()
    example_cooking_extraction()

    print("\n📚 Next steps:")
    print("  1. Set up your .env file with API keys")
    print("  2. Initialize database with: psql -f database/schema.sql")
    print("  3. Use OpenAIExtractor or ClaudeExtractor with real API keys")
    print("  4. See README.md for full documentation")
    print()


if __name__ == "__main__":
    main()
