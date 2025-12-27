# Scraped Data Quality Validator

A comprehensive data quality validation system for web-scraped data that goes beyond structural validation to catch semantic, domain-specific, and cross-field issues that existing tools miss.

---

## The Problem

Web scrapers fail silently. A site changes layout, you get soft-blocked, or data drifts — but HTTP returns 200 and your pipeline looks "fine." Bad data reaches downstream systems.

Existing tools like **Spidermon** catch structural issues but miss:
- Semantically invalid data (CAPTCHA messages in description fields)
- Domain-implausible values (50,000GB RAM for a laptop)
- Cross-field inconsistencies (in_stock: true but stock_count: 0)
- World knowledge violations (Pride and Prejudice by "Charles Dickens")

**Value Proposition:**
> "Spidermon tells you your scrape ran. This tells you your data is actually right."

---

## Data Quality Framework

This project implements a comprehensive taxonomy for classifying data quality issues, designed to be domain-agnostic but optimised for structured data extraction.

### Framework Dimensions

The framework classifies every issue across four dimensions:

| Dimension | Question | Options |
|-----------|----------|---------|
| **Level** | Where does the issue exist? | Field, Row, Batch, Cross-Batch |
| **Method** | How do you detect it? | Schema, Domain Rules, Statistical, Pattern, Semantic |
| **Category** | What kind of problem is it? | 7 categories (see below) |
| **Severity** | How bad is it? | Error, Warning, Info |

### Issue Categories

#### 1. Structural
**Wrong shape** — Issues detectable from schema alone, no domain knowledge needed.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `MISSING_REQUIRED` | Required field is null | `price: null` |
| `TYPE_MISMATCH` | Value is wrong type | `pages: "five hundred"` |
| `FORMAT_INVALID` | Value doesn't match pattern | `isbn: "ISBN-INVALID"` |
| `LENGTH_VIOLATION` | Value too long/short | `title: ""` |
| `ENUM_VIOLATION` | Value not in allowed set | `currency: "POUNDS"` |

#### 2. Domain
**Wrong value for context** — Requires domain knowledge but no historical data.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `OUT_OF_RANGE` | Value outside valid bounds | `year: 2089` |
| `IMPLAUSIBLE_VALUE` | Technically valid but unrealistic | `ram_gb: 50000` |
| `CATEGORY_MISMATCH` | Doesn't fit category context | `price: 5.99` for laptop |
| `CROSS_FIELD_VIOLATION` | Multi-field rule broken | `original_price < price` |
| `CONDITIONAL_MISSING` | Field required given other values | Laptop missing `ram_gb` |
| `LOGICAL_CONTRADICTION` | Fields contradict each other | `in_stock: true`, `stock_count: 0` |

#### 3. Statistical
**Wrong compared to history** — Requires historical baseline for comparison.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `VOLUME_ANOMALY` | Row count significantly different | Count dropped 30% |
| `COMPLETENESS_ANOMALY` | Null rate spiked | Nulls went 1% → 15% |
| `DISTRIBUTION_SHIFT` | Mean/median shifted | Average price halved |
| `CARDINALITY_ANOMALY` | Unique count changed | Brand diversity collapsed |
| `OUTLIER` | Individual value is outlier | Price 10x above mean |
| `VARIANCE_ANOMALY` | Spread changed | All prices suddenly identical |

#### 4. Semantic
**Wrong meaning** — Requires understanding content, may need LLM.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `PLACEHOLDER_CONTENT` | Lorem ipsum, TBD, etc. | `"Lorem ipsum dolor..."` |
| `SCRAPE_ARTIFACT` | CAPTCHA, bot detection | `"Please verify you are human"` |
| `HTML_CONTAMINATION` | HTML/JS in text | `<div class='product'>...` |
| `ERROR_MESSAGE` | Stack traces, errors | `"undefined is not a function"` |
| `ENCODING_GARBAGE` | Mojibake, wrong encoding | `"Ã©"` instead of `"é"` |
| `LANGUAGE_MISMATCH` | Wrong language | English expected, got Chinese |
| `TRUNCATION` | Cut off mid-sentence | Description ends with `"..."` |
| `CONTENT_MISMATCH` | Doesn't match related fields | Description doesn't match title |
| `FACTUAL_ERROR` | Verifiably incorrect | Wrong author for known book |

#### 5. Referential
**Wrong relationships** — Issues with data relationships and uniqueness.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `DUPLICATE_KEY` | Same ID appears twice | Duplicate ISBN |
| `ORPHAN_REFERENCE` | References non-existent entity | Invalid category ID |
| `CROSS_SOURCE_MISMATCH` | Differs from external source | Price differs from API |

#### 6. Temporal
**Wrong time** — Issues related to timestamps and freshness.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `STALE_DATA` | Data too old | `scraped_at` is 30 days ago |
| `FUTURE_TIMESTAMP` | Timestamp in future | `scraped_at` is tomorrow |
| `SEQUENCE_VIOLATION` | Out of expected order | Non-monotonic timestamps |

#### 7. Drift
**Wrong compared to before** — Content or structure changed over time.

| Issue Type | Description | Example |
|------------|-------------|---------|
| `EMBEDDING_DRIFT` | Text semantically different | Description style changed |
| `SCHEMA_DRIFT` | Fields appeared/disappeared | New field in data |
| `VALUE_DRIFT` | Distributions shifted | Genre mix changed |

### Severity Levels

| Severity | Meaning | Action |
|----------|---------|--------|
| **ERROR** | Definitely wrong | Block/reject, fail validation |
| **WARNING** | Probably wrong | Flag for human review |
| **INFO** | Unusual but possibly valid | Log only |

