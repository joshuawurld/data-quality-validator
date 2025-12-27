# validators/semantic.py
"""
Layer 6-8: Semantic validation.
Uses pattern matching and optionally LLMs for meaning-based checks.

Pattern detection (L6) requires no dependencies.
LLM validation (L8) requires ollama to be installed and running.
"""
from typing import List, Optional, Dict, Any
import json
import re

# Optional LLM support
HAS_OLLAMA = False
try:
    import ollama
    HAS_OLLAMA = True
except Exception:
    pass


class PatternDetector:
    """
    Fast pattern-based detection for common semantic issues.
    No ML required - just regex.
    
    This is Layer 6 in the architecture.
    """
    
    CAPTCHA_PATTERNS = [
        r"verify.*human",
        r"captcha",
        r"bot.*detect",
        r"ip.*flagged",
        r"unusual.*activity",
        r"access.*denied",
        r"please.*enable.*javascript",
        r"browser.*check"
    ]
    
    ERROR_PATTERNS = [
        r"error:",
        r"exception:",
        r"undefined is not",
        r"null pointer",
        r"stack trace",
        r"traceback",
        r"syntax error"
    ]
    
    HTML_PATTERNS = [
        r"<[a-z]+[^>]*>",
        r"</[a-z]+>",
        r"class=['\"]",
        r"style=['\"]",
        r"<script",
        r"<div",
        r"<span"
    ]
    
    PLACEHOLDER_PATTERNS = [
        r"lorem ipsum",
        r"^tbd$",
        r"^n/a$",
        r"^null$",
        r"^undefined$",
        r"^unknown$",
        r"^product title$",
        r"^title$",
        r"^description$",
        r"^enter.*here$",
        r"^sample.*text$",
        r"^test$",
        r"^asdf+$"
    ]
    
    ENCODING_PATTERNS = [
        r"Ã©",  # é encoded wrong
        r"Ã¨",  # è encoded wrong
        r"â€™",  # smart quote encoded wrong
        r"â€œ",  # smart quote encoded wrong
        r"Ã¢",   # â encoded wrong
        r"\\x[0-9a-f]{2}",  # hex escapes
        r"&#\d+;",  # HTML entities (might be intentional but flag anyway)
    ]
    
    TRUNCATION_PATTERNS = [
        r"\.\.\.$",  # ends with ...
        r"…$",       # ends with ellipsis character
        r"\s+\.{3,}$",  # whitespace then dots
    ]
    
    @classmethod
    def detect_issues(cls, text: str) -> List[str]:
        """Detect common issues using regex patterns."""
        if not text or not isinstance(text, str):
            return []
        
        text_lower = text.lower().strip()
        issues = []
        
        # Check each pattern category
        for pattern in cls.CAPTCHA_PATTERNS:
            if re.search(pattern, text_lower):
                issues.append("SCRAPE_ARTIFACT")
                break
        
        for pattern in cls.ERROR_PATTERNS:
            if re.search(pattern, text_lower):
                issues.append("ERROR_MESSAGE")
                break
        
        for pattern in cls.HTML_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):  # Case-insensitive for HTML
                issues.append("HTML_CONTAMINATION")
                break
        
        for pattern in cls.PLACEHOLDER_PATTERNS:
            if re.search(pattern, text_lower):
                issues.append("PLACEHOLDER_CONTENT")
                break
        
        for pattern in cls.ENCODING_PATTERNS:
            if re.search(pattern, text):
                issues.append("ENCODING_GARBAGE")
                break
        
        for pattern in cls.TRUNCATION_PATTERNS:
            if re.search(pattern, text):
                issues.append("TRUNCATION")
                break
        
        return issues


class SemanticValidator:
    """
    Validates unstructured text fields using LLM.
    
    This is Layer 8 in the architecture - use sparingly!
    
    Design principles:
    - LLM is NOT for validating every row
    - LLM is for: unstructured fields, rule generation, bootstrapping
    - Keep prompts simple and focused
    """
    
    def __init__(self, model: str = "llama3.1:8b", provider: str = "ollama"):
        self.model = model
        self.provider = provider
        self.available = HAS_OLLAMA
    
    def validate_text_field(self, text: str, field_name: str, domain: str) -> dict:
        """
        Validate a single text field for semantic issues.
        
        Returns:
            {
                "valid": bool,
                "issues": List[str],
                "confidence": float
            }
        """
        if not self.available or not text:
            return {"valid": True, "issues": [], "confidence": 0.0}
        
        prompt = f"""You are a data quality validator for {domain} data.

Check if this {field_name} field contains valid content:

"{text}"

Check for:
1. CAPTCHA or bot detection messages
2. Error messages or stack traces
3. HTML/JavaScript fragments
4. Placeholder text (Lorem ipsum, "TBD", etc.)
5. Content that doesn't match what a {field_name} should contain

Respond with JSON only:
{{"valid": true/false, "issues": ["issue1", "issue2"], "confidence": 0.0-1.0}}"""

        try:
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}]
            )
            result = self._parse_json_response(response["message"]["content"])
            return result
        except Exception as e:
            return {"valid": True, "issues": [f"Validation error: {str(e)}"], "confidence": 0.0}
    
    def validate_row_plausibility(self, row: dict, domain: str) -> dict:
        """
        Check if an entire row makes sense.
        Use sparingly - only on flagged rows.
        """
        if not self.available:
            return {"valid": True, "issues": [], "confidence": 0.0}
        
        prompt = f"""You are a data quality validator for {domain} data.

Is this data record plausible and internally consistent?

{json.dumps(row, indent=2, default=str)}

Check for:
1. Values that don't make sense for this domain
2. Internal contradictions between fields
3. Obvious data quality issues

Respond with JSON only:
{{"valid": true/false, "issues": ["issue1", "issue2"], "confidence": 0.0-1.0}}"""

        try:
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}]
            )
            result = self._parse_json_response(response["message"]["content"])
            return result
        except Exception as e:
            return {"valid": True, "issues": [f"Validation error: {str(e)}"], "confidence": 0.0}
    
    def _parse_json_response(self, response: str) -> dict:
        """Parse JSON from LLM response, handling markdown code blocks."""
        # Try to extract JSON from code blocks
        json_match = re.search(r'```(?:json)?\s*(.*?)\s*```', response, re.DOTALL)
        if json_match:
            response = json_match.group(1)
        
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            return {"valid": True, "issues": ["Could not parse LLM response"], "confidence": 0.0}
