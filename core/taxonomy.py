# core/taxonomy.py
"""
Data Quality Issue Taxonomy

A comprehensive framework for classifying data quality issues in web-scraped data.
Designed to be domain-agnostic but optimised for structured data extraction.

Framework Dimensions:
1. Level - Where does the issue exist?
2. Method - How do you detect it?
3. Category - What kind of problem is it?
4. Severity - How bad is it?
"""
from dataclasses import dataclass, field as dataclass_field
from typing import Any, List, Optional
from enum import Enum


# =============================================================================
# DIMENSION 1: LEVEL - Where does the issue exist?
# =============================================================================

class IssueLevel(str, Enum):
    """The scope at which an issue is detected."""
    
    FIELD = "field"           # Single value in isolation
    ROW = "row"               # Multiple fields in one record
    BATCH = "batch"           # Aggregate across all records in one scrape
    CROSS_BATCH = "cross_batch"  # Comparison across multiple scrapes over time


# =============================================================================
# DIMENSION 2: METHOD - How do you detect it?
# =============================================================================

class DetectionMethod(str, Enum):
    """The technique required to detect the issue."""
    
    SCHEMA = "schema"         # Schema validation alone (types, required, formats)
    DOMAIN_RULE = "domain_rule"  # Domain-specific rules (ranges, plausibility)
    STATISTICAL = "statistical"  # Requires historical baseline for comparison
    PATTERN = "pattern"       # Regex/pattern matching for known bad patterns
    SEMANTIC = "semantic"     # Requires LLM/AI for meaning-based validation


# =============================================================================
# DIMENSION 3: CATEGORY - What kind of problem is it?
# =============================================================================

class IssueCategory(str, Enum):
    """The nature of the data quality problem."""
    
    STRUCTURAL = "structural"   # Wrong shape: nulls, types, formats
    DOMAIN = "domain"           # Wrong value for context: implausible, contradictory
    STATISTICAL = "statistical" # Wrong compared to history: anomalies, drift
    SEMANTIC = "semantic"       # Wrong meaning: garbage, placeholders, factual errors
    REFERENTIAL = "referential" # Wrong relationships: duplicates, orphans
    TEMPORAL = "temporal"       # Wrong time: stale, future, sequence issues
    DRIFT = "drift"             # Wrong compared to before: content/schema changed


# =============================================================================
# DIMENSION 4: SEVERITY - How bad is it?
# =============================================================================

class IssueSeverity(str, Enum):
    """The severity/actionability of the issue."""
    
    ERROR = "error"       # Definitely wrong, should fail validation
    WARNING = "warning"   # Probably wrong, needs human review
    INFO = "info"         # Unusual but possibly valid, log only


# =============================================================================
# ISSUE TYPES - Specific issue classifications within each category
# =============================================================================