### Detection Method × Category Matrix

| Category | Schema | Domain Rules | Statistical | Pattern | Semantic/LLM |
|----------|--------|--------------|-------------|---------|--------------|
| Structural | ✅ | | | | |
| Domain | | ✅ | | | |
| Statistical | | | ✅ | | |
| Semantic | | | | ✅ | ✅ |
| Referential | ✅ | ✅ | | | |
| Temporal | | ✅ | ✅ | | |
| Drift | ✅ | | ✅ | | |

---

## Architecture: Three Pillars

Based on Monte Carlo's production data quality framework — three independent signals, any of which can catch issues alone.

```
┌─────────────────────────────────────────────────────────────┐
│                    INCOMING BATCH                           │
└─────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────┐   ┌─────────────────┐   ┌─────────────────┐
│    RULES      │   │    BEHAVIOR     │   │    REALITY      │
│               │   │                 │   │                 │
│ Hard domain   │   │ Stats vs        │   │ LLM semantic    │
│ constraints   │   │ historical      │   │ validation on   │
│               │   │ baseline        │   │ sample          │
│               │   │                 │   │                 │
│ No history    │   │ Needs history   │   │ No history      │
│ needed        │   │                 │   │ needed          │
└───────────────┘   └─────────────────┘   └─────────────────┘
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ ANOMALY REPORT  │
                    └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ FEEDBACK LOOP   │
                    │ LLM findings →  │
                    │ new rules       │
                    └─────────────────┘
```

### Key Design Decisions

**LLM is NOT the validator.** LLM should:
1. Generate rules — Show it bad examples, it writes deterministic checks
2. Validate unstructured fields only — Descriptions, titles, free text
3. Bootstrap — First run, help identify what rules are needed

**Structured vs Unstructured Fields:**

| Field Type | Validation Method |
|------------|-------------------|
| Structured (price, year, rating) | Rules + stats — 100% deterministic |
| Unstructured (description, title) | Embeddings for drift + LLM on sample |

**Cost-Aware Cascading:** Most data is fine. Expensive checks only touch suspicious data.

| Layer | Scope | Cost |
|-------|-------|------|
| Domain rules | All rows | Free |
| Batch stats | All rows (aggregated) | Free |
| Filtering | All rows (query) | Free |
| Embeddings | Sample (~500) | Free (local) |
| LLM | Flagged + random sample | Free (local) or pennies (API) |

---

## Comparison: Spidermon vs This Project

| Capability | Spidermon | This Project |
|------------|-----------|--------------|
| Missing required fields | ✅ | ✅ |
| Wrong data types | ✅ | ✅ |
| Invalid formats | ✅ | ✅ |
| Out of range (schema) | ✅ | ✅ |
| Invalid enum values | ✅ | ✅ |
| Batch volume drops | ✅ | ✅ |
| **Domain plausibility** | ❌ | ✅ |
| **Semantic text checks** | ❌ | ✅ |
| **Cross-field rules** | ⚠️ Custom | ✅ Built-in |
| **World knowledge** | ❌ | ✅ (LLM) |
| **Embedding drift** | ❌ | ✅ |

---

## Test Domains

### Books
- Fields: title, author, price, year_published, isbn, pages, genre, rating, description
- Validates: publishing dates, price ranges, ISBN formats, author/title consistency

### E-Commerce Products
- Fields: sku, title, brand, price, ram_gb, storage_gb, category, description
- Validates: spec plausibility, price/category alignment, duplicate SKUs, scrape failures

---

## Tech Stack

| Component | Library | Local? |
|-----------|---------|--------|
| Statistical checks | pandas, numpy | ✅ |
| Schema validation | Custom + JSON Schema | ✅ |
| Embeddings | sentence-transformers | ✅ |
| Local LLM | Ollama + Llama 3.1 | ✅ |
| API LLM (optional) | anthropic / openai | ❌ |
| Drift detection | evidently | ✅ |

---

## Project Structure

```
/data-quality-validator
├── README.md
├── schemas/
│   ├── books/
│   │   ├── schema.json          # Field definitions & constraints
│   │   └── rules.py             # Domain-specific validation rules
│   └── ecommerce_product/
│       ├── schema.json
│       └── rules.py
├── validators/
│   ├── rules.py                 # L0: Domain constraint validation
│   ├── stats.py                 # L1: Batch statistics
│   ├── filters.py               # L2: Row-level filtering
│   ├── embeddings.py            # L3: Drift detection
│   └── semantic.py              # L4: LLM + pattern detection
├── core/
│   ├── taxonomy.py              # Issue classification framework
│   ├── pipeline.py              # Main orchestration
│   └── report.py                # Output formatting
├── test_data/
│   ├── books_dirty.json         # 20 rows with known issues
│   └── ecommerce_dirty.json     # 20 rows with known issues
└── examples/
    └── run_validation.py        # Example usage
```

---

## Usage

```python
from core.pipeline import ValidationPipeline
from core.report import generate_text_report

# Initialize with schema
pipeline = ValidationPipeline("schemas/ecommerce_product/schema.json")

# Run validation
results = pipeline.validate_batch("test_data/ecommerce_dirty.json")

# Generate report
report = generate_text_report(results, "ecommerce_product")
print(report)
```

---

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/data-quality-validator.git
cd data-quality-validator

# Install dependencies
pip install -r requirements.txt

# Optional: Install sentence-transformers for embedding drift detection
pip install sentence-transformers

# Optional: Install ollama for local LLM semantic validation
# See: https://ollama.ai
```

---

## License

MIT

---

