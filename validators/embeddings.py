# validators/embeddings.py
"""
Layer 5: Embedding-based drift detection.
Compares text content similarity over time.

This module is OPTIONAL. If sentence-transformers is not installed
or has dependency issues, the pipeline will skip embedding-based checks.
"""
from typing import List, Optional
import numpy as np

# Optional imports - graceful degradation if not installed or incompatible
HAS_SENTENCE_TRANSFORMERS = False
SentenceTransformer = None

try:
    from sentence_transformers import SentenceTransformer
    HAS_SENTENCE_TRANSFORMERS = True
except Exception:
    # Catch ALL exceptions, not just ImportError
    # This handles NumPy version conflicts, missing dependencies, etc.
    pass


class EmbeddingDriftDetector:
    """Detects semantic drift in text fields using embeddings."""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = None
        self.baseline_embeddings = None
        
        if HAS_SENTENCE_TRANSFORMERS and SentenceTransformer:
            try:
                self.model = SentenceTransformer(model_name)
            except Exception:
                # Model loading failed
                pass
    
    def compute_embeddings(self, texts: List[str]) -> Optional[np.ndarray]:
        """Compute embeddings for a list of texts."""
        if not self.model:
            return None
        
        # Filter out empty texts
        valid_texts = [t for t in texts if t and str(t).strip()]
        if not valid_texts:
            return None
        
        try:
            embeddings = self.model.encode(valid_texts)
            return embeddings
        except Exception:
            return None
    
    def set_baseline(self, texts: List[str]):
        """Set baseline embeddings from reference texts."""
        self.baseline_embeddings = self.compute_embeddings(texts)
    
    def detect_drift(self, current_texts: List[str], threshold: float = 0.3) -> dict:
        """
        Compare current texts to baseline.
        Returns drift metrics and flagged texts.
        """
        if self.baseline_embeddings is None:
            return {"error": "No baseline set", "drifted": False}
        
        current_embeddings = self.compute_embeddings(current_texts)
        if current_embeddings is None:
            return {"error": "Could not compute embeddings", "drifted": False}
        
        # Compute centroid of baseline and current
        baseline_centroid = np.mean(self.baseline_embeddings, axis=0)
        current_centroid = np.mean(current_embeddings, axis=0)
        
        # Cosine similarity between centroids
        similarity = np.dot(baseline_centroid, current_centroid) / (
            np.linalg.norm(baseline_centroid) * np.linalg.norm(current_centroid)
        )
        
        drift_score = 1 - similarity
        drifted = drift_score > threshold
        
        # Find individual texts that are far from baseline centroid
        outlier_indices = []
        for i, emb in enumerate(current_embeddings):
            sim = np.dot(baseline_centroid, emb) / (
                np.linalg.norm(baseline_centroid) * np.linalg.norm(emb)
            )
            if (1 - sim) > threshold * 1.5:  # Individual threshold
                outlier_indices.append(i)
        
        return {
            "drifted": drifted,
            "drift_score": float(drift_score),
            "similarity": float(similarity),
            "outlier_count": len(outlier_indices),
            "outlier_indices": outlier_indices
        }


class EmbeddingSimilarityValidator:
    """
    L7: Validates text fields by comparing to known good/bad examples.
    
    Catches semantic issues that pattern matching misses by using
    embedding similarity to detect placeholder content, scrape artifacts, etc.
    """
    
    # Default known-bad examples (common scrape failures and placeholders)
    DEFAULT_BAD_EXAMPLES = [
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
        "Please verify you are human to continue.",
        "Access denied. Please complete the CAPTCHA.",
        "Error: undefined is not a function",
        "Product description coming soon.",
        "TBD - To be determined",
        "N/A",
        "null",
        "Enter your description here",
        "Sample text placeholder",
        "<div class='product'><p>Description</p></div>",
        "We're sorry, this page is not available.",
        "403 Forbidden - Access Denied",
        "Please enable JavaScript to view this page."
    ]
    
    # Default known-good examples (real product descriptions)
    DEFAULT_GOOD_EXAMPLES = [
        "High-quality wireless headphones with premium sound and 30-hour battery life.",
        "Ergonomic office chair with adjustable lumbar support and breathable mesh back.",
        "Professional mirrorless camera with 24MP sensor and 4K video recording.",
        "Powerful laptop featuring Intel i7 processor, 16GB RAM, and 512GB SSD storage.",
        "Classic novel exploring themes of love, loss, and redemption in Victorian England.",
        "Comfortable running shoes with responsive cushioning and breathable upper.",
        "Smart home speaker with voice assistant and multi-room audio support.",
        "Stainless steel kitchen knife set with ergonomic handles and storage block."
    ]
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2", threshold: float = 0.15):
        self.model_name = model_name
        self.model = None
        self.threshold = threshold
        self.good_embeddings = None
        self.bad_embeddings = None
        
        if HAS_SENTENCE_TRANSFORMERS and SentenceTransformer:
            try:
                self.model = SentenceTransformer(model_name)
                # Pre-compute embeddings for known examples
                self._initialize_examples()
            except Exception:
                pass
    
    def _initialize_examples(self, good_examples: List[str] = None, bad_examples: List[str] = None):
        """Pre-compute embeddings for known good and bad examples."""
        if not self.model:
            return
        
        good = good_examples or self.DEFAULT_GOOD_EXAMPLES
        bad = bad_examples or self.DEFAULT_BAD_EXAMPLES
        
        try:
            self.good_embeddings = self.model.encode(good)
            self.bad_embeddings = self.model.encode(bad)
        except Exception:
            pass
    
    def add_domain_examples(self, good_examples: List[str] = None, bad_examples: List[str] = None):
        """Add domain-specific examples to improve detection."""
        if not self.model:
            return
        
        if good_examples:
            new_good = self.model.encode(good_examples)
            if self.good_embeddings is not None:
                self.good_embeddings = np.vstack([self.good_embeddings, new_good])
            else:
                self.good_embeddings = new_good
        
        if bad_examples:
            new_bad = self.model.encode(bad_examples)
            if self.bad_embeddings is not None:
                self.bad_embeddings = np.vstack([self.bad_embeddings, new_bad])
            else:
                self.bad_embeddings = new_bad
    
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity between two vectors."""
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    
    def validate_text(self, text: str) -> dict:
        """
        Validate a single text field against known good/bad examples.
        
        Returns:
            {
                "is_suspicious": bool,
                "issue_type": str or None,
                "confidence": float,
                "good_similarity": float,
                "bad_similarity": float
            }
        """
        if not self.model or self.good_embeddings is None or self.bad_embeddings is None:
            return {"is_suspicious": False, "issue_type": None, "confidence": 0.0}
        
        if not text or not str(text).strip():
            return {"is_suspicious": True, "issue_type": "EMPTY_CONTENT", "confidence": 1.0}
        
        try:
            text_embedding = self.model.encode([str(text)])[0]
            
            # Average similarity to good and bad examples
            good_sims = [self._cosine_similarity(text_embedding, g) for g in self.good_embeddings]
            bad_sims = [self._cosine_similarity(text_embedding, b) for b in self.bad_embeddings]
            
            avg_good = np.mean(good_sims)
            avg_bad = np.mean(bad_sims)
            max_bad = np.max(bad_sims)
            
            # Determine if suspicious
            # Flag if: closer to bad than good, OR very similar to a known bad example
            is_suspicious = (avg_bad > avg_good + self.threshold) or (max_bad > 0.7)
            
            # Determine issue type based on which bad example it's closest to
            issue_type = None
            if is_suspicious:
                closest_bad_idx = np.argmax(bad_sims)
                closest_bad = self.DEFAULT_BAD_EXAMPLES[closest_bad_idx] if closest_bad_idx < len(self.DEFAULT_BAD_EXAMPLES) else ""
                
                if "lorem ipsum" in closest_bad.lower() or "placeholder" in closest_bad.lower() or "tbd" in closest_bad.lower():
                    issue_type = "PLACEHOLDER_CONTENT"
                elif "captcha" in closest_bad.lower() or "verify" in closest_bad.lower() or "denied" in closest_bad.lower():
                    issue_type = "SCRAPE_ARTIFACT"
                elif "error" in closest_bad.lower() or "undefined" in closest_bad.lower():
                    issue_type = "ERROR_MESSAGE"
                elif "<" in closest_bad and ">" in closest_bad:
                    issue_type = "HTML_CONTAMINATION"
                else:
                    issue_type = "SUSPICIOUS_CONTENT"
            
            confidence = abs(avg_bad - avg_good) if is_suspicious else 0.0
            
            return {
                "is_suspicious": is_suspicious,
                "issue_type": issue_type,
                "confidence": float(min(confidence * 2, 1.0)),  # Scale to 0-1
                "good_similarity": float(avg_good),
                "bad_similarity": float(avg_bad)
            }
        except Exception:
            return {"is_suspicious": False, "issue_type": None, "confidence": 0.0}
    
    def validate_batch(self, texts: List[str], row_ids: List[int] = None) -> List[dict]:
        """Validate a batch of texts, returning issues found."""
        issues = []
        
        for i, text in enumerate(texts):
            result = self.validate_text(text)
            if result["is_suspicious"]:
                issue = {
                    "row_id": row_ids[i] if row_ids else i,
                    "type": result["issue_type"],
                    "confidence": result.get("confidence", 0.0),
                    "method": "embedding_similarity"
                }
                # Only include similarity scores if available
                if "good_similarity" in result:
                    issue["good_similarity"] = result["good_similarity"]
                if "bad_similarity" in result:
                    issue["bad_similarity"] = result["bad_similarity"]
                issues.append(issue)
        
        return issues


class DummyDriftDetector:
    """Placeholder when sentence-transformers is not available."""
    
    def __init__(self, *args, **kwargs):
        pass
    
    def compute_embeddings(self, texts):
        return None
    
    def set_baseline(self, texts):
        pass
    
    def detect_drift(self, current_texts, threshold=0.3):
        return {
            "error": "sentence-transformers not available",
            "drifted": False
        }


class DummySimilarityValidator:
    """Placeholder when sentence-transformers is not available."""
    
    def __init__(self, *args, **kwargs):
        pass
    
    def validate_text(self, text):
        return {"is_suspicious": False, "issue_type": None, "confidence": 0.0}
    
    def validate_batch(self, texts, row_ids=None):
        return []
    
    def add_domain_examples(self, good_examples=None, bad_examples=None):
        pass


# Export appropriate classes based on availability
if HAS_SENTENCE_TRANSFORMERS:
    DriftDetector = EmbeddingDriftDetector
    SimilarityValidator = EmbeddingSimilarityValidator
else:
    DriftDetector = DummyDriftDetector
    SimilarityValidator = DummySimilarityValidator
