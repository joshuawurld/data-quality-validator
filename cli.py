#!/usr/bin/env python3
"""
Data Quality Validator CLI

A command-line tool for validating web-scraped data against schemas
and detecting data quality issues.

Usage:
    python cli.py validate schemas/books/schema.json test_data/books_dirty.json
    python cli.py validate schemas/ecommerce_product/schema.json test_data/ecommerce_dirty.json --verbose
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from core.pipeline import ValidationPipeline
from core.taxonomy import IssueCategory, IssueSeverity


# =============================================================================
# COLOURS FOR TERMINAL OUTPUT
# =============================================================================

class Colors:
    """ANSI colour codes for terminal output."""
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RESET = '\033[0m'
    
    @classmethod
    def disable(cls):
        """Disable colours (for non-TTY output)."""
        cls.RED = ''
        cls.GREEN = ''
        cls.YELLOW = ''
        cls.BLUE = ''
        cls.MAGENTA = ''
        cls.CYAN = ''
        cls.WHITE = ''
        cls.BOLD = ''
        cls.DIM = ''
        cls.RESET = ''


# =============================================================================
# REPORT FORMATTING
# =============================================================================

def print_header(text: str):
    """Print a section header."""
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{text}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*60}{Colors.RESET}")


def print_subheader(text: str):
    """Print a subsection header."""
    print(f"\n{Colors.BOLD}{text}{Colors.RESET}")
    print(f"{Colors.DIM}{'-'*40}{Colors.RESET}")


def severity_color(severity: str) -> str:
    """Get colour for severity level."""
    colors = {
        'error': Colors.RED,
        'warning': Colors.YELLOW,
        'info': Colors.BLUE
    }
    return colors.get(severity.lower(), Colors.WHITE)


def format_issue(issue: dict, verbose: bool = False) -> str:
    """Format a single issue for display."""
    issue_type = issue.get('type', 'UNKNOWN')
    field = issue.get('field', '-')
    row_id = issue.get('row_id', '-')
    message = issue.get('message', 'No message')
    
    # Determine severity colour
    severity = issue.get('severity', 'warning').lower()
    color = severity_color(severity)
    
    if verbose:
        return f"  {color}[{issue_type}]{Colors.RESET} Row {row_id}, Field '{field}': {message}"
    else:
        return f"  {color}•{Colors.RESET} {issue_type}: {message}"


def print_summary_box(title: str, stats: dict):
    """Print a summary statistics box."""
    print(f"\n┌{'─'*50}┐")
    print(f"│ {Colors.BOLD}{title:<48}{Colors.RESET} │")
    print(f"├{'─'*50}┤")
    
    for key, value in stats.items():
        # Colour code based on key
        if 'error' in key.lower():
            val_str = f"{Colors.RED}{value}{Colors.RESET}"
        elif 'warning' in key.lower():
            val_str = f"{Colors.YELLOW}{value}{Colors.RESET}"
        elif value == 0:
            val_str = f"{Colors.GREEN}{value}{Colors.RESET}"
        else:
            val_str = str(value)
        
        print(f"│ {key:<30} {val_str:>17} │")
    
    print(f"└{'─'*50}┘")


def generate_report(results: dict, schema: dict, verbose: bool = False) -> dict:
    """Generate a structured report from validation results."""
    
    # Count issues by type
    issue_counts = defaultdict(int)
    issues_by_severity = defaultdict(list)
    issues_by_field = defaultdict(list)
    
    # Process rule violations
    for issue in results.get('rule_violations', []):
        issue_type = issue.get('type', 'UNKNOWN')
        issue_counts[issue_type] += 1
        severity = issue.get('severity', 'warning')
        issues_by_severity[severity].append(issue)
        
        field = issue.get('field', 'unknown')
        issues_by_field[field].append(issue)
    
    # Process pattern issues (L6)
    for issue in results.get('pattern_issues', []):
        issue_type = issue.get('type', 'PATTERN')
        issue_counts[issue_type] += 1
        issues_by_severity['warning'].append(issue)
        
        field = issue.get('field', 'unknown')
        issues_by_field[field].append(issue)
    
    # Process semantic issues (L7-L8)
    for issue in results.get('semantic_issues', []):
        issue_type = issue.get('issue', ['SEMANTIC'])[0] if isinstance(issue.get('issue'), list) else 'SEMANTIC'
        issue_counts[issue_type] += 1
        issues_by_severity['warning'].append(issue)
    
    # Process stat anomalies
    for anomaly in results.get('stat_anomalies', []):
        issue_counts[anomaly.get('type', 'STAT_ANOMALY')] += 1
        issues_by_severity['warning'].append(anomaly)
    
    return {
        'total_issues': sum(issue_counts.values()),
        'issue_counts': dict(issue_counts),
        'by_severity': {k: len(v) for k, v in issues_by_severity.items()},
        'by_field': {k: len(v) for k, v in issues_by_field.items()},
        'errors': len(issues_by_severity.get('error', [])),
        'warnings': len(issues_by_severity.get('warning', [])),
        'batch_stats': results.get('batch_stats', {}),
        'suspicious_rows': len(results.get('suspicious_rows', [])),
        'pattern_issues': len(results.get('pattern_issues', [])),
        'drift_detected': any(
            r.get('drifted', False) 
            for r in results.get('drift_report', {}).values()
        )
    }


# =============================================================================
# MAIN VALIDATION COMMAND
# =============================================================================

def cmd_validate(args):
    """Run validation on a data file."""
    
    schema_path = Path(args.schema)
    data_path = Path(args.data)
    
    # Check files exist
    if not schema_path.exists():
        print(f"{Colors.RED}Error: Schema file not found: {schema_path}{Colors.RESET}")
        sys.exit(1)
    
    if not data_path.exists():
        print(f"{Colors.RED}Error: Data file not found: {data_path}{Colors.RESET}")
        sys.exit(1)
    
    # Load schema for display
    with open(schema_path) as f:
        schema = json.load(f)
    
    domain = schema.get('domain', 'unknown')
    
    # Print header
    print_header(f"Data Quality Validator")
    print(f"\n{Colors.DIM}Schema:{Colors.RESET}  {schema_path}")
    print(f"{Colors.DIM}Data:{Colors.RESET}    {data_path}")
    print(f"{Colors.DIM}Domain:{Colors.RESET}  {domain}")
    print(f"{Colors.DIM}Time:{Colors.RESET}    {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Run validation
    print_subheader("Running Validation Pipeline")
    
    try:
        enable_ml = getattr(args, 'ml', False)
        pipeline = ValidationPipeline(str(schema_path), enable_ml=enable_ml)
        results = pipeline.validate_batch(str(data_path))
    except Exception as e:
        print(f"{Colors.RED}Error during validation: {e}{Colors.RESET}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)
    
    # Generate report
    report = generate_report(results, schema, args.verbose)
    
    # Print summary
    print_summary_box("Validation Summary", {
        "Total Rows": results.get('batch_stats', {}).get('row_count', 0),
        "Total Issues": report['total_issues'],
        "Errors": report['errors'],
        "Warnings": report['warnings'],
        "Pattern Issues (L6)": report['pattern_issues'],
        "Suspicious Rows": report['suspicious_rows'],
        "Drift Detected": "Yes" if report['drift_detected'] else "No"
    })
    
    # Print issues by type
    if report['issue_counts']:
        print_subheader("Issues by Type")
        for issue_type, count in sorted(report['issue_counts'].items(), key=lambda x: -x[1]):
            color = Colors.RED if count > 5 else Colors.YELLOW if count > 0 else Colors.GREEN
            print(f"  {color}{issue_type:<30}{Colors.RESET} {count:>5}")
    
    # Print issues by field
    if report['by_field'] and args.verbose:
        print_subheader("Issues by Field")
        for field, count in sorted(report['by_field'].items(), key=lambda x: -x[1]):
            print(f"  {field:<30} {count:>5}")
    
    # Print detailed issues
    if args.verbose:
        if results.get('rule_violations'):
            print_subheader(f"Rule Violations ({len(results['rule_violations'])})")
            for issue in results['rule_violations'][:20]:  # Limit to 20
                print(format_issue(issue, verbose=True))
            if len(results['rule_violations']) > 20:
                print(f"  {Colors.DIM}... and {len(results['rule_violations']) - 20} more{Colors.RESET}")
        
        if results.get('semantic_issues'):
            print_subheader(f"Semantic Issues - L7 ({len(results['semantic_issues'])})")
            for issue in results['semantic_issues'][:10]:
                row_id = issue.get('row_id', '?')
                field = issue.get('field', '?')
                issue_type = issue.get('type', 'SUSPICIOUS')
                confidence = issue.get('confidence', 0)
                method = issue.get('method', 'unknown')
                print(f"  {Colors.CYAN}[{issue_type}]{Colors.RESET} Row {row_id}, '{field}' (conf: {confidence:.2f}, {method})")
        
        if results.get('pattern_issues'):
            print_subheader(f"Pattern Issues - L6 ({len(results['pattern_issues'])})")
            for issue in results['pattern_issues'][:15]:
                row_id = issue.get('row_id', '?')
                field = issue.get('field', '?')
                issue_type = issue.get('type', 'PATTERN')
                value = issue.get('value', '')[:50]
                print(f"  {Colors.MAGENTA}[{issue_type}]{Colors.RESET} Row {row_id}, '{field}': {value}")
            if len(results['pattern_issues']) > 15:
                print(f"  {Colors.DIM}... and {len(results['pattern_issues']) - 15} more{Colors.RESET}")
        
        if results.get('stat_anomalies'):
            print_subheader(f"Statistical Anomalies ({len(results['stat_anomalies'])})")
            for anomaly in results['stat_anomalies']:
                print(f"  {Colors.BLUE}•{Colors.RESET} {anomaly.get('message', anomaly)}")
    
    # Print batch stats if requested
    if args.stats:
        print_subheader("Batch Statistics")
        batch_stats = results.get('batch_stats', {})
        print(f"  Row count: {batch_stats.get('row_count', 0)}")
        
        for col, stats in batch_stats.get('columns', {}).items():
            null_pct = stats.get('null_pct', 0)
            null_color = Colors.RED if null_pct > 10 else Colors.YELLOW if null_pct > 0 else Colors.GREEN
            print(f"\n  {Colors.BOLD}{col}{Colors.RESET}")
            print(f"    Null %: {null_color}{null_pct:.1f}%{Colors.RESET}")
            if 'mean' in stats:
                print(f"    Mean: {stats['mean']:.2f}, Std: {stats.get('std', 0):.2f}")
            if 'unique_count' in stats:
                print(f"    Unique values: {stats['unique_count']}")
    
    # Save JSON output if requested
    if args.output:
        output_path = Path(args.output)
        json_report = {
            "metadata": {
                "schema": str(schema_path),
                "data": str(data_path),
                "domain": domain,
                "timestamp": datetime.now().isoformat(),
                "validator_version": "0.1.0"
            },
            "summary": {
                "total_rows": results.get('batch_stats', {}).get('row_count', 0),
                "total_issues": report['total_issues'],
                "errors": report['errors'],
                "warnings": report['warnings'],
                "pattern_issues": report['pattern_issues'],
                "suspicious_rows": report['suspicious_rows'],
                "drift_detected": report['drift_detected']
            },
            "issues": {
                "rule_violations": results.get('rule_violations', []),
                "pattern_issues": results.get('pattern_issues', []),
                "semantic_issues": results.get('semantic_issues', []),
                "stat_anomalies": results.get('stat_anomalies', [])
            },
            "statistics": results.get('batch_stats', {}),
            "issue_counts": report['issue_counts'],
            "issues_by_field": report['by_field']
        }
        
        with open(output_path, 'w') as f:
            json.dump(json_report, f, indent=2, default=str)
        print(f"\n{Colors.GREEN}✓ Report saved to: {output_path}{Colors.RESET}")
    
    # Save baseline if requested
    if args.baseline and args.baseline.endswith('.json'):
        baseline_path = Path(args.baseline)
        baseline_data = {
            "domain": domain,
            "created_at": datetime.now().isoformat(),
            "batch_stats": results.get('batch_stats', {})
        }
        
        with open(baseline_path, 'w') as f:
            json.dump(baseline_data, f, indent=2, default=str)
        print(f"{Colors.GREEN}✓ Baseline saved to: {baseline_path}{Colors.RESET}")
    
    # Final verdict
    print_header("Result")
    if report['errors'] > 0:
        print(f"\n{Colors.RED}{Colors.BOLD}✗ FAILED{Colors.RESET} - {report['errors']} error(s) found")
        sys.exit(1)
    elif report['warnings'] > 0:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠ PASSED WITH WARNINGS{Colors.RESET} - {report['warnings']} warning(s)")
        sys.exit(0)
    else:
        print(f"\n{Colors.GREEN}{Colors.BOLD}✓ PASSED{Colors.RESET} - No issues found")
        sys.exit(0)


def cmd_info(args):
    """Show info about a schema."""
    schema_path = Path(args.schema)
    
    if not schema_path.exists():
        print(f"{Colors.RED}Error: Schema file not found: {schema_path}{Colors.RESET}")
        sys.exit(1)
    
    with open(schema_path) as f:
        schema = json.load(f)
    
    print_header(f"Schema: {schema.get('domain', 'unknown')}")
    print(f"\n{schema.get('description', 'No description')}")
    
    print_subheader("Fields")
    for field_name, field_schema in schema.get('fields', {}).items():
        required = "required" if field_schema.get('required') else "optional"
        field_type = field_schema.get('type', 'any')
        print(f"  {Colors.BOLD}{field_name:<25}{Colors.RESET} {field_type:<12} ({required})")
    
    if schema.get('cross_field_rules'):
        print_subheader("Cross-Field Rules")
        for rule in schema['cross_field_rules']:
            print(f"  • {rule.get('description', rule.get('rule'))}")


# =============================================================================
# CLI SETUP
# =============================================================================

def main():
    """Main entry point."""
    
    # Check if stdout is a TTY, disable colours if not
    if not sys.stdout.isatty():
        Colors.disable()
    
    parser = argparse.ArgumentParser(
        description="Data Quality Validator - Catch issues traditional tools miss",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py validate schemas/books/schema.json test_data/books_dirty.json
  python cli.py validate schemas/books/schema.json test_data/books_dirty.json --verbose
  python cli.py validate schemas/books/schema.json test_data/books_dirty.json --stats
  python cli.py info schemas/books/schema.json
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Validate command
    validate_parser = subparsers.add_parser('validate', help='Validate a data file against a schema')
    validate_parser.add_argument('schema', help='Path to schema JSON file')
    validate_parser.add_argument('data', help='Path to data JSON file')
    validate_parser.add_argument('-v', '--verbose', action='store_true', help='Show detailed issue list')
    validate_parser.add_argument('-s', '--stats', action='store_true', help='Show batch statistics')
    validate_parser.add_argument('--ml', action='store_true', help='Enable ML-based validation (L5 drift, L7 similarity)')
    validate_parser.add_argument('--baseline', help='Path to baseline stats file for comparison')
    validate_parser.add_argument('--output', '-o', help='Output report to JSON file')
    
    # Info command
    info_parser = subparsers.add_parser('info', help='Show schema information')
    info_parser.add_argument('schema', help='Path to schema JSON file')
    
    args = parser.parse_args()
    
    if args.command == 'validate':
        cmd_validate(args)
    elif args.command == 'info':
        cmd_info(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()
