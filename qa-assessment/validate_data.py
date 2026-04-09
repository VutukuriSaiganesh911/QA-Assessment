"""
Task 6 — Data Validation Script
Validates the Brazilian E-commerce Kaggle dataset for:
  1. Missing users (orders with no matching customer)
  2. Missing payments (orders with no payment record)
  3. Duplicate order IDs
  4. Negative or null payment values
  5. Sample dataset userId:3 inconsistency (from assessment brief)
  6. Cross-service check: do dataset userIds exist in ReqRes?

Usage:
    python validate_data.py                     # expects files in ./data/
    python validate_data.py --data-dir /path    # custom data directory
    python validate_data.py --sample-only       # run only with sample data (no CSV needed)

Output:
    Console report + reports/validation_report.txt
"""

import os
import sys
import json
import argparse
import logging
import requests
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("DataValidation")
logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    level=logging.INFO
)

# ─── Attempt pandas import ────────────────────────────────────────────────────
try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    logger.warning("pandas not installed — using built-in CSV module as fallback")
    import csv


# ─── Sample dataset from assessment brief ─────────────────────────────────────
SAMPLE_DATASET = {
    "users": [
        {"id": 1, "email": "test1@test.com", "country": "IE"},
        {"id": 2, "email": "test2@test.com", "country": "US"},
    ],
    "orders": [
        {"id": 101, "userId": 1, "amount": 100.0},
        {"id": 102, "userId": 3, "amount": 200.0},   # userId:3 does NOT exist
    ]
}


# ─── Validation result collector ─────────────────────────────────────────────
class ValidationReport:
    def __init__(self):
        self.checks      = []
        self.issues      = []
        self.total_rows  = {}
        self.start_time  = datetime.now()

    def add_check(self, name: str, passed: bool, detail: str = ""):
        status = "✓ PASS" if passed else "✗ FAIL"
        self.checks.append({"name": name, "passed": passed, "detail": detail})
        logger.info(f"  [{status}] {name}" + (f": {detail}" if detail else ""))

    def add_issue(self, severity: str, issue: str, rows=None):
        entry = {"severity": severity, "issue": issue, "rows": rows or []}
        self.issues.append(entry)
        logger.warning(f"  [{severity}] {issue}" + (f" — {len(rows)} affected rows" if rows else ""))

    def summary(self) -> str:
        elapsed = (datetime.now() - self.start_time).total_seconds()
        passed  = sum(1 for c in self.checks if c["passed"])
        failed  = sum(1 for c in self.checks if not c["passed"])
        highs   = [i for i in self.issues if i["severity"] == "HIGH"]
        mediums = [i for i in self.issues if i["severity"] == "MEDIUM"]
        lows    = [i for i in self.issues if i["severity"] == "LOW"]

        lines = [
            "",
            "=" * 60,
            "  DATA VALIDATION REPORT",
            f"  Generated: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"  Duration:  {elapsed:.1f}s",
            "=" * 60,
            "",
            "  CHECKS:",
            f"    Passed : {passed}",
            f"    Failed : {failed}",
            f"    Total  : {len(self.checks)}",
            "",
            "  ISSUES FOUND:",
            f"    HIGH   : {len(highs)}",
            f"    MEDIUM : {len(mediums)}",
            f"    LOW    : {len(lows)}",
        ]

        if self.total_rows:
            lines += ["", "  DATASET SIZES:"]
            for name, count in self.total_rows.items():
                lines.append(f"    {name:<30}: {count:,} rows")

        if self.issues:
            lines += ["", "  ISSUE DETAILS:"]
            for i in self.issues:
                lines.append(f"    [{i['severity']}] {i['issue']}")
                if i["rows"]:
                    for r in i["rows"][:5]:
                        lines.append(f"          → {r}")
                    if len(i["rows"]) > 5:
                        lines.append(f"          ... and {len(i['rows'])-5} more")

        lines += ["", "=" * 60]
        return "\n".join(lines)


# ─── Sample dataset validation ────────────────────────────────────────────────

