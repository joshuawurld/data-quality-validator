#!/usr/bin/env python3
"""
Example: Run validation on test data.
"""
import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.pipeline import ValidationPipeline
from core.report import generate_text_report, generate_json_report


def main():
    """Run validation on e-commerce test data."""
    
    # Paths
    schema_path = project_root / "schemas" / "ecommerce_product" / "schema.json"
    data_path = project_root / "test_data" / "ecommerce_dirty.json"
    
    print(f"Schema: {schema_path}")
    print(f"Data: {data_path}")
    print()
    
    # Initialize pipeline
    pipeline = ValidationPipeline(str(schema_path))
    
    # Run validation (no baseline for this example)
    results = pipeline.validate_batch(str(data_path))
    
    # Generate reports
    text_report = generate_text_report(results, "ecommerce_product")
    print(text_report)
    
    # Summary
    summary = pipeline.get_summary()
    print("\n--- SUMMARY ---")
    for key, value in summary.items():
        print(f"{key}: {value}")
    
    # Optionally save JSON report
    json_report = generate_json_report(results, "ecommerce_product")
    output_path = project_root / "validation_report.json"
    with open(output_path, 'w') as f:
        json.dump(json_report, f, indent=2, default=str)
    print(f"\nJSON report saved to: {output_path}")


if __name__ == "__main__":
    main()