class IssueType(str, Enum):
    """
    Specific issue types organised by category.
    Format: CATEGORY_SPECIFIC_ISSUE
    """
    
    # -------------------------------------------------------------------------
    # STRUCTURAL - Wrong shape
    # -------------------------------------------------------------------------
    MISSING_REQUIRED = "MISSING_REQUIRED"       # Required field is null/missing
    TYPE_MISMATCH = "TYPE_MISMATCH"             # Value is wrong type (string vs int)
    FORMAT_INVALID = "FORMAT_INVALID"           # Value doesn't match expected format (regex)
    LENGTH_VIOLATION = "LENGTH_VIOLATION"       # Value too long or too short
    ENUM_VIOLATION = "ENUM_VIOLATION"           # Value not in allowed set
    
    # -------------------------------------------------------------------------
    # DOMAIN - Wrong value for context
    # -------------------------------------------------------------------------
    OUT_OF_RANGE = "OUT_OF_RANGE"               # Value outside valid bounds
    IMPLAUSIBLE_VALUE = "IMPLAUSIBLE_VALUE"     # Value technically valid but unrealistic
    CATEGORY_MISMATCH = "CATEGORY_MISMATCH"     # Value doesn't fit its category context
    CROSS_FIELD_VIOLATION = "CROSS_FIELD_VIOLATION"  # Multi-field rule broken
    CONDITIONAL_MISSING = "CONDITIONAL_MISSING" # Field required given other field values
    LOGICAL_CONTRADICTION = "LOGICAL_CONTRADICTION"  # Fields contradict each other
    
    # -------------------------------------------------------------------------
    # STATISTICAL - Wrong compared to history
    # -------------------------------------------------------------------------
    VOLUME_ANOMALY = "VOLUME_ANOMALY"           # Row count significantly different
    COMPLETENESS_ANOMALY = "COMPLETENESS_ANOMALY"  # Null rate spiked
    DISTRIBUTION_SHIFT = "DISTRIBUTION_SHIFT"   # Mean/median shifted significantly
    CARDINALITY_ANOMALY = "CARDINALITY_ANOMALY" # Unique value count changed
    OUTLIER = "OUTLIER"                         # Individual value is statistical outlier
    VARIANCE_ANOMALY = "VARIANCE_ANOMALY"       # Spread of values changed (e.g., all same)
    
    # -------------------------------------------------------------------------
    # SEMANTIC - Wrong meaning
    # -------------------------------------------------------------------------
    PLACEHOLDER_CONTENT = "PLACEHOLDER_CONTENT" # Lorem ipsum, TBD, etc.
    SCRAPE_ARTIFACT = "SCRAPE_ARTIFACT"         # CAPTCHA, bot detection, soft blocks
    HTML_CONTAMINATION = "HTML_CONTAMINATION"   # HTML/JS fragments in text
    ERROR_MESSAGE = "ERROR_MESSAGE"             # Stack traces, error strings
    ENCODING_GARBAGE = "ENCODING_GARBAGE"       # Mojibake, wrong encoding
    LANGUAGE_MISMATCH = "LANGUAGE_MISMATCH"     # Wrong language for expected content
    TRUNCATION = "TRUNCATION"                   # Content cut off mid-sentence
    CONTENT_MISMATCH = "CONTENT_MISMATCH"       # Description doesn't match title/product
    FACTUAL_ERROR = "FACTUAL_ERROR"             # Verifiably wrong (wrong author, etc.)
    
    # -------------------------------------------------------------------------
    # REFERENTIAL - Wrong relationships
    # -------------------------------------------------------------------------
    DUPLICATE_KEY = "DUPLICATE_KEY"             # Same unique identifier appears twice
    ORPHAN_REFERENCE = "ORPHAN_REFERENCE"       # References non-existent entity
    CROSS_SOURCE_MISMATCH = "CROSS_SOURCE_MISMATCH"  # Differs from external source
    
    # -------------------------------------------------------------------------
    # TEMPORAL - Wrong time
    # -------------------------------------------------------------------------
    STALE_DATA = "STALE_DATA"                   # Data too old to be useful
    FUTURE_TIMESTAMP = "FUTURE_TIMESTAMP"       # Timestamp in the future
    SEQUENCE_VIOLATION = "SEQUENCE_VIOLATION"   # Timestamps out of expected order
    
    # -------------------------------------------------------------------------
    # DRIFT - Wrong compared to before
    # -------------------------------------------------------------------------
    EMBEDDING_DRIFT = "EMBEDDING_DRIFT"         # Text content semantically different
    SCHEMA_DRIFT = "SCHEMA_DRIFT"               # Fields appeared/disappeared
    VALUE_DRIFT = "VALUE_DRIFT"                 # Value distributions shifted over time


# =============================================================================
# ISSUE TYPE METADATA - Maps each type to its category, level, method, severity
# =============================================================================

