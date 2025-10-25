# Pool Plugin Configuration

This directory contains per-pool configuration files that extend the core fact extraction system with domain-specific knowledge.

## Purpose

Pool plugins allow you to:
- Define **domain-specific qualifiers** (e.g., `grip_width_cm` for fitness, `doneness` for cooking)
- Configure **salience patterns** (positive/negative regex patterns for filtering)
- Specify **entity type whitelists** (which entity types are expected in this pool)
- Set **price allowance** (whether `has_value` facts can contain pricing)
- Define **required qualifiers** for specific predicates

## Structure

Each plugin is a JSON file with the following schema:

```json
{
  "pool_id": 1,
  "name": "pool_name",
  "description": "Brief description",
  "domain_qualifiers": {
    "qualifier_name": {
      "type": "string|number|integer|boolean",
      "enum": ["optional", "enum", "values"],
      "description": "What this qualifier represents"
    }
  },
  "salience_patterns": {
    "positive": ["regex patterns that boost salience"],
    "negative": ["regex patterns that reduce salience"]
  },
  "entity_whitelist": ["allowed", "entity", "types"],
  "price_allowed": false,
  "required_qualifiers": {
    "predicate_name": ["required", "qualifier", "names"]
  }
}
```

## Available Pools

### 1. Fitness (`fitness.json`)
**Pool ID:** 1

**Domain Qualifiers:**
- `grip_width_cm`: Grip width for exercises
- `stance_width_cm`: Stance width for squats, deadlifts
- `tempo`: Exercise tempo notation (e.g., "3-1-2-0")
- `rom`: Range of motion (full, partial, 1/4, 1/2, 3/4)
- `intensity`: Intensity level (light, moderate, heavy, max)
- `muscle_group`: Primary muscle group targeted
- `mobility_plane`: Movement plane (flexion, extension, abduction, etc.)

**Focus Areas:**
- Exercise form and technique
- Muscle activation and alignment
- Mobility and flexibility
- Progressive overload and modifications

### 2. Cooking (`cooking.json`)
**Pool ID:** 2

**Domain Qualifiers:**
- `doneness`: Meat doneness level (rare, medium_rare, etc.)
- `internal_temp_c`: Internal temperature for doneness
- `grind_size`: Grind size for coffee, spices (fine, medium, coarse)
- `heat_level`: Cooking heat (low, medium, high)
- `texture`: Desired texture outcome
- `consistency`: Consistency of mixture/sauce
- `fermentation_time_h`: Fermentation time in hours
- `resting_time_min`: Resting time for dough, meat, etc.

**Focus Areas:**
- Cooking techniques and methods
- Temperature and timing precision
- Texture and consistency control
- Food safety and preparation

### 3. DIY (`diy.json`)
**Pool ID:** 3

**Domain Qualifiers:**
- `grit`: Sandpaper grit number
- `drill_speed_rpm`: Drill speed in RPM
- `torque_nm`: Torque setting in Newton-meters
- `blade_type`: Type of saw blade or cutting tool
- `finish_type`: Finish type for paint/stain
- `dry_time_h`: Drying time in hours
- `cure_time_h`: Curing time in hours
- `thickness_mm`: Material thickness
- `spacing_cm`: Spacing between elements

**Focus Areas:**
- Tool usage and techniques
- Measurement and precision
- Safety protocols
- Material properties and finishing

## Creating a New Pool Plugin

To add a new pool:

1. Create a new JSON file: `plugins/your_pool_name.json`

2. Define the basic structure:
```json
{
  "pool_id": 10,
  "name": "your_pool_name",
  "description": "What this pool covers",
  "domain_qualifiers": {},
  "salience_patterns": {
    "positive": [],
    "negative": []
  },
  "entity_whitelist": [],
  "price_allowed": false
}
```

3. Add domain-specific qualifiers that go into `qualifiers.domain_qualifiers` in facts

4. Configure salience patterns:
   - **Positive patterns**: Regex patterns for content you WANT to keep (causal, constraints, procedures)
   - **Negative patterns**: Regex patterns for content to DROP (pricing, promos, greetings)

5. Whitelist entity types relevant to your domain

6. Test with sample content from your pool

## Usage in Code

```python
import json
from pathlib import Path

# Load plugin
with open("plugins/fitness.json") as f:
    fitness_config = json.load(f)

# Pass to extraction pipeline
from workers.extractor import OpenAIExtractor

extractor = OpenAIExtractor(
    api_key="...",
    pool_config=fitness_config
)

# Extract facts with domain-specific qualifiers
results = extractor.extract_from_source(
    source_id="video_123",
    creator_id="trainer_456",
    pool_id=1,
    narrative="...",
    transcript="...",
    lang="en"
)
```

## Validation

Domain qualifiers are automatically validated against the schema:
- Type checking (string, number, integer, boolean)
- Enum validation (if specified)
- Required qualifier enforcement per predicate

## Best Practices

1. **Keep qualifiers focused**: Only add qualifiers that appear frequently and add value
2. **Use canonical units**: Always normalize to SI units in the core schema
3. **Test salience patterns**: Verify they catch the right content without false positives
4. **Document clearly**: Explain what each qualifier means and when to use it
5. **Start small**: Add 3-5 key qualifiers, expand based on usage patterns

## Integration with Database

Pool configurations are also stored in the `pool_configs` table:

```sql
INSERT INTO pool_configs (pool_id, name, description, domain_qualifiers, salience_patterns, price_allowed)
VALUES (1, 'fitness', 'Fitness and exercise content',
        '{"grip_width_cm": {"type": "number"}, ...}'::jsonb,
        '{"positive": [...], "negative": [...]}'::jsonb,
        false);
```

This allows runtime configuration updates without code changes.