def validate_sample_dataset(report: ValidationReport):
    """
    Validates the sample dataset from the assessment brief.
    Key scenario: userId:3 in orders does NOT exist in users list.
    """
    logger.info("\n📋 Validating sample dataset from assessment brief...")

    users  = SAMPLE_DATASET["users"]
    orders = SAMPLE_DATASET["orders"]
    report.total_rows["sample_users"]  = len(users)
    report.total_rows["sample_orders"] = len(orders)

    user_ids  = {u["id"] for u in users}
    order_ids = {o["id"] for o in orders}

    # Check 1: No duplicate order IDs
    report.add_check(
        "Sample: No duplicate order IDs",
        len(order_ids) == len(orders),
        f"{len(orders)} orders, {len(order_ids)} unique IDs"
    )

    # Check 2: All orders have positive amounts
    zero_amounts = [o for o in orders if o.get("amount", 0) <= 0]
    report.add_check(
        "Sample: All order amounts > 0",
        len(zero_amounts) == 0,
        f"{len(zero_amounts)} orders with zero/negative amount"
    )

    # Check 3: userId references in orders exist in users — KEY CHECK
    orphan_orders = []
    for order in orders:
        uid = order["userId"]
        if uid not in user_ids:
            orphan_orders.append(
                f"order_id={order['id']} references userId={uid} — user NOT in dataset"
            )

    report.add_check(
        "Sample: All order userIds exist in users",
        len(orphan_orders) == 0,
        f"{len(orphan_orders)} orphan order(s) detected"
    )

    if orphan_orders:
        report.add_issue(
            "HIGH",
            "DATA INCONSISTENCY: Orders reference userId that does not exist",
            orphan_orders
        )

    # Check 4: Cross-service check — do userIds exist in ReqRes?
    logger.info("  Cross-service check: verifying userIds against ReqRes API...")
    cross_service_issues = []
    for uid in user_ids:
        try:
            resp = requests.get(f"https://reqres.in/api/users/{uid}", timeout=8)
            if resp.status_code == 404:
                cross_service_issues.append(
                    f"userId={uid} exists in sample dataset but NOT in ReqRes User Service"
                )
        except requests.exceptions.RequestException as e:
            logger.warning(f"  Could not reach ReqRes for userId={uid}: {e}")

    report.add_check(
        "Sample: UserIds match ReqRes User Service",
        len(cross_service_issues) == 0,
        f"{len(cross_service_issues)} cross-service mismatch(es)"
    )
    if cross_service_issues:
        report.add_issue("MEDIUM", "Cross-service userId mismatch", cross_service_issues)


# ─── Kaggle CSV validation ─────────────────────────────────────────────────────

def load_csv_pandas(path: str):
    return pd.read_csv(path)


def load_csv_builtin(path: str) -> list:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def validate_kaggle_dataset(data_dir: str, report: ValidationReport):
    """Validates the full Kaggle Brazilian E-commerce CSV files."""
    data_path = Path(data_dir)

    orders_path   = data_path / "olist_orders_dataset.csv"
    customers_path = data_path / "olist_customers_dataset.csv"
    payments_path  = data_path / "olist_order_payments_dataset.csv"

    missing = [p for p in [orders_path, customers_path, payments_path] if not p.exists()]
    if missing:
        logger.warning(f"Missing CSV files: {[str(m) for m in missing]}")
        logger.warning("Skipping Kaggle dataset validation — download from:")
        logger.warning("https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce")
        report.add_check("Kaggle CSV files present", False, f"Missing: {[m.name for m in missing]}")
        return

    logger.info("\n📦 Validating Kaggle Brazilian E-commerce dataset...")

    if PANDAS_AVAILABLE:
        orders    = load_csv_pandas(str(orders_path))
        customers = load_csv_pandas(str(customers_path))
        payments  = load_csv_pandas(str(payments_path))
        _validate_with_pandas(orders, customers, payments, report)
    else:
        orders    = load_csv_builtin(str(orders_path))
        customers = load_csv_builtin(str(customers_path))
        payments  = load_csv_builtin(str(payments_path))
        _validate_with_builtin(orders, customers, payments, report)


