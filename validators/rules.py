# validators/rules.py
"""
Layer 0: Domain constraint validation.
Hard rules that don't require historical data.
"""
import re
import pandas as pd
import numpy as np
from typing import Any
from datetime import datetime
from validators.cross_field import CrossFieldValidator


class RuleValidator:
    """Validates data against domain-specific rules."""
    
    def __init__(self, schema: dict, domain_rules: dict):
        self.schema = schema
        self.rules = domain_rules
        self.current_year = datetime.now().year
        self.cross_field_validator = CrossFieldValidator(schema)
    
    def validate_field(self, field_name: str, value: Any) -> list:
        """Validate a single field against its schema definition."""
        issues = []
        field_schema = self.schema.get("fields", {}).get(field_name, {})
        
        # Check if value is missing (None or NaN)
        is_missing = value is None or (isinstance(value, float) and pd.isna(value))
        
        # Required check
        if field_schema.get("required") and is_missing:
            issues.append({
                "type": "MISSING",
                "field": field_name,
                "message": f"Required field '{field_name}' is missing"
            })
            return issues
        
        if is_missing:
            return issues
        
        # Type check
        expected_type = field_schema.get("type")
        if expected_type and not self._check_type(value, expected_type):
            issues.append({
                "type": "TYPE_ERROR",
                "field": field_name,
                "message": f"Expected {expected_type}, got {type(value).__name__}"
            })
            return issues
        
        # Range check
        if "min" in field_schema and value < field_schema["min"]:
            issues.append({
                "type": "OUT_OF_RANGE",
                "field": field_name,
                "message": f"Value {value} below minimum {field_schema['min']}"
            })
        
        if "max" in field_schema:
            max_val = field_schema["max"]
            if max_val == "current_year + 1":
                max_val = self.current_year + 1
            if value > max_val:
                issues.append({
                    "type": "OUT_OF_RANGE",
                    "field": field_name,
                    "message": f"Value {value} above maximum {max_val}"
                })
        
        # Allowed values check
        if "allowed_values" in field_schema:
            if value not in field_schema["allowed_values"]:
                issues.append({
                    "type": "INVALID_VALUE",
                    "field": field_name,
                    "message": f"Value '{value}' not in allowed values"
                })
        
        # Pattern check
        if "pattern" in field_schema:
            if not re.match(field_schema["pattern"], str(value)):
                issues.append({
                    "type": "FORMAT_INVALID",
                    "field": field_name,
                    "message": f"Value '{value}' doesn't match required pattern"
                })
        
        # String length check
        if isinstance(value, str):
            if "min_length" in field_schema and len(value) < field_schema["min_length"]:
                issues.append({
                    "type": "LENGTH_VIOLATION",
                    "field": field_name,
                    "message": f"Value too short: {len(value)} chars (min: {field_schema['min_length']})"
                })
            if "max_length" in field_schema and len(value) > field_schema["max_length"]:
                issues.append({
                    "type": "LENGTH_VIOLATION",
                    "field": field_name,
                    "message": f"Value too long: {len(value)} chars (max: {field_schema['max_length']})"
                })
        
        return issues
    
    def validate_row(self, row: dict) -> list:
        """Validate an entire row against schema and rules."""
        all_issues = []
        
        for field_name in self.schema.get("fields", {}).keys():
            value = row.get(field_name)
            issues = self.validate_field(field_name, value)
            all_issues.extend(issues)
        
        cross_field_issues = self.cross_field_validator.validate_row(row)
        all_issues.extend(cross_field_issues)
        
        return all_issues
    
    def _check_type(self, value: Any, expected_type: str) -> bool:
        """Check if value matches expected type."""
        if expected_type == "integer":
            # Accept int or float that is a whole number (pandas loads ints as floats)
            if isinstance(value, int):
                return True
            if isinstance(value, float) and value.is_integer():
                return True
            return False
        
        type_map = {
            "string": str,
            "number": (int, float),
            "boolean": bool
        }
        expected = type_map.get(expected_type)
        if expected:
            return isinstance(value, expected)
        return True
