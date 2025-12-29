# core/pipeline.py
"""
Main validation pipeline orchestration.
Coordinates all validation layers.
"""
import json
import pandas as pd
from typing import Optional
from pathlib import Path

from validators.rules import RuleValidator
from validators.stats import StatsValidator
from validators.filters import RowFilter

# Pattern detection has no dependencies - always available
from validators.semantic import PatternDetector

# Optional imports - these may not be available or may have dependency issues
try:
    from validators.embeddings import DriftDetector, SimilarityValidator
    HAS_EMBEDDINGS = True
except Exception:
    HAS_EMBEDDINGS = False
    DriftDetector = None
    SimilarityValidator = None

try:
    from validators.semantic import SemanticValidator
    HAS_SEMANTIC_LLM = True
except Exception:
    HAS_SEMANTIC_LLM = False
    SemanticValidator = None


class ValidationPipeline:
    """
    Orchestrates the validation layers:
    - L0: Schema validation
    - L1: Domain rules
    - L2: Batch stats
    - L3: Row filtering (outliers)
    - L4: Duplicate detection
    - L5: Embedding drift (optional)
    - L6: Pattern detection (always on)
    - L7: Embedding similarity (optional)
    - L8: LLM classifier (optional)
    """
    
    def __init__(self, schema_path: str, enable_ml: bool = False, enable_llm: bool = False, llm_model: str = None, llm_provider: str = None):
        self.schema = self._load_schema(schema_path)
        self.domain = self.schema.get("domain", "unknown")
        self.enable_ml = enable_ml
        self.enable_llm = enable_llm
        
        # Initialize core validators (always available)
        self.rule_validator = RuleValidator(self.schema, {})
        self.stats_validator = StatsValidator()
        self.row_filter = RowFilter(self.schema, {})
        
        # Initialize optional validators
        self.drift_detector = None
        self.similarity_validator = None
        self.semantic_validator = None
        
        if enable_ml:
            if HAS_EMBEDDINGS and DriftDetector:
                self.drift_detector = DriftDetector()
            if HAS_EMBEDDINGS and SimilarityValidator:
                self.similarity_validator = SimilarityValidator()
                # Load domain-specific examples from schema if provided
                semantic_examples = self.schema.get("semantic_examples", {})
                if semantic_examples:
                    self.similarity_validator.add_domain_examples(
                        good_examples=semantic_examples.get("good", []),
                        bad_examples=semantic_examples.get("bad", [])
                    )
        
        # L8: LLM validator (separate flag)
        if enable_llm and HAS_SEMANTIC_LLM and SemanticValidator:
            model = llm_model or self.schema.get("llm_model")
            provider = llm_provider or self.schema.get("llm_provider")
            self.semantic_validator = SemanticValidator(model=model, provider=provider)
        
        # Results storage
        self.results = {
            "batch_stats": {},
            "rule_violations": [],
            "stat_anomalies": [],
            "suspicious_rows": [],
            "pattern_issues": [],
            "drift_report": {},
            "semantic_issues": []
        }
    
    def _load_schema(self, path: str) -> dict:
        """Load schema from JSON file."""
        with open(path, 'r') as f:
            return json.load(f)
    
    def validate_batch(self, data_path: str, baseline: Optional[dict] = None) -> dict:
        """
        Run full validation pipeline on a batch of data.
        
        Args:
            data_path: Path to JSON data file
            baseline: Optional historical baseline for comparison
            
        Returns:
            Validation results dictionary
        """
        # Load data
        with open(data_path, 'r') as f:
            raw_data = json.load(f)
        
        records = raw_data.get("data", raw_data)
        if isinstance(records, dict):
            records = [records]
        df = pd.DataFrame(records)
        
        print(f"Validating {len(df)} records from {self.domain} domain...")
        
        # =====================================================================
        # LAYER 0-1: RULES (Schema + Domain)
        # =====================================================================
        print("  [L0-L1] Running rule validation...")
        for idx, row in df.iterrows():
            issues = self.rule_validator.validate_row(row.to_dict())
            for issue in issues:
                issue["row_id"] = idx
                self.results["rule_violations"].append(issue)
        
        # =====================================================================
        # LAYER 2: BATCH STATS
        # =====================================================================
        print("  [L2] Computing batch statistics...")
        current_stats = self.stats_validator.compute_batch_stats(df)
        self.results["batch_stats"] = current_stats
        
        if baseline:
            self.stats_validator.baseline = baseline
            anomalies = self.stats_validator.compare_to_baseline(current_stats)
            self.results["stat_anomalies"] = anomalies
        
        # =====================================================================
        # LAYER 3: ROW FILTERING (Outliers)
        # =====================================================================
        print("  [L3] Filtering suspicious rows...")
        suspicious = self.row_filter.find_suspicious_rows(df)
        self.results["suspicious_rows"] = suspicious.to_dict('records') if len(suspicious) > 0 else []
        
        # =====================================================================
        # LAYER 4: DUPLICATE DETECTION
        # =====================================================================
        print("  [L4] Checking for duplicates...")
        key_field = self._get_key_field()
        if key_field and key_field in df.columns:
            duplicates = df[df.duplicated(subset=[key_field], keep=False)]
            if len(duplicates) > 0:
                for idx in duplicates.index:
                    self.results["rule_violations"].append({
                        "type": "DUPLICATE_KEY",
                        "field": key_field,
                        "row_id": idx,
                        "message": f"Duplicate {key_field}: {df.loc[idx, key_field]}"
                    })
        
        # =====================================================================
        # LAYER 6: PATTERN DETECTION (No ML - always runs)
        # =====================================================================
        print("  [L6] Running pattern detection...")
        self._run_pattern_detection(df)
        
        # =====================================================================
        # LAYER 5, 7: ML-BASED (Optional)
        # =====================================================================
        if self.enable_ml:
            print("  [L5,L7] Running ML-based validation...")
            self._run_ml_validation(df, baseline)
        else:
            print("  [L5,L7] ML validation: skipped (not enabled)")
        
        # =====================================================================
        # LAYER 8: LLM VALIDATION (Separate flag)
        # =====================================================================
        if self.enable_llm:
            print("  [L8] Running LLM validation...")
            self._run_llm_validation(df)
        else:
            print("  [L8] LLM validation: skipped (use --llm to enable)")
        
        return self.results
    
    def _get_key_field(self) -> Optional[str]:
        """Get the unique key field from schema."""
        for field_name in ['isbn', 'sku', 'id', 'product_id']:
            if field_name in self.schema.get("fields", {}):
                return field_name
        return None
    
    def _get_text_fields(self) -> list:
        """Get fields marked as unstructured/text in schema."""
        text_fields = []
        for field_name, field_schema in self.schema.get("fields", {}).items():
            # Check if explicitly marked as unstructured
            if field_schema.get("unstructured", False):
                text_fields.append(field_name)
            # Also check string fields that might contain text
            elif field_schema.get("type") == "string" and field_name in ["description", "title", "author", "name"]:
                text_fields.append(field_name)
        return text_fields
    
    def _run_pattern_detection(self, df: pd.DataFrame):
        """
        Layer 6: Pattern-based detection for common semantic issues.
        No ML required - just regex. Runs on ALL rows.
        """
        text_fields = self._get_text_fields()
        
        if not text_fields:
            print("    No text fields to check")
            return
        
        issue_count = 0
        for idx, row in df.iterrows():
            for field in text_fields:
                if field in row and pd.notna(row[field]):
                    value = str(row[field])
                    issues = PatternDetector.detect_issues(value)
                    for issue_type in issues:
                        issue_count += 1
                        self.results["pattern_issues"].append({
                            "type": issue_type,
                            "row_id": idx,
                            "field": field,
                            "value": value[:100] + "..." if len(value) > 100 else value,
                            "message": f"Pattern detected: {issue_type}"
                        })
        
        print(f"    Found {issue_count} pattern issues in {len(text_fields)} text fields")
    
    def _run_ml_validation(self, df: pd.DataFrame, baseline: Optional[dict] = None):
        """Run ML-based validation (L5, L7, L8) - optional."""
        text_fields = self._get_text_fields()
        
        # L5: Embedding drift (requires baseline)
        if self.drift_detector and baseline:
            for field in text_fields:
                if field in df.columns and f"{field}_embeddings" in baseline:
                    texts = df[field].dropna().tolist()
                    self.drift_detector.set_baseline(baseline[f"{field}_embeddings"])
                    drift_result = self.drift_detector.detect_drift(texts)
                    self.results["drift_report"][field] = drift_result
        
        # L7: Embedding similarity (compares to known good/bad examples)
        if self.similarity_validator:
            for field in text_fields:
                if field in df.columns:
                    texts = []
                    row_ids = []
                    for idx, row in df.iterrows():
                        if pd.notna(row.get(field)):
                            texts.append(str(row[field]))
                            row_ids.append(idx)
                    
                    if texts:
                        issues = self.similarity_validator.validate_batch(texts, row_ids)
                        for issue in issues:
                            issue["field"] = field
                            self.results["semantic_issues"].append(issue)
        

    def _run_llm_validation(self, df: pd.DataFrame):
        """
        Layer 8: LLM-based factual and consistency checks.
        
        Sample rate (default 5%) applies to all L8 checks.
        Schema config (llm_validate) specifies which fields to verify on sampled rows.
        """
        import random
        
        llm_config = self.schema.get("llm_validate", [])
        sample_rate = self.schema.get("llm_sample_rate", 0.05)
        
        if not llm_config:
            print("    No llm_validate config in schema, skipping")
            return
        
        # Sample rows (5% by default)
        sample_count = max(1, int(len(df) * sample_rate))
        sampled_indices = set(random.sample(list(df.index), sample_count)) if len(df) > 0 else set()
        
        print(f"    Sampling {len(sampled_indices)}/{len(df)} rows ({sample_rate*100:.0f}%)")
        print(f"    Checking fields: {llm_config}")
        
        checked = 0
        issues_found = 0
        
        for idx in sampled_indices:
            row_dict = df.loc[idx].to_dict()
            
            # Check each configured field combo
            for config in llm_config:
                fields = config.split("+")
                if all(f in row_dict for f in fields):
                    result = self.semantic_validator.validate_factual_accuracy(
                        row_dict, fields, self.domain
                    )
                    checked += 1
                    
                    if not result.get("valid"):
                        issues_found += 1
                        for issue_msg in result.get("issues", []):
                            self.results["semantic_issues"].append({
                                "type": "FACTUAL_ERROR",
                                "row_id": idx,
                                "field": "+".join(fields),
                                "message": issue_msg,
                                "confidence": result.get("confidence", 0),
                                "method": "llm_factual"
                            })
        
        print(f"    Checked {checked} field combos, found {issues_found} issues")
    
    def get_summary(self) -> dict:
        """Get a summary of validation results."""
        return {
            "total_rows": self.results["batch_stats"].get("row_count", 0),
            "rule_violations": len(self.results["rule_violations"]),
            "stat_anomalies": len(self.results["stat_anomalies"]),
            "suspicious_rows": len(self.results["suspicious_rows"]),
            "pattern_issues": len(self.results["pattern_issues"]),
            "semantic_issues": len(self.results["semantic_issues"]),
            "drift_detected": any(
                r.get("drifted", False) 
                for r in self.results.get("drift_report", {}).values()
            )
        }
