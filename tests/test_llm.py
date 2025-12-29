"""
Test L8: LLM-based Factual Validation

Run with: pytest tests/test_llm.py -v
Or standalone: python tests/test_llm.py

Note: Requires Ollama running locally with a model (e.g., llama3.1:8b)
"""
import sys
from pathlib import Path
from unittest.mock import Mock, patch

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest


class TestLLMImports:
    """Test that LLM dependencies load correctly."""
    
    def test_semantic_validator_import(self):
        """SemanticValidator should import."""
        from validators.semantic import SemanticValidator
        print("SemanticValidator imported successfully")
        assert SemanticValidator is not None
    
    def test_pattern_detector_import(self):
        """PatternDetector should import (no LLM needed)."""
        from validators.semantic import PatternDetector
        print("PatternDetector imported successfully")
        assert PatternDetector is not None
    
    def test_pipeline_import(self):
        """Pipeline should import with LLM support."""
        from core.pipeline import ValidationPipeline, HAS_SEMANTIC_LLM
        print(f"Pipeline imported, HAS_SEMANTIC_LLM={HAS_SEMANTIC_LLM}")
        assert ValidationPipeline is not None


class TestSemanticValidatorUnit:
    """Unit tests for SemanticValidator (mocked LLM)."""
    
    @pytest.fixture
    def mock_ollama_response(self):
        """Mock a valid JSON response from Ollama."""
        return {
            "message": {
                "content": '{"valid": false, "issues": ["Pride and Prejudice was written by Jane Austen, not Charles Dickens"], "confidence": 0.95}'
            }
        }
    
    @pytest.fixture
    def validator(self):
        """Create validator with mocked availability."""
        from validators.semantic import SemanticValidator
        v = SemanticValidator(model="test-model")
        v.available = True  # Force available for testing
        return v
    
    def test_parse_json_response_clean(self, validator):
        """Should parse clean JSON response."""
        response = '{"valid": true, "issues": [], "confidence": 0.9}'
        result = validator._parse_json_response(response)
        assert result["valid"] == True
        assert result["confidence"] == 0.9
    
    def test_parse_json_response_with_markdown(self, validator):
        """Should extract JSON from markdown code block."""
        response = '```json\n{"valid": false, "issues": ["test"], "confidence": 0.8}\n```'
        result = validator._parse_json_response(response)
        assert result["valid"] == False
        assert "test" in result["issues"]
    
    def test_parse_json_response_invalid(self, validator):
        """Should handle invalid JSON gracefully."""
        response = 'This is not valid JSON at all'
        result = validator._parse_json_response(response)
        assert result["valid"] == True  # Default to valid on parse error
        assert "Could not parse" in result["issues"][0]
    
    @patch('validators.semantic.ollama')
    def test_validate_factual_accuracy(self, mock_ollama, validator, mock_ollama_response):
        """Test factual accuracy check with mocked LLM."""
        mock_ollama.chat.return_value = mock_ollama_response
        
        row = {"title": "Pride and Prejudice", "author": "Charles Dickens"}
        result = validator.validate_factual_accuracy(row, ["title", "author"], "books")
        
        assert result["valid"] == False
        assert result["confidence"] == 0.95
        assert "Jane Austen" in result["issues"][0]
    
    @patch('validators.semantic.ollama')
    def test_validate_correct_author(self, mock_ollama, validator):
        """Test that correct author passes validation."""
        mock_ollama.chat.return_value = {
            "message": {
                "content": '{"valid": true, "issues": [], "confidence": 0.98}'
            }
        }
        
        row = {"title": "Pride and Prejudice", "author": "Jane Austen"}
        result = validator.validate_factual_accuracy(row, ["title", "author"], "books")
        
        assert result["valid"] == True
        assert len(result["issues"]) == 0