ISSUE_METADATA = {
    # STRUCTURAL
    IssueType.MISSING_REQUIRED: {
        "category": IssueCategory.STRUCTURAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.ERROR,
        "description": "Required field is null or missing"
    },
    IssueType.TYPE_MISMATCH: {
        "category": IssueCategory.STRUCTURAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.ERROR,
        "description": "Value is wrong data type"
    },
    IssueType.FORMAT_INVALID: {
        "category": IssueCategory.STRUCTURAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.ERROR,
        "description": "Value doesn't match expected format pattern"
    },
    IssueType.LENGTH_VIOLATION: {
        "category": IssueCategory.STRUCTURAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.WARNING,
        "description": "Value exceeds length constraints"
    },
    IssueType.ENUM_VIOLATION: {
        "category": IssueCategory.STRUCTURAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.ERROR,
        "description": "Value not in allowed set"
    },
    
    # DOMAIN
    IssueType.OUT_OF_RANGE: {
        "category": IssueCategory.DOMAIN,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.ERROR,
        "description": "Value outside valid domain bounds"
    },
    IssueType.IMPLAUSIBLE_VALUE: {
        "category": IssueCategory.DOMAIN,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.WARNING,
        "description": "Value technically valid but unrealistic for domain"
    },
    IssueType.CATEGORY_MISMATCH: {
        "category": IssueCategory.DOMAIN,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.WARNING,
        "description": "Value doesn't fit category context"
    },
    IssueType.CROSS_FIELD_VIOLATION: {
        "category": IssueCategory.DOMAIN,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.WARNING,
        "description": "Multiple fields violate a cross-field rule"
    },
    IssueType.CONDITIONAL_MISSING: {
        "category": IssueCategory.DOMAIN,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.WARNING,
        "description": "Field required given other field values but missing"
    },
    IssueType.LOGICAL_CONTRADICTION: {
        "category": IssueCategory.DOMAIN,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.ERROR,
        "description": "Fields logically contradict each other"
    },
    
    # STATISTICAL
    IssueType.VOLUME_ANOMALY: {
        "category": IssueCategory.STATISTICAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Row count significantly different from baseline"
    },
    IssueType.COMPLETENESS_ANOMALY: {
        "category": IssueCategory.STATISTICAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Null rate significantly higher than baseline"
    },
    IssueType.DISTRIBUTION_SHIFT: {
        "category": IssueCategory.STATISTICAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Mean/median shifted significantly from baseline"
    },
    IssueType.CARDINALITY_ANOMALY: {
        "category": IssueCategory.STATISTICAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.INFO,
        "description": "Unique value count changed significantly"
    },
    IssueType.OUTLIER: {
        "category": IssueCategory.STATISTICAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Individual value is statistical outlier"
    },
    IssueType.VARIANCE_ANOMALY: {
        "category": IssueCategory.STATISTICAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Value spread changed (e.g., all values identical)"
    },
    
    # SEMANTIC
    IssueType.PLACEHOLDER_CONTENT: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.PATTERN,
        "default_severity": IssueSeverity.WARNING,
        "description": "Content is placeholder text (Lorem ipsum, TBD, etc.)"
    },
    IssueType.SCRAPE_ARTIFACT: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.PATTERN,
        "default_severity": IssueSeverity.ERROR,
        "description": "Content is scrape failure artifact (CAPTCHA, bot detection)"
    },
    IssueType.HTML_CONTAMINATION: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.PATTERN,
        "default_severity": IssueSeverity.ERROR,
        "description": "HTML/JavaScript fragments in text field"
    },
    IssueType.ERROR_MESSAGE: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.PATTERN,
        "default_severity": IssueSeverity.ERROR,
        "description": "Content is error message or stack trace"
    },
    IssueType.ENCODING_GARBAGE: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.PATTERN,
        "default_severity": IssueSeverity.ERROR,
        "description": "Content has encoding issues (mojibake)"
    },
    IssueType.LANGUAGE_MISMATCH: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.SEMANTIC,
        "default_severity": IssueSeverity.WARNING,
        "description": "Content in unexpected language"
    },
    IssueType.TRUNCATION: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.PATTERN,
        "default_severity": IssueSeverity.WARNING,
        "description": "Content appears cut off mid-sentence"
    },
    IssueType.CONTENT_MISMATCH: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.SEMANTIC,
        "default_severity": IssueSeverity.WARNING,
        "description": "Content doesn't match related fields"
    },
    IssueType.FACTUAL_ERROR: {
        "category": IssueCategory.SEMANTIC,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.SEMANTIC,
        "default_severity": IssueSeverity.WARNING,
        "description": "Content is verifiably factually incorrect"
    },
    
    # REFERENTIAL
    IssueType.DUPLICATE_KEY: {
        "category": IssueCategory.REFERENTIAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.ERROR,
        "description": "Same unique identifier appears multiple times"
    },
    IssueType.ORPHAN_REFERENCE: {
        "category": IssueCategory.REFERENTIAL,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.WARNING,
        "description": "References entity that doesn't exist"
    },
    IssueType.CROSS_SOURCE_MISMATCH: {
        "category": IssueCategory.REFERENTIAL,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.INFO,
        "description": "Data differs from external reference source"
    },
    
    # TEMPORAL
    IssueType.STALE_DATA: {
        "category": IssueCategory.TEMPORAL,
        "level": IssueLevel.ROW,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.WARNING,
        "description": "Data timestamp indicates it may be outdated"
    },
    IssueType.FUTURE_TIMESTAMP: {
        "category": IssueCategory.TEMPORAL,
        "level": IssueLevel.FIELD,
        "method": DetectionMethod.DOMAIN_RULE,
        "default_severity": IssueSeverity.ERROR,
        "description": "Timestamp is in the future"
    },
    IssueType.SEQUENCE_VIOLATION: {
        "category": IssueCategory.TEMPORAL,
        "level": IssueLevel.BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Timestamps out of expected sequence"
    },
    
    # DRIFT
    IssueType.EMBEDDING_DRIFT: {
        "category": IssueCategory.DRIFT,
        "level": IssueLevel.CROSS_BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.WARNING,
        "description": "Text content semantically different from baseline"
    },
    IssueType.SCHEMA_DRIFT: {
        "category": IssueCategory.DRIFT,
        "level": IssueLevel.CROSS_BATCH,
        "method": DetectionMethod.SCHEMA,
        "default_severity": IssueSeverity.WARNING,
        "description": "Fields appeared or disappeared from data"
    },
    IssueType.VALUE_DRIFT: {
        "category": IssueCategory.DRIFT,
        "level": IssueLevel.CROSS_BATCH,
        "method": DetectionMethod.STATISTICAL,
        "default_severity": IssueSeverity.INFO,
        "description": "Value distributions shifted over time"
    },
}


