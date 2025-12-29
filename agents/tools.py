# agents/tools.py
"""
Tools layer for the chat agent.
Pure Python functions that query validation results.
No LLM needed - deterministic operations.
"""
from typing import List, Dict, Any, Optional
from collections import Counter


class ResultsTools:
    """
    Tools for querying validation results.
    
    Wraps the results dict from ValidationPipeline and provides
    structured query methods that the agent can call.
    """
    
    def __init__(self, results: dict, schema: dict = None, data: list = None):
        """
        Initialize with validation results.
        
        Args:
            results: Output from ValidationPipeline.validate_batch()
            schema: The schema dict (optional, for context)
            data: The original data rows (optional, for examples)
        """
        self.results = results
        self.schema = schema or {}
        self.data = data or []
        
        # Pre-compute combined issues list for easier querying
        self._all_issues = self._collect_all_issues()
    
    def _collect_all_issues(self) -> List[dict]:
        """Combine all issue types into a single list with source tag."""
        all_issues = []
        
        for issue in self.results.get("rule_violations", []):
            issue["source"] = "rule_violation"
            all_issues.append(issue)
        
        for issue in self.results.get("stat_anomalies", []):
            issue["source"] = "stat_anomaly"
            all_issues.append(issue)
        
        for issue in self.results.get("suspicious_rows", []):
            issue["source"] = "suspicious_row"
            all_issues.append(issue)
        
        for issue in self.results.get("pattern_issues", []):
            issue["source"] = "pattern_issue"
            all_issues.append(issue)
        
        for issue in self.results.get("semantic_issues", []):
            issue["source"] = "semantic_issue"
            all_issues.append(issue)
        
        return all_issues
    
    def _get_issue_type(self, issue: dict) -> str:
        """Extract issue type from various formats."""
        # Direct type field
        if issue.get("type"):
            return issue["type"]
        
        # Issue field (can be list or string)
        issue_val = issue.get("issue")
        if isinstance(issue_val, list) and issue_val:
            return issue_val[0]
        elif isinstance(issue_val, str):
            return issue_val
        
        # Fall back to source-based type
        source = issue.get("source", "")
        if source == "pattern_issue":
            return "PATTERN"
        elif source == "semantic_issue":
            return "SEMANTIC"
        elif source == "suspicious_row":
            return "SUSPICIOUS"
        
        return "OTHER"
    
    # =========================================================================
    # TOOL: get_summary
    # =========================================================================
    def get_summary(self) -> dict:
        """
        Get high-level summary of validation results.
        
        Returns:
            {
                "total_rows": int,
                "total_issues": int,
                "issues_by_type": {"OUT_OF_RANGE": 5, ...},
                "issues_by_field": {"price": 3, ...},
                "issues_by_source": {"rule_violation": 10, ...}
            }
        """
        batch_stats = self.results.get("batch_stats", {})
        
        # Count by type
        type_counts = Counter()
        field_counts = Counter()
        source_counts = Counter()
        
        for issue in self._all_issues:
            issue_type = self._get_issue_type(issue)
            type_counts[issue_type] += 1
            
            field = issue.get("field", "unknown")
            field_counts[field] += 1
            
            source_counts[issue.get("source", "unknown")] += 1
        
        return {
            "total_rows": batch_stats.get("row_count", 0),
            "total_issues": len(self._all_issues),
            "issues_by_type": dict(type_counts.most_common()),
            "issues_by_field": dict(field_counts.most_common()),
            "issues_by_source": dict(source_counts.most_common())
        }
    
    # =========================================================================
    # TOOL: query_issues
    # =========================================================================
    def query_issues(
        self,
        field: str = None,
        issue_type: str = None,
        source: str = None,
        row_id: int = None,
        limit: int = 10
    ) -> List[dict]:
        """
        Query issues with filters.
        
        Args:
            field: Filter by field name (e.g., "price")
            issue_type: Filter by type (e.g., "OUT_OF_RANGE")
            source: Filter by source (e.g., "rule_violation", "pattern_issue")
            row_id: Filter by specific row
            limit: Max results to return
            
        Returns:
            List of matching issues
        """
        filtered = self._all_issues
        
        if field:
            filtered = [i for i in filtered if i.get("field") == field]
        
        if issue_type:
            filtered = [i for i in filtered 
                       if i.get("type") == issue_type 
                       or (isinstance(i.get("issue"), list) and issue_type in i.get("issue", []))]
        
        if source:
            filtered = [i for i in filtered if i.get("source") == source]
        
        if row_id is not None:
            filtered = [i for i in filtered if i.get("row_id") == row_id]
        
        return filtered[:limit]
    
    # =========================================================================
    # TOOL: get_example_rows
    # =========================================================================
    def get_example_rows(self, issue_type: str = None, field: str = None, n: int = 3) -> List[dict]:
        """
        Get example data rows that have a specific issue.
        
        Args:
            issue_type: Filter by issue type
            field: Filter by field
            n: Number of examples
            
        Returns:
            List of {"row_id": int, "row_data": dict, "issues": []}
        """
        if not self.data:
            return [{"error": "Original data not available"}]
        
        # Find row IDs with this issue
        matching_issues = self.query_issues(field=field, issue_type=issue_type, limit=100)
        row_ids = list(set(i.get("row_id") for i in matching_issues if i.get("row_id") is not None))
        
        examples = []
        for row_id in row_ids[:n]:
            if 0 <= row_id < len(self.data):
                row_issues = [i for i in matching_issues if i.get("row_id") == row_id]
                examples.append({
                    "row_id": row_id,
                    "row_data": self.data[row_id],
                    "issues": row_issues
                })
        
        return examples
    
    # =========================================================================
    # TOOL: get_field_distribution
    # =========================================================================
    def get_field_distribution(self, field: str) -> dict:
        """
        Get statistics for a specific field.
        
        Args:
            field: Field name
            
        Returns:
            Stats from batch_stats for this field, plus issue count
        """
        batch_stats = self.results.get("batch_stats", {})
        field_stats = batch_stats.get("field_stats", {}).get(field, {})
        
        # Count issues for this field
        field_issues = self.query_issues(field=field, limit=100)
        
        return {
            "field": field,
            "stats": field_stats,
            "issue_count": len(field_issues),
            "issue_types": dict(Counter(
                self._get_issue_type(i) for i in field_issues
            ))
        }
    
    # =========================================================================
    # TOOL: get_schema_info
    # =========================================================================
    def get_schema_info(self, field: str = None) -> dict:
        """
        Get schema constraints for a field or all fields.
        
        Args:
            field: Specific field (optional)
            
        Returns:
            Schema definition(s)
        """
        fields = self.schema.get("fields", {})
        
        if field:
            return {
                "field": field,
                "constraints": fields.get(field, {"error": "Field not in schema"})
            }
        
        return {
            "domain": self.schema.get("domain", "unknown"),
            "fields": list(fields.keys()),
            "cross_field_rules": len(self.schema.get("cross_field_rules", []))
        }
    
    # =========================================================================
    # TOOL: explain_issue_type
    # =========================================================================
    def explain_issue_type(self, issue_type: str) -> dict:
        """
        Explain what an issue type means.
        
        Args:
            issue_type: The type to explain
            
        Returns:
            Human-readable explanation
        """
        explanations = {
            "OUT_OF_RANGE": "Value falls outside the min/max bounds defined in schema",
            "MISSING": "Required field is missing or null",
            "TYPE_ERROR": "Value has wrong data type (e.g., string instead of integer)",
            "FORMAT_INVALID": "Value doesn't match required pattern (e.g., ISBN format)",
            "LENGTH_VIOLATION": "String is too short or too long",
            "INVALID_VALUE": "Value not in the allowed values list",
            "CROSS_FIELD_VIOLATION": "Multi-field business rule failed",
            "DUPLICATE_KEY": "Unique key appears more than once",
            "PLACEHOLDER_CONTENT": "Text contains placeholder content (Lorem ipsum, TBD, etc.)",
            "HTML_CONTAMINATION": "Text contains HTML/JavaScript fragments",
            "SCRAPE_ARTIFACT": "Text contains CAPTCHA or bot detection messages",
            "ENCODING_GARBAGE": "Text contains encoding errors or garbage characters",
            "FACTUAL_ERROR": "LLM detected factually incorrect information",
            "PLAUSIBILITY_ISSUE": "LLM flagged row as implausible",
        }
        
        return {
            "type": issue_type,
            "explanation": explanations.get(issue_type, "Unknown issue type"),
            "count_in_results": sum(1 for i in self._all_issues 
                                   if i.get("type") == issue_type)
        }
    
    # =========================================================================
    # TOOL: get_worst_rows
    # =========================================================================
    def get_worst_rows(self, n: int = 5) -> List[dict]:
        """
        Get the rows with the most issues.
        
        Args:
            n: Number of rows to return
            
        Returns:
            List of {"row_id": int, "issue_count": int, "issues": [...]}
        """
        row_issues = Counter()
        row_details = {}
        
        for issue in self._all_issues:
            row_id = issue.get("row_id")
            if row_id is not None:
                row_issues[row_id] += 1
                if row_id not in row_details:
                    row_details[row_id] = []
                row_details[row_id].append(issue)
        
        worst = []
        for row_id, count in row_issues.most_common(n):
            row_data = self.data[row_id] if self.data and 0 <= row_id < len(self.data) else None
            worst.append({
                "row_id": row_id,
                "issue_count": count,
                "issues": row_details.get(row_id, []),
                "row_data": row_data
            })
        
        return worst
    
    # =========================================================================
    # Get all tool definitions for function calling
    # =========================================================================
    def get_tool_definitions(self) -> List[dict]:
        """
        Return OpenAI-style function definitions for all tools.
        Used by the agent for function calling.
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": "get_summary",
                    "description": "Get high-level summary of validation results including total issues, counts by type, field, and source",
                    "parameters": {"type": "object", "properties": {}, "required": []}
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "query_issues",
                    "description": "Query issues with filters by field, type, source, or row_id",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "field": {"type": "string", "description": "Filter by field name"},
                            "issue_type": {"type": "string", "description": "Filter by issue type (e.g., OUT_OF_RANGE)"},
                            "source": {"type": "string", "description": "Filter by source (rule_violation, pattern_issue, etc.)"},
                            "row_id": {"type": "integer", "description": "Filter by row ID"},
                            "limit": {"type": "integer", "description": "Max results", "default": 10}
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_example_rows",
                    "description": "Get example data rows that have a specific issue type or field problem",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "issue_type": {"type": "string", "description": "Filter by issue type"},
                            "field": {"type": "string", "description": "Filter by field"},
                            "n": {"type": "integer", "description": "Number of examples", "default": 3}
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_field_distribution",
                    "description": "Get statistics and issue breakdown for a specific field",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "field": {"type": "string", "description": "Field name"}
                        },
                        "required": ["field"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_schema_info",
                    "description": "Get schema constraints for a field or overview of all fields",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "field": {"type": "string", "description": "Specific field (optional)"}
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "explain_issue_type",
                    "description": "Explain what an issue type means",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "issue_type": {"type": "string", "description": "The issue type to explain"}
                        },
                        "required": ["issue_type"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_worst_rows",
                    "description": "Get the rows with the most issues",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "n": {"type": "integer", "description": "Number of rows", "default": 5}
                        },
                        "required": []
                    }
                }
            }
        ]
    
    def call_tool(self, name: str, args: dict = None) -> Any:
        """
        Execute a tool by name with args.
        
        Args:
            name: Tool name
            args: Tool arguments
            
        Returns:
            Tool result
        """
        args = args or {}
        
        tool_map = {
            "get_summary": self.get_summary,
            "query_issues": self.query_issues,
            "get_example_rows": self.get_example_rows,
            "get_field_distribution": self.get_field_distribution,
            "get_schema_info": self.get_schema_info,
            "explain_issue_type": self.explain_issue_type,
            "get_worst_rows": self.get_worst_rows,
        }
        
        if name not in tool_map:
            return {"error": f"Unknown tool: {name}"}
        
        try:
            return tool_map[name](**args)
        except Exception as e:
            return {"error": f"Tool error: {str(e)}"}
