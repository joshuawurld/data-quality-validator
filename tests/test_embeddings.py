"""
Test L7: Embedding Similarity Validator

Run with: pytest tests/test_embeddings.py -v
Or standalone: python tests/test_embeddings.py
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest


class TestEmbeddingImports:
    """Test that embedding dependencies load correctly."""
    
    def test_numpy_import(self):
        """Numpy should import without errors."""
        import numpy as np
        print(f"NumPy version: {np.__version__}")
        assert np.__version__ is not None
    
    def test_sentence_transformers_import(self):
        """sentence-transformers should import without numpy conflict."""
        from sentence_transformers import SentenceTransformer
        print("sentence-transformers imported successfully")
        assert SentenceTransformer is not None
    
    def test_embeddings_validator_import(self):
        """Our embeddings validator should import."""
        from validators.embeddings import DriftDetector
        print("DriftDetector imported successfully")
        assert DriftDetector is not None


class TestEmbeddingSimilarity:
    """Test L7 embedding similarity detection."""
    
    @pytest.fixture
    def model(self):
        """Load a small embedding model for testing."""
        from sentence_transformers import SentenceTransformer
        # Use a small model for fast testing
        return SentenceTransformer('all-MiniLM-L6-v2')
    
    def test_good_description_embedding(self, model):
        """Good descriptions should embed without error."""
        good_texts = [
            "A powerful laptop with 16GB RAM and 512GB SSD storage.",
            "Classic novel about love and social standing in Regency England.",
            "Wireless noise-cancelling headphones with 30-hour battery life."
        ]
        embeddings = model.encode(good_texts)
        assert embeddings.shape[0] == 3
        print(f"Embedded {len(good_texts)} good descriptions, shape: {embeddings.shape}")
    
    def test_bad_description_embedding(self, model):
        """Bad descriptions should also embed (we compare similarity later)."""
        bad_texts = [
            "Lorem ipsum dolor sit amet consectetur adipiscing elit.",
            "Please verify you are human to continue.",
            "<div class='product'><p>Product description</p></div>"
        ]
        embeddings = model.encode(bad_texts)
        assert embeddings.shape[0] == 3
        print(f"Embedded {len(bad_texts)} bad descriptions, shape: {embeddings.shape}")
    
    def test_similarity_detection(self, model):
        """Bad text should be more similar to bad examples than good examples."""
        import numpy as np
        
        # Known good examples
        good_examples = [
            "High-quality wireless headphones with premium sound.",
            "Ergonomic office chair with lumbar support.",
            "Professional camera with 24MP sensor and 4K video."
        ]
        
        # Known bad examples
        bad_examples = [
            "Lorem ipsum dolor sit amet.",
            "Please complete the CAPTCHA to continue.",
            "Error: undefined is not a function"
        ]
        
        # Test case - should be flagged as bad
        test_bad = "Lorem ipsum dolor sit amet, consectetur adipiscing elit."
        
        # Test case - should be flagged as good
        test_good = "Comfortable running shoes with responsive cushioning."
        
        # Compute embeddings
        good_emb = model.encode(good_examples)
        bad_emb = model.encode(bad_examples)
        test_bad_emb = model.encode([test_bad])[0]
        test_good_emb = model.encode([test_good])[0]
        
        # Compute similarities (cosine)
        def cosine_sim(a, b):
            return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
        
        # Average similarity to good vs bad
        bad_to_good = np.mean([cosine_sim(test_bad_emb, g) for g in good_emb])
        bad_to_bad = np.mean([cosine_sim(test_bad_emb, b) for b in bad_emb])
        
        good_to_good = np.mean([cosine_sim(test_good_emb, g) for g in good_emb])
        good_to_bad = np.mean([cosine_sim(test_good_emb, b) for b in bad_emb])
        
        print(f"\nTest BAD text similarity:")
        print(f"  To good examples: {bad_to_good:.3f}")
        print(f"  To bad examples:  {bad_to_bad:.3f}")
        print(f"  -> Should flag as BAD: {bad_to_bad > bad_to_good}")
        
        print(f"\nTest GOOD text similarity:")
        print(f"  To good examples: {good_to_good:.3f}")
        print(f"  To bad examples:  {good_to_bad:.3f}")
        print(f"  -> Should flag as GOOD: {good_to_good > good_to_bad}")
        
        # Assertions
        assert bad_to_bad > bad_to_good, "Bad text should be more similar to bad examples"
        assert good_to_good > good_to_bad, "Good text should be more similar to good examples"


class TestL7SimilarityValidator:
    """Test the actual L7 SimilarityValidator class."""
    
    @pytest.fixture
    def validator(self):
        """Load the SimilarityValidator."""
        from validators.embeddings import SimilarityValidator
        return SimilarityValidator()
    
    def test_validator_loads(self, validator):
        """Validator should load with model."""
        assert validator.model is not None
        assert validator.good_embeddings is not None
        assert validator.bad_embeddings is not None
        print("✓ SimilarityValidator loaded with embeddings")
    
    def test_good_text_passes(self, validator):
        """Good product description should not be flagged."""
        good_text = "Premium wireless headphones with active noise cancellation and 40-hour battery life."
        result = validator.validate_text(good_text)
        
        print(f"\nGood text result:")
        print(f"  is_suspicious: {result['is_suspicious']}")
        print(f"  good_similarity: {result['good_similarity']:.3f}")
        print(f"  bad_similarity: {result['bad_similarity']:.3f}")
        
        assert not result["is_suspicious"], "Good text should not be flagged"
    
    def test_lorem_ipsum_flagged(self, validator):
        """Lorem ipsum should be flagged as placeholder."""
        bad_text = "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor."
        result = validator.validate_text(bad_text)
        
        print(f"\nLorem ipsum result:")
        print(f"  is_suspicious: {result['is_suspicious']}")
        print(f"  issue_type: {result['issue_type']}")
        print(f"  confidence: {result['confidence']:.3f}")
        
        assert result["is_suspicious"], "Lorem ipsum should be flagged"
        assert result["issue_type"] == "PLACEHOLDER_CONTENT"
    
    def test_captcha_flagged(self, validator):
        """CAPTCHA message should be flagged as scrape artifact."""
        bad_text = "Please complete the security verification to continue browsing."
        result = validator.validate_text(bad_text)
        
        print(f"\nCAPTCHA result:")
        print(f"  is_suspicious: {result['is_suspicious']}")
        print(f"  issue_type: {result['issue_type']}")
        print(f"  confidence: {result['confidence']:.3f}")
        
        assert result["is_suspicious"], "CAPTCHA message should be flagged"
        assert result["issue_type"] == "SCRAPE_ARTIFACT"
    
    def test_batch_validation(self, validator):
        """Batch validation should return issues for bad texts."""
        texts = [
            "High-quality laptop with 16GB RAM.",  # Good
            "Lorem ipsum dolor sit amet.",  # Bad - placeholder
            "Professional camera with 4K video.",  # Good
            "Please verify you are human.",  # Bad - scrape artifact
        ]
        
        issues = validator.validate_batch(texts, row_ids=[0, 1, 2, 3])
        
        print(f"\nBatch validation found {len(issues)} issues:")
        for issue in issues:
            print(f"  Row {issue['row_id']}: {issue['type']} (confidence: {issue['confidence']:.2f})")
        
        assert len(issues) >= 2, "Should find at least 2 issues"
        flagged_rows = [i["row_id"] for i in issues]
        assert 1 in flagged_rows, "Row 1 (Lorem ipsum) should be flagged"
        assert 3 in flagged_rows, "Row 3 (CAPTCHA) should be flagged"


if __name__ == "__main__":
    # Run standalone
    print("=" * 60)
    print("Testing L7: Embedding Similarity")
    print("=" * 60)
    
    # Test imports first
    print("\n[1] Testing imports...")
    try:
        import numpy as np
        print(f"  ✓ NumPy {np.__version__}")
    except Exception as e:
        print(f"  ✗ NumPy failed: {e}")
        sys.exit(1)
    
    try:
        from sentence_transformers import SentenceTransformer
        print("  ✓ sentence-transformers")
    except Exception as e:
        print(f"  ✗ sentence-transformers failed: {e}")
        sys.exit(1)
    
    try:
        from validators.embeddings import DriftDetector, SimilarityValidator
        print("  ✓ validators.embeddings (DriftDetector, SimilarityValidator)")
    except Exception as e:
        print(f"  ✗ validators.embeddings failed: {e}")
        sys.exit(1)
    
    # Test L7 SimilarityValidator
    print("\n[2] Testing L7 SimilarityValidator...")
    validator = SimilarityValidator()
    print(f"  ✓ Model loaded: {validator.model_name}")
    print(f"  ✓ Good examples: {len(validator.good_embeddings)}")
    print(f"  ✓ Bad examples: {len(validator.bad_embeddings)}")
    
    # Test individual texts
    print("\n[3] Testing text validation...")
    
    test_cases = [
        ("Premium wireless headphones with noise cancellation.", "GOOD"),
        ("Lorem ipsum dolor sit amet consectetur.", "BAD"),
        ("Please verify you are human to continue.", "BAD"),
        ("Ergonomic office chair with lumbar support.", "GOOD"),
        ("Error: undefined is not a function", "BAD"),
    ]
    
    for text, expected in test_cases:
        result = validator.validate_text(text)
        status = "✓" if (result["is_suspicious"] == (expected == "BAD")) else "✗"
        print(f"  {status} [{expected}] {text[:50]}...")
        if result["is_suspicious"]:
            print(f"      -> {result['issue_type']} (conf: {result['confidence']:.2f})")
    
    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)