class TestLLMPipelineIntegration:
    """Integration tests for L8 in the pipeline."""
    
    @pytest.fixture
    def schema_path(self):
        """Path to books schema."""
        return str(Path(__file__).parent.parent / "schemas" / "books" / "schema.json")
    
    @pytest.fixture
    def data_path(self):
        """Path to test data."""
        return str(Path(__file__).parent.parent / "test_data" / "books_dirty.json")
    
    def test_pipeline_llm_disabled_by_default(self, schema_path):
        """Pipeline should not run L8 without --llm flag."""
        from core.pipeline import ValidationPipeline
        
        pipeline = ValidationPipeline(schema_path, enable_ml=False, enable_llm=False)
        assert pipeline.semantic_validator is None
        assert pipeline.enable_llm == False
    
    def test_pipeline_llm_enabled(self, schema_path):
        """Pipeline should initialize SemanticValidator with --llm flag."""
        from core.pipeline import ValidationPipeline, HAS_SEMANTIC_LLM
        
        if not HAS_SEMANTIC_LLM:
            pytest.skip("Ollama not installed")
        
        pipeline = ValidationPipeline(schema_path, enable_llm=True)
        assert pipeline.enable_llm == True
        # Note: semantic_validator may be None if Ollama isn't running
    
    def test_pipeline_custom_model(self, schema_path):
        """Pipeline should accept custom LLM model."""
        from core.pipeline import ValidationPipeline, HAS_SEMANTIC_LLM
        
        if not HAS_SEMANTIC_LLM:
            pytest.skip("Ollama not installed")
        
        pipeline = ValidationPipeline(schema_path, enable_llm=True, llm_model="mistral:7b")
        if pipeline.semantic_validator:
            assert pipeline.semantic_validator.model == "mistral:7b"
    
    def test_schema_llm_config(self, schema_path):
        """Schema should have llm_validate config."""
        import json
        with open(schema_path) as f:
            schema = json.load(f)
        
        assert "llm_validate" in schema
        assert "title+author" in schema["llm_validate"]
        print(f"llm_validate config: {schema['llm_validate']}")


class TestL8SampleRate:
    """Test the 5% sample rate logic."""
    
    def test_sample_rate_calculation(self):
        """Sample rate should select correct number of rows."""
        import random
        
        # Simulate 100 rows with 5% sample rate
        total_rows = 100
        sample_rate = 0.05
        sample_count = max(1, int(total_rows * sample_rate))
        
        assert sample_count == 5
        
        # Test with 20 rows (like our test data)
        total_rows = 20
        sample_count = max(1, int(total_rows * sample_rate))
        assert sample_count == 1  # 5% of 20 = 1
    
    def test_sample_rate_minimum_one(self):
        """Sample rate should always select at least 1 row."""
        total_rows = 10
        sample_rate = 0.05
        sample_count = max(1, int(total_rows * sample_rate))
        
        # 5% of 10 = 0.5, int() = 0, but max(1, 0) = 1
        assert sample_count == 1


class TestKnownFactualErrors:
    """Test detection of known factual errors in test data."""
    
    @pytest.fixture
    def test_data(self):
        """Load the test data."""
        import json
        data_path = Path(__file__).parent.parent / "test_data" / "books_dirty.json"
        with open(data_path) as f:
            return json.load(f)
    
    def test_row_20_factual_error(self, test_data):
        """Row 20 has Pride and Prejudice by Charles Dickens (should be Jane Austen)."""
        row_20 = test_data["data"][19]  # 0-indexed
        
        assert row_20["title"] == "Pride and Prejudice"
        assert row_20["author"] == "Charles Dickens"  # This is wrong!
        
        # This is the error L8 should catch
        print(f"Row 20: '{row_20['title']}' by {row_20['author']}")
        print("Expected author: Jane Austen")
    
    def test_row_12_page_count(self, test_data):
        """Row 12 has War and Peace with 2 pages (caught by L1 now)."""
        row_12 = test_data["data"][11]  # 0-indexed
        
        assert row_12["title"] == "War and Peace"
        assert row_12["pages"] == 2  # Absurdly low
        
        print(f"Row 12: '{row_12['title']}' with {row_12['pages']} pages")
        print("This should be caught by L1 (pages.min: 20)")


