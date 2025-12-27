# validators/cross_field.py
"""
Layer 1: Cross-field validation.
Validates relationships between multiple fields in a row.
"""
import pandas as pd
from typing import Any, List, Optional


class CrossFieldValidator:
    """Validates cross-field rules defined in schema."""
    
    def __init__(self, schema: dict):
        self.schema = schema
        self.rules = schema.get("cross_field_rules", [])
    
    def validate_row(self, row: dict) -> List[dict]:
        """Validate a row against all cross-field rules."""
        issues = []
        
        for rule in self.rules:
            issue = self._check_rule(row, rule)
            if issue:
                issues.append(issue)
        
        return issues
    
    def _check_rule(self, row: dict, rule: dict) -> Optional[dict]:
        """Check a single cross-field rule."""
        rule_type = rule.get("type")
        
        if rule_type == "conditional_required":
            return self._check_conditional_required(row, rule)
        elif rule_type == "conditional_value":
            return self._check_conditional_value(row, rule)
        elif rule_type == "comparison":
            return self._check_comparison(row, rule)
        elif rule_type == "mutual_dependency":
            return self._check_mutual_dependency(row, rule)
        
        return None
    
    def _is_missing(self, value: Any) -> bool:
        """Check if value is missing (None or NaN)."""
        if value is None:
            return True
        if isinstance(value, float) and pd.isna(value):
            return True
        return False
    
    def _check_conditional_required(self, row: dict, rule: dict) -> Optional[dict]:
        """
        If field A has value X, then field B is required.
        Example: if in_stock=true, price is required
        """
        if_field = rule.get("if_field")
        if_value = rule.get("if_value")
        then_field = rule.get("then_required")
        
        if row.get(if_field) == if_value:
            if self._is_missing(row.get(then_field)):
                return {
                    "type": "CROSS_FIELD_VIOLATION",
                    "fields": [if_field, then_field],
                    "message": rule.get("message", f"'{then_field}' required when '{if_field}' is {if_value}"),
                    "severity": rule.get("severity", "warning")
                }
        return None
    
    def _check_conditional_value(self, row: dict, rule: dict) -> Optional[dict]:
        """
        If field A has value X, then field B must be in allowed values.
        Example: if rating_count=0, rating must be null or 0
        """
        if_field = rule.get("if_field")
        if_condition = rule.get("if_condition", "equals")
        if_value = rule.get("if_value")
        then_field = rule.get("then_field")
        then_allowed = rule.get("then_allowed")  # list of allowed values
        
        # Check if condition is met
        field_value = row.get(if_field)
        condition_met = False
        
        if if_condition == "equals":
            condition_met = field_value == if_value
        elif if_condition == "greater_than":
            condition_met = field_value is not None and field_value > if_value
        elif if_condition == "less_than":
            condition_met = field_value is not None and field_value < if_value
        
        if condition_met:
            then_value = row.get(then_field)
            # Handle None in allowed values
            allowed = [None if v == "null" else v for v in then_allowed]
            
            if then_value not in allowed and not (self._is_missing(then_value) and None in allowed):
                return {
                    "type": "CROSS_FIELD_VIOLATION",
                    "fields": [if_field, then_field],
                    "message": rule.get("message", f"'{then_field}' invalid when '{if_field}' is {if_value}"),
                    "severity": rule.get("severity", "warning")
                }
        return None
    
    def _check_comparison(self, row: dict, rule: dict) -> Optional[dict]:
        """
        Field A must be [operator] Field B.
        Example: sale_price < original_price
        """
        field_a = rule.get("field_a")
        operator = rule.get("operator")  # lt, lte, gt, gte, eq, ne
        field_b = rule.get("field_b")
        
        val_a = row.get(field_a)
        val_b = row.get(field_b)
        
        # Skip if either is missing
        if self._is_missing(val_a) or self._is_missing(val_b):
            return None
        
        # Skip if types don't match (will be caught by type validation)
        if not isinstance(val_a, (int, float)) or not isinstance(val_b, (int, float)):
            return None
        
        violation = False
        if operator == "lt" and not (val_a < val_b):
            violation = True
        elif operator == "lte" and not (val_a <= val_b):
            violation = True
        elif operator == "gt" and not (val_a > val_b):
            violation = True
        elif operator == "gte" and not (val_a >= val_b):
            violation = True
        elif operator == "eq" and not (val_a == val_b):
            violation = True
        elif operator == "ne" and not (val_a != val_b):
            violation = True
        
        if violation:
            return {
                "type": "CROSS_FIELD_VIOLATION",
                "fields": [field_a, field_b],
                "message": rule.get("message", f"'{field_a}' must be {operator} '{field_b}'"),
                "severity": rule.get("severity", "warning")
            }
        return None
    
    def _check_mutual_dependency(self, row: dict, rule: dict) -> Optional[dict]:
        """
        If field A is present, field B must also be present (and vice versa).
        Example: if rating exists, rating_count must exist
        """
        fields = rule.get("fields", [])
        
        present = [f for f in fields if not self._is_missing(row.get(f))]
        missing = [f for f in fields if self._is_missing(row.get(f))]
        
        if present and missing:
            return {
                "type": "CROSS_FIELD_VIOLATION",
                "fields": fields,
                "message": rule.get("message", f"Fields {fields} must all be present or all be missing"),
                "severity": rule.get("severity", "warning")
            }
        return None
