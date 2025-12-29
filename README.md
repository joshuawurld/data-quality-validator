# 🛡️ Data Quality Validator
**8-layer validation pipeline with AI-powered fact-checking and conversational issue analysis.**

Catch silent scraping failures before they reach production. From schema rules to LLM factual verification—then chat with your results to understand what went wrong and why.

---

## The Problem

Web scrapers fail silently. A site changes layout, you get soft-blocked, or data drifts—but HTTP returns 200 and your pipeline looks "fine." Issues aren't always easy to spot with traditional data quality checks, especially when you're pulling data in batches. Without a statistical layer to probe for changes between batches, things get harder to track. More errors slip through undetected.

Then there's the challenge of actually *interacting* with your issues. Most tools give you a report and leave you to figure it out. With powerful AI tools now available, wouldn't it be useful to just *ask* what's wrong with your data?

Existing tools like **[Spidermon](https://github.com/scrapinghub/spidermon)** are excellent for what they do—monitoring spider execution *during* the scrape, validating items against schemas, tracking field coverage, and alerting when things go wrong. If you need solid structural validation integrated with Scrapy, it's a great choice.

This project takes a different approach: **post-scrape validation**. Feed it any JSON/CSV data (however you collected it) and it runs 8 layers of checks independently.

Statistical rigor across batches, semantic pattern detection, LLM-powered fact-checking, and the ability to *talk to your data* in natural language—that's where this project comes in.

**This validator catches:**
- 🤖 **CAPTCHA text** sitting in your description fields
- 📊 **Impossible values** (50,000GB RAM, books with 2 pages)
- 🔗 **Cross-field contradictions** (`in_stock: true` but `price: null`)
- 📚 **Factual errors** ("Pride and Prejudice by Charles Dickens")

From schema violations to LLM-verified facts, with an AI agent (local or API) you can chat with to explore issues, get examples, and understand root causes. I'm continuing to refine it—making it more general, more robust across different domains.

Below is the framework I developed:

---

## Data Quality Framework

This project implements a comprehensive taxonomy for classifying data quality issues, designed to be domain-agnostic but optimised for structured data extraction.

### Framework Dimensions

The framework classifies every issue across four dimensions, mapping well onto standard DAMA data quality dimensions with extensions for unstructured and scraped data:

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
| **Interactive issue analysis** | ❌ | ✅ (Agent Chat) |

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
| Local LLM | Ollama (Llama 3.1, etc.) | ✅ |
| API LLM | OpenRouter (Claude, GPT-4, etc.) | ❌ |
| Agent Chat | Function-calling LLM + 7 tools | ✅/❌ |
| Drift detection | evidently | ✅ |

---

## Project Structure

```
/data-quality-validator
├── cli.py                       # Main CLI interface
├── schemas/
│   ├── books/schema.json        # Field definitions & constraints
│   └── ecommerce_product/schema.json
├── validators/
│   ├── rules.py                 # L0-L1: Schema + domain rules
│   ├── stats.py                 # L2: Batch statistics
│   ├── filters.py               # L3: Row-level filtering
│   ├── embeddings.py            # L5, L7: Drift + similarity
│   └── semantic.py              # L6, L8: Patterns + LLM
├── agents/
│   ├── tools.py                 # 7 analysis tools for chat
│   └── chat.py                  # Agent loop + OpenRouter/Ollama
├── core/
│   ├── taxonomy.py              # Issue classification framework
│   └── pipeline.py              # Main orchestration (L0-L8)
└── test_data/
    └── books_dirty.json         # 20 rows with known issues
```

---

## Usage

```bash
# Basic validation (L0-L6)
python cli.py validate schemas/books/schema.json test_data/books_dirty.json -v

# With ML layers (L0-L7: adds embedding similarity)
python cli.py validate schemas/books/schema.json test_data/books_dirty.json -v --ml

# With LLM validation (L0-L8: adds factual checking)
python cli.py validate schemas/books/schema.json test_data/books_dirty.json -v --llm

# Specify LLM provider and model
python cli.py validate schemas/books/schema.json test_data/books_dirty.json --llm --llm-provider openrouter --llm-model anthropic/claude-3.5-sonnet
```

After validation, you'll be prompted to chat with results:
```
💬 Would you like to chat about these results? [y/N]: y

You: What are the most common issues?
Assistant: Based on the validation results, the top issues are...
```

---

## Installation

```bash
git clone https://github.com/joshuawurld/data-quality-validator.git
cd data-quality-validator

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### LLM Setup (for L8 + Agent Chat)

**Option A: Local (Ollama)**
```bash
# Install Ollama: https://ollama.ai
ollama pull llama3.1:8b
```

**Option B: API (OpenRouter)**
```bash
# Copy and edit .env
cp .env.example .env
```

```env
# .env
OPENROUTER_API_KEY=sk-or-v1-your-key-here
LLM_MODEL=meta-llama/llama-3.1-8b-instruct    # For L8 validation
CHAT_MODEL=anthropic/claude-3.5-sonnet         # For Agent Chat (optional)
LLM_PROVIDER=openrouter
```

---

## License

MIT

---

