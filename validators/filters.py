# validators/filters.py
"""
Layer 2: Row-level filtering.
Identifies suspicious rows for further inspection.
"""
import pandas as pd
import numpy as np
from typing import List


class RowFilter:
    """Filters rows to identify suspicious records."""
    
    def __init__(self, schema: dict, domain_rules: dict):
        self.schema = schema
        self.rules = domain_rules
    
    def find_suspicious_rows(self, df: pd.DataFrame) -> pd.DataFrame:
        """Return a dataframe of suspicious rows with reasons."""
        suspicious_indices = set()
        reasons = {}
        
        for col in df.columns:
            field_schema = self.schema.get("fields", {}).get(col, {})
            
            # Null in required field
            if field_schema.get("required"):
                null_mask = df[col].isna()
                for idx in df[null_mask].index:
                    suspicious_indices.add(idx)
                    reasons.setdefault(idx, []).append(f"Missing required: {col}")
            
            # Numeric outliers (>3 std from mean)
            if pd.api.types.is_numeric_dtype(df[col]):
                mean = df[col].mean()
                std = df[col].std()
                if std > 0:
                    z_scores = np.abs((df[col] - mean) / std)
                    outlier_mask = z_scores > 3
                    for idx in df[outlier_mask].index:
                        suspicious_indices.add(idx)
                        reasons.setdefault(idx, []).append(f"Outlier in {col}: {df.loc[idx, col]}")
            
            # Empty strings in text fields
            if pd.api.types.is_string_dtype(df[col]):
                empty_mask = df[col] == ""
                for idx in df[empty_mask].index:
                    suspicious_indices.add(idx)
                    reasons.setdefault(idx, []).append(f"Empty string: {col}")
        
        # Return filtered dataframe with reasons
        if suspicious_indices:
            result = df.loc[list(suspicious_indices)].copy()
            result["_filter_reasons"] = result.index.map(lambda x: reasons.get(x, []))
            return result
        
        return pd.DataFrame()
    
    def find_duplicates(self, df: pd.DataFrame, key_fields: List[str]) -> pd.DataFrame:
        """Find duplicate rows based on key fields."""
        duplicates = df[df.duplicated(subset=key_fields, keep=False)]
        return duplicates