def _validate_with_pandas(orders, customers, payments, report: ValidationReport):
    """Pandas-powered validation — fast for large datasets."""
    report.total_rows["kaggle_orders"]   = len(orders)
    report.total_rows["kaggle_customers"] = len(customers)
    report.total_rows["kaggle_payments"] = len(payments)

    logger.info(f"  Loaded: {len(orders):,} orders, {len(customers):,} customers, {len(payments):,} payments")

    # Check 1: Duplicate order IDs
    dup_orders = orders[orders.duplicated(subset=["order_id"], keep=False)]
    report.add_check(
        "Kaggle: No duplicate order_ids",
        len(dup_orders) == 0,
        f"{len(dup_orders)} duplicate rows found"
    )
    if not dup_orders.empty:
        report.add_issue("HIGH", "Duplicate order IDs found", dup_orders["order_id"].tolist()[:10])

    # Check 2: Every order has a matching customer
    order_customer_ids = set(orders["customer_id"].dropna())
    customer_ids       = set(customers["customer_id"].dropna())
    missing_customers  = order_customer_ids - customer_ids
    report.add_check(
        "Kaggle: All orders have matching customer",
        len(missing_customers) == 0,
        f"{len(missing_customers)} orders with no customer record"
    )
    if missing_customers:
        report.add_issue("HIGH", "Orders with no matching customer", list(missing_customers)[:10])

    # Check 3: Every order has at least one payment
    payment_order_ids  = set(payments["order_id"].dropna())
    orders_no_payment  = set(orders["order_id"].dropna()) - payment_order_ids
    report.add_check(
        "Kaggle: All orders have payment record",
        len(orders_no_payment) == 0,
        f"{len(orders_no_payment)} orders with no payment"
    )
    if orders_no_payment:
        report.add_issue("MEDIUM", "Orders missing payment records", list(orders_no_payment)[:10])

    # Check 4: No null payment values
    null_payments = payments[payments["payment_value"].isnull()]
    report.add_check(
        "Kaggle: No null payment values",
        len(null_payments) == 0,
        f"{len(null_payments)} null payment values"
    )

    # Check 5: No negative payment values
    if "payment_value" in payments.columns:
        neg_payments = payments[pd.to_numeric(payments["payment_value"], errors="coerce") < 0]
        report.add_check(
            "Kaggle: No negative payment values",
            len(neg_payments) == 0,
            f"{len(neg_payments)} negative payment values"
        )
        if not neg_payments.empty:
            report.add_issue("MEDIUM", "Negative payment values", neg_payments["order_id"].tolist()[:5])

    # Check 6: Null order status
    if "order_status" in orders.columns:
        null_status = orders[orders["order_status"].isnull()]
        report.add_check(
            "Kaggle: No null order_status",
            len(null_status) == 0,
            f"{len(null_status)} orders with null status"
        )

    # Check 7: Orphan payments (payment with no order)
    orphan_payments = payment_order_ids - set(orders["order_id"].dropna())
    report.add_check(
        "Kaggle: No orphan payments (payments with no order)",
        len(orphan_payments) == 0,
        f"{len(orphan_payments)} payments with no matching order"
    )
    if orphan_payments:
        report.add_issue("LOW", "Orphan payment records", list(orphan_payments)[:5])


def _validate_with_builtin(orders, customers, payments, report: ValidationReport):
    """Fallback validation using Python's built-in csv module."""
    report.total_rows["kaggle_orders"]    = len(orders)
    report.total_rows["kaggle_customers"] = len(customers)
    report.total_rows["kaggle_payments"]  = len(payments)

    logger.info(f"  Loaded: {len(orders):,} orders, {len(customers):,} customers, {len(payments):,} payments")

    order_ids    = [r.get("order_id") for r in orders]
    customer_ids = {r.get("customer_id") for r in customers}
    payment_ids  = {r.get("order_id") for r in payments}

    # Duplicates
    dup_orders = len(order_ids) - len(set(order_ids))
    report.add_check("Kaggle: No duplicate order_ids", dup_orders == 0, f"{dup_orders} duplicates")

    # Missing customers
    missing_cust = [r["customer_id"] for r in orders if r.get("customer_id") not in customer_ids]
    report.add_check("Kaggle: All orders have matching customer", len(missing_cust) == 0, f"{len(missing_cust)} missing")

    # Missing payments
    no_pay = [r["order_id"] for r in orders if r.get("order_id") not in payment_ids]
    report.add_check("Kaggle: All orders have payment record", len(no_pay) == 0, f"{len(no_pay)} missing")

    # Null payment values
    null_pay = [r for r in payments if not r.get("payment_value")]
    report.add_check("Kaggle: No null payment values", len(null_pay) == 0, f"{len(null_pay)} null values")

    if missing_cust:
        report.add_issue("HIGH", "Orders missing customer records", missing_cust[:10])
    if no_pay:
        report.add_issue("MEDIUM", "Orders missing payment records", no_pay[:10])


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="QA Assessment Data Validation Script")
    parser.add_argument("--data-dir",    default="data",  help="Directory containing Kaggle CSV files")
    parser.add_argument("--sample-only", action="store_true", help="Only validate sample dataset")
    parser.add_argument("--output",      default="reports/validation_report.txt", help="Output report path")
    args = parser.parse_args()

    report = ValidationReport()

    # Always validate the sample dataset
    validate_sample_dataset(report)

    # Validate full Kaggle dataset if available
    if not args.sample_only:
        validate_kaggle_dataset(args.data_dir, report)

    # Print and save report
    summary = report.summary()
    print(summary)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        f.write(summary)
    logger.info(f"\n✓ Report saved to {args.output}")

    # Exit code: 0 if no HIGH issues, 1 if any HIGH issues found
    high_issues = [i for i in report.issues if i["severity"] == "HIGH"]
    sys.exit(1 if high_issues else 0)


if __name__ == "__main__":
    main()