class TestOpenRouterIntegration:
    """Live tests for OpenRouter API provider (requires OPENROUTER_API_KEY in .env)."""
    
    @pytest.fixture
    def openrouter_validator(self):
        """Create validator with OpenRouter provider."""
        from validators.semantic import SemanticValidator, HAS_OPENROUTER
        
        if not HAS_OPENROUTER:
            pytest.skip("OpenRouter not available (missing OPENROUTER_API_KEY in .env)")
        
        return SemanticValidator(provider="openrouter")
    
    def test_openrouter_available(self, openrouter_validator):
        """OpenRouter should be available if API key is set."""
        assert openrouter_validator.provider == "openrouter"
        assert openrouter_validator.available == True
        assert openrouter_validator.api_key is not None
        print(f"Using model: {openrouter_validator.model}")
    
    def test_openrouter_catches_dickens_error(self, openrouter_validator):
        """OpenRouter should catch Pride and Prejudice by Charles Dickens error."""
        row = {
            "title": "Pride and Prejudice",
            "author": "Charles Dickens"
        }
        
        result = openrouter_validator.validate_factual_accuracy(
            row, ["title", "author"], "books"
        )
        
        print(f"\nResult: valid={result['valid']}, confidence={result.get('confidence', 0):.2f}")
        print(f"Issues: {result.get('issues', [])}")
        
        # Should flag as invalid
        assert result["valid"] == False, "Should catch that Dickens didn't write Pride and Prejudice"
        assert result["confidence"] > 0.7, "Should have high confidence"
        
        # Should mention Jane Austen
        issues_text = " ".join(result.get("issues", []))
        assert "austen" in issues_text.lower(), "Should mention Jane Austen as correct author"
    
    def test_openrouter_accepts_correct_author(self, openrouter_validator):
        """OpenRouter should accept correct author."""
        row = {
            "title": "Pride and Prejudice",
            "author": "Jane Austen"
        }
        
        result = openrouter_validator.validate_factual_accuracy(
            row, ["title", "author"], "books"
        )
        
        print(f"\nResult: valid={result['valid']}, confidence={result.get('confidence', 0):.2f}")
        
        # Should pass validation
        assert result["valid"] == True, "Correct author should pass"
    
    def test_openrouter_multiple_errors(self, openrouter_validator):
        """Test multiple known factual errors."""
        test_cases = [
            ({"title": "1984", "author": "Charles Dickens"}, False, "George Orwell"),
            ({"title": "To Kill a Mockingbird", "author": "Ernest Hemingway"}, False, "Harper Lee"),
            ({"title": "The Great Gatsby", "author": "F. Scott Fitzgerald"}, True, None),
        ]
        
        for row, should_be_valid, expected_author in test_cases:
            result = openrouter_validator.validate_factual_accuracy(
                row, ["title", "author"], "books"
            )
            
            print(f"\n{row['title']} by {row['author']}: valid={result['valid']}")
            
            if should_be_valid:
                assert result["valid"] == True, f"{row['title']} should pass"
            else:
                assert result["valid"] == False, f"{row['title']} should fail"
                if expected_author:
                    issues_text = " ".join(result.get("issues", [])).lower()
                    assert expected_author.lower() in issues_text, f"Should mention {expected_author}"


