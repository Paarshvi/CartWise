import argparse
from pathlib import Path

import pandas as pd
from pymongo import UpdateOne

from backend.app.database.connection import db
from ml.price_engine import build_price_catalog


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CANONICAL_CSV = PROJECT_ROOT / "data/processed/canonical_products.csv"


def clean_value(value):
    """Convert pandas/numpy missing values and scalars to Mongo-safe values."""

    if isinstance(value, (list, tuple, dict)):
        return value

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value


def clean_records(df):
    """Convert a DataFrame into MongoDB-compatible dictionaries."""

    records = []

    for record in df.to_dict(orient="records"):
        cleaned = {
            key: clean_value(value)
            for key, value in record.items()
        }
        records.append(cleaned)

    return records


def load_canonical_products():
    """Load and validate the frozen canonical product catalogue."""

    df = pd.read_csv(CANONICAL_CSV)

    if "canonical_product_id" not in df.columns:
        raise ValueError("Canonical catalogue has no canonical_product_id.")

    if df["canonical_product_id"].isna().any():
        raise ValueError("Canonical catalogue contains missing product IDs.")

    if df["canonical_product_id"].duplicated().any():
        raise ValueError("Canonical catalogue contains duplicate product IDs.")

    return clean_records(df)


def load_product_listings(valid_canonical_ids):
    """Load retailer listings and validate canonical product references."""

    df = build_price_catalog()

    records = clean_records(df)

    invalid_mappings = []

    for record in records:
        canonical_id = record.get("canonical_product_id")

        if canonical_id and canonical_id not in valid_canonical_ids:
            invalid_mappings.append({
                "platform": record.get("platform"),
                "product_id": record.get("product_id"),
                "invalid_canonical_product_id": canonical_id,
            })
            record["canonical_product_id"] = None

        if not record.get("platform") or not record.get("product_id"):
            raise ValueError(
                "A listing is missing platform or product_id."
            )

    keys = [
        (record["platform"], record["product_id"])
        for record in records
    ]

    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate (platform, product_id) listing keys found.")

    return records, invalid_mappings


def existing_product_ids():
    return set(
        db.products.distinct("canonical_product_id")
    )


def existing_listing_keys():
    return {
        (record["platform"], record["product_id"])
        for record in db.product_listings.find(
            {},
            {"_id": 0, "platform": 1, "product_id": 1}
        )
        if record.get("platform") and record.get("product_id")
    }


def build_operations(records, collection_type):
    """Build idempotent upsert operations."""

    operations = []

    for record in records:
        if collection_type == "products":
            query = {
                "canonical_product_id": record["canonical_product_id"]
            }
        else:
            query = {
                "platform": record["platform"],
                "product_id": record["product_id"],
            }

        operations.append(
            UpdateOne(
                query,
                {"$set": record},
                upsert=True
            )
        )

    return operations


def import_products(apply=False):
    print("\nLoading canonical products...")
    canonical_records = load_canonical_products()

    valid_canonical_ids = {
        record["canonical_product_id"]
        for record in canonical_records
    }

    print("Loading retailer listings...")
    listing_records, invalid_mappings = load_product_listings(
        valid_canonical_ids
    )

    existing_products = existing_product_ids()
    existing_listings = existing_listing_keys()

    new_products = sum(
        record["canonical_product_id"] not in existing_products
        for record in canonical_records
    )
    updated_products = len(canonical_records) - new_products

    new_listings = sum(
        (record["platform"], record["product_id"]) not in existing_listings
        for record in listing_records
    )
    updated_listings = len(listing_records) - new_listings

    print("\n========== IMPORT SUMMARY ==========")

    print("\nCanonical products")
    print("Total:", len(canonical_records))
    print("New:", new_products)
    print("Existing to update:", updated_products)

    print("\nProduct listings")
    print("Total:", len(listing_records))
    print("New:", new_listings)
    print("Existing to update:", updated_listings)

    print("\nCanonical mapping validation")
    print("Valid canonical IDs:", len(valid_canonical_ids))
    print("Invalid mappings rejected:", len(invalid_mappings))

    for mapping in invalid_mappings[:5]:
        print("Rejected:", mapping)

    print("\nPrice history")
    print("Writes: 0 (awaiting verified observation timestamps)")

    if not apply:
        print("\nDRY RUN ONLY — no database records were changed.")
        print("Run with --apply to perform the upserts.")
        return

    print("\nApplying upserts...")

    product_operations = build_operations(
        canonical_records,
        "products"
    )
    listing_operations = build_operations(
        listing_records,
        "product_listings"
    )

    if product_operations:
        product_result = db.products.bulk_write(
            product_operations,
            ordered=False
        )
        print("\nProducts write result:")
        print("Inserted:", product_result.upserted_count)
        print("Updated:", product_result.modified_count)

    if listing_operations:
        listing_result = db.product_listings.bulk_write(
            listing_operations,
            ordered=False
        )
        print("\nListings write result:")
        print("Inserted:", listing_result.upserted_count)
        print("Updated:", listing_result.modified_count)

    print("\nImport completed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually write records to MongoDB. Without this, only dry-run."
    )

    args = parser.parse_args()
    import_products(apply=args.apply)