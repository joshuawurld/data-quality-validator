# books/rules.py
"""
Domain-specific validation rules for book data.
"""
from datetime import datetime

CURRENT_YEAR = datetime.now().year

# Field constraints
RULES = {
    "year_published": {
        "min": 1450,  # Gutenberg printing press
        "max": CURRENT_YEAR + 1
    },
    "price": {
        "min": 0.50,
        "max": 500,
        "typical_range": (5, 50)
    },
    "pages": {
        "min": 10,
        "max": 5000
    },
    "rating": {
        "min": 0,
        "max": 5
    }
}

# Patterns for detection
PLACEHOLDER_AUTHORS = ["Unknown", "N/A", "TBD", "Anonymous", "Author"]
PLACEHOLDER_TITLES = ["Title", "Book Title", "Product Title", "Untitled", ""]

# ISBN validation regex
ISBN_PATTERN = r"^(\d{10}|\d{13})$"

# Cross-field rules
def validate_rating_consistency(row: dict) -> list:
    """Check rating/rating_count consistency."""
    issues = []
    rating = row.get("rating")
    rating_count = row.get("rating_count", 0)
    
    if rating_count == 0 and rating and rating > 0:
        issues.append({
            "type": "CROSS_FIELD",
            "field": "rating",
            "message": f"Rating {rating} exists but rating_count is 0"
        })
    
    return issues
