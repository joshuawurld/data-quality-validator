# ecommerce_product/rules.py
"""
Domain-specific validation rules for e-commerce product data.
"""

# Field constraints
RULES = {
    "price": {
        "min": 0.01,
        "max": 50000,
        "category_ranges": {
            "Laptops": {"min": 150, "max": 5000},
            "Desktops": {"min": 200, "max": 8000},
            "Tablets": {"min": 100, "max": 2000},
            "Monitors": {"min": 50, "max": 3000},
            "Accessories": {"min": 1, "max": 500}
        }
    },
    "ram_gb": {
        "allowed_values": [4, 8, 16, 32, 64, 128]
    },
    "storage_gb": {
        "min": 32,
        "max": 8000
    },
    "rating": {
        "min": 0,
        "max": 5
    }
}

# Known valid brands
KNOWN_BRANDS = [
    "Apple", "Dell", "HP", "Lenovo", "Asus", "Acer", 
    "Microsoft", "Samsung", "MSI", "Razer", "LG", "Sony"
]

# Placeholder patterns
PLACEHOLDER_BRANDS = ["N/A", "Unknown", "TBD", "Brand", ""]
PLACEHOLDER_TITLES = ["Product Title", "Title", "Untitled", ""]

# URL patterns
IMAGE_URL_PATTERN = r"^https?://.*\.(jpg|jpeg|png|webp|gif)(\?.*)?$"
PRODUCT_URL_PATTERN = r"^https?://.*"

# Cross-field rules
def validate_stock_consistency(row: dict) -> list:
    """Check in_stock/stock_count consistency."""
    issues = []
    in_stock = row.get("in_stock")
    stock_count = row.get("stock_count")
    
    if in_stock and stock_count == 0:
        issues.append({
            "type": "CROSS_FIELD",
            "field": "stock_count",
            "message": "in_stock is True but stock_count is 0"
        })
    
    return issues


def validate_price_discount(row: dict) -> list:
    """Check original_price > price for discounts."""
    issues = []
    price = row.get("price")
    original_price = row.get("original_price")
    
    if price and original_price and original_price < price:
        issues.append({
            "type": "CROSS_FIELD",
            "field": "original_price",
            "message": f"original_price ({original_price}) is less than price ({price})"
        })
    
    return issues


def validate_laptop_specs(row: dict) -> list:
    """Check laptops have required specs."""
    issues = []
    category = row.get("category")
    
    if category == "Laptops":
        if not row.get("ram_gb"):
            issues.append({
                "type": "CROSS_FIELD",
                "field": "ram_gb",
                "message": "Laptop missing ram_gb specification"
            })
        if not row.get("storage_gb"):
            issues.append({
                "type": "CROSS_FIELD",
                "field": "storage_gb",
                "message": "Laptop missing storage_gb specification"
            })
    
    return issues