class TestOllamaVsOpenRouter:
    """Compare Ollama vs OpenRouter performance."""
    
    def test_provider_comparison(self):
        """Compare both providers on the same test case."""
        from validators.semantic import SemanticValidator, HAS_OLLAMA, HAS_OPENROUTER
        
        row = {
            "title": "Pride and Prejudice",
            "author": "Charles Dickens"
        }
        
        results = {}
        
        if HAS_OLLAMA:
            ollama_validator = SemanticValidator(provider="ollama")
            if ollama_validator.available:
                results["ollama"] = ollama_validator.validate_factual_accuracy(
                    row, ["title", "author"], "books"
                )
        
        if HAS_OPENROUTER:
            openrouter_validator = SemanticValidator(provider="openrouter")
            if openrouter_validator.available:
                results["openrouter"] = openrouter_validator.validate_factual_accuracy(
                    row, ["title", "author"], "books"
                )
        
        print("\n" + "=" * 60)
        print("Provider Comparison: Pride and Prejudice by Charles Dickens")
        print("=" * 60)
        
        for provider, result in results.items():
            print(f"\n{provider.upper()}:")
            print(f"  Valid: {result['valid']}")
            print(f"  Confidence: {result.get('confidence', 0):.2f}")
            print(f"  Issues: {result.get('issues', [])}")
        
        # At least one provider should be available
        assert len(results) > 0, "No LLM providers available"


if __name__ == "__main__":
    # Run standalone
    print("=" * 60)
    print("Testing L8: LLM-based Factual Validation")
    print("=" * 60)
    
    # Test imports
    print("\n[1] Testing imports...")
    try:
        from validators.semantic import SemanticValidator, PatternDetector
        print("  ✓ SemanticValidator, PatternDetector")
    except Exception as e:
        print(f"  ✗ Import failed: {e}")
        sys.exit(1)
    
    try:
        from core.pipeline import ValidationPipeline, HAS_SEMANTIC_LLM
        print(f"  ✓ ValidationPipeline (HAS_SEMANTIC_LLM={HAS_SEMANTIC_LLM})")
    except Exception as e:
        print(f"  ✗ Pipeline import failed: {e}")
        sys.exit(1)
    
    # Test JSON parsing
    print("\n[2] Testing JSON response parsing...")
    validator = SemanticValidator()
    
    test_responses = [
        ('{"valid": true, "issues": [], "confidence": 0.9}', True),
        ('```json\n{"valid": false, "issues": ["error"], "confidence": 0.8}\n```', False),
        ('invalid json', True),  # Should default to valid
    ]
    
    for response, expected_valid in test_responses:
        result = validator._parse_json_response(response)
        status = "✓" if result["valid"] == expected_valid else "✗"
        print(f"  {status} valid={result['valid']} for: {response[:40]}...")
    
    # Test known factual errors in data
    print("\n[3] Known factual errors in test data...")
    import json
    data_path = Path(__file__).parent.parent / "test_data" / "books_dirty.json"
    with open(data_path) as f:
        data = json.load(f)
    
    row_20 = data["data"][19]
    print(f"  Row 20: '{row_20['title']}' by {row_20['author']}")
    print(f"         -> FACTUAL ERROR: Should be Jane Austen")
    
    row_12 = data["data"][11]
    print(f"  Row 12: '{row_12['title']}' with {row_12['pages']} pages")
    print(f"         -> Caught by L1 (pages.min: 20)")
    
    # Check if Ollama is available for live test
    print("\n[4] Checking Ollama availability...")
    try:
        import ollama
        ollama.list()
        print("  ✓ Ollama is running")
        
        print("\n[5] Live LLM test (if model available)...")
        validator = SemanticValidator(model="llama3.1:8b")
        if validator.available:
            result = validator.validate_factual_accuracy(
                {"title": "Pride and Prejudice", "author": "Charles Dickens"},
                ["title", "author"],
                "books"
            )
            print(f"  Result: valid={result['valid']}, confidence={result.get('confidence', 0):.2f}")
            if result["issues"]:
                print(f"  Issues: {result['issues']}")
        else:
            print("  ⚠ SemanticValidator not available (model may not be pulled)")
    except Exception as e:
        print(f"  ⚠ Ollama not available: {e}")
        print("  -> Install with: brew install ollama && ollama pull llama3.1:8b")
    
    print("\n" + "=" * 60)
    print("Tests complete!")
    print("=" * 60)