# =============================================================================
# ISSUE DATA CLASS - Structured representation of a detected issue
# =============================================================================

@dataclass
class Issue:
    """
    A single detected data quality issue.
    
    Attributes:
        type: The specific issue type (from IssueType enum)
        category: The category of issue (from IssueCategory enum)
        level: The scope/level of the issue (from IssueLevel enum)
        method: How the issue was detected (from DetectionMethod enum)
        severity: How severe the issue is (from IssueSeverity enum)
        field: Which field(s) are affected (None for batch-level issues)
        row_id: Which row is affected (None for batch-level issues)
        message: Human-readable description of the issue
        value: The actual problematic value(s)
        context: Additional context (e.g., expected value, threshold)
    """
    type: IssueType
    category: IssueCategory
    level: IssueLevel
    method: DetectionMethod
    severity: IssueSeverity
    message: str
    field: Optional[str] = None
    row_id: Optional[Any] = None
    value: Optional[Any] = None
    context: dict = dataclass_field(default_factory=dict)
    
    @classmethod
    def from_type(
        cls,
        issue_type: IssueType,
        message: str,
        field: Optional[str] = None,
        row_id: Optional[Any] = None,
        value: Optional[Any] = None,
        severity_override: Optional[IssueSeverity] = None,
        context: Optional[dict] = None
    ) -> "Issue":
        """
        Create an Issue from an IssueType, auto-populating metadata.
        
        Args:
            issue_type: The type of issue
            message: Human-readable description
            field: Affected field name
            row_id: Affected row identifier
            value: The problematic value
            severity_override: Override default severity if needed
            context: Additional context dictionary
        
        Returns:
            Issue instance with metadata populated from ISSUE_METADATA
        """
        metadata = ISSUE_METADATA.get(issue_type, {})
        
        return cls(
            type=issue_type,
            category=metadata.get("category", IssueCategory.STRUCTURAL),
            level=metadata.get("level", IssueLevel.FIELD),
            method=metadata.get("method", DetectionMethod.SCHEMA),
            severity=severity_override or metadata.get("default_severity", IssueSeverity.WARNING),
            message=message,
            field=field,
            row_id=row_id,
            value=value,
            context=context or {}
        )
    
    def to_dict(self) -> dict:
        """Convert issue to dictionary for serialisation."""
        return {
            "type": self.type.value,
            "category": self.category.value,
            "level": self.level.value,
            "method": self.method.value,
            "severity": self.severity.value,
            "field": self.field,
            "row_id": self.row_id,
            "message": self.message,
            "value": self.value,
            "context": self.context
        }


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_issues_by_category(issues: List[Issue]) -> dict:
    """Group issues by category."""
    result = {cat: [] for cat in IssueCategory}
    for issue in issues:
        result[issue.category].append(issue)
    return result


def get_issues_by_severity(issues: List[Issue]) -> dict:
    """Group issues by severity."""
    result = {sev: [] for sev in IssueSeverity}
    for issue in issues:
        result[issue.severity].append(issue)
    return result


def get_issues_by_level(issues: List[Issue]) -> dict:
    """Group issues by level."""
    result = {lvl: [] for lvl in IssueLevel}
    for issue in issues:
        result[issue.level].append(issue)
    return result


def filter_issues(
    issues: List[Issue],
    category: Optional[IssueCategory] = None,
    severity: Optional[IssueSeverity] = None,
    level: Optional[IssueLevel] = None,
    field: Optional[str] = None
) -> List[Issue]:
    """Filter issues by criteria."""
    result = issues
    
    if category:
        result = [i for i in result if i.category == category]
    if severity:
        result = [i for i in result if i.severity == severity]
    if level:
        result = [i for i in result if i.level == level]
    if field:
        result = [i for i in result if i.field == field]
    
    return result


def summarise_issues(issues: List[Issue]) -> dict:
    """Generate a summary of issues."""
    return {
        "total": len(issues),
        "by_severity": {
            sev.value: len([i for i in issues if i.severity == sev])
            for sev in IssueSeverity
        },
        "by_category": {
            cat.value: len([i for i in issues if i.category == cat])
            for cat in IssueCategory
        },
        "by_level": {
            lvl.value: len([i for i in issues if i.level == lvl])
            for lvl in IssueLevel
        },
        "errors": len([i for i in issues if i.severity == IssueSeverity.ERROR]),
        "warnings": len([i for i in issues if i.severity == IssueSeverity.WARNING]),
    }
