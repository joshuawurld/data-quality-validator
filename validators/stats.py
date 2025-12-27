# validators/stats.py
"""
Layer 1: Batch-level statistical validation.
Compares current batch against historical baselines.
"""
import pandas as pd
import numpy as np
from typing import Optional


class StatsValidator:
    """Validates batch statistics against historical baselines."""
    
    def __init__(self, baseline: Optional[dict] = None):
        self.baseline = baseline or {}
    
    def compute_batch_stats(self, df: pd.DataFrame) -> dict:
        """Compute statistics for a batch of data."""
        stats = {
            "row_count": len(df),
            "columns": {}
        }
        
        for col in df.columns:
            col_stats = {
                "null_count": df[col].isna().sum(),
                "null_pct": df[col].isna().mean() * 100
            }
            
            if pd.api.types.is_numeric_dtype(df[col]):
                col_stats.update({
                    "mean": df[col].mean(),
                    "std": df[col].std(),
                    "min": df[col].min(),
                    "max": df[col].max(),
                    "median": df[col].median()
                })
            
            if pd.api.types.is_string_dtype(df[col]):
                col_stats.update({
                    "unique_count": df[col].nunique(),
                    "empty_count": (df[col] == "").sum()
                })
            
            stats["columns"][col] = col_stats
        
        return stats
    
    def compare_to_baseline(self, current_stats: dict) -> list:
        """Compare current batch stats to baseline, return anomalies."""
        anomalies = []
        
        if not self.baseline:
            return anomalies
        
        # Row count check
        baseline_count = self.baseline.get("row_count", 0)
        current_count = current_stats.get("row_count", 0)
        
        if baseline_count > 0:
            change_pct = abs(current_count - baseline_count) / baseline_count * 100
            if change_pct > 20:  # More than 20% change
                anomalies.append({
                    "type": "VOLUME_ANOMALY",
                    "metric": "row_count",
                    "message": f"Row count changed by {change_pct:.1f}% ({baseline_count} → {current_count})"
                })
        
        # Column-level checks
        for col, current_col_stats in current_stats.get("columns", {}).items():
            baseline_col_stats = self.baseline.get("columns", {}).get(col, {})
            
            if not baseline_col_stats:
                continue
            
            # Null percentage spike
            baseline_null = baseline_col_stats.get("null_pct", 0)
            current_null = current_col_stats.get("null_pct", 0)
            
            if current_null - baseline_null > 10:  # More than 10% increase in nulls
                anomalies.append({
                    "type": "COMPLETENESS_ANOMALY",
                    "field": col,
                    "message": f"Null percentage increased from {baseline_null:.1f}% to {current_null:.1f}%"
                })
            
            # Mean shift for numeric columns
            if "mean" in current_col_stats and "mean" in baseline_col_stats:
                baseline_mean = baseline_col_stats["mean"]
                current_mean = current_col_stats["mean"]
                baseline_std = baseline_col_stats.get("std", 1)
                
                if baseline_std > 0:
                    z_score = abs(current_mean - baseline_mean) / baseline_std
                    if z_score > 2:  # More than 2 std deviations
                        anomalies.append({
                            "type": "DISTRIBUTION_ANOMALY",
                            "field": col,
                            "message": f"Mean shifted from {baseline_mean:.2f} to {current_mean:.2f} (z={z_score:.1f})"
                        })
        
        return anomalies
    
    def update_baseline(self, new_stats: dict):
        """Update baseline with new statistics (rolling average)."""
        # TODO: Implement rolling baseline updates
        self.baseline = new_stats
