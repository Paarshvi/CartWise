import pandas as pd
from pathlib import Path

try:
    from .price_engine import build_price_catalog
except ImportError:
    from price_engine import build_price_catalog


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MAIN_FILE = PROJECT_ROOT / "data/processed/cartwise_normalized.csv"

QUICKCOMMERCE_DIR = (
    PROJECT_ROOT / "data/processed/quickcommerce"
)

MANUAL_FILE = (
    PROJECT_ROOT / "data/raw/manual_catalogue/products.csv"
)


# --------------------------------------------------
# 2. REPORT HELPERS
# --------------------------------------------------

def print_section(title):
    print("\n" + "=" * 55)
    print(title)
    print("=" * 55)


def validate_source(label, df, required_columns, price_columns):

    print_section(label)

    print("Dataset shape:", df.shape)

    if df.empty:
        print("No product listings found.")
        return

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    print("\nMissing required columns:", missing_columns)

    # Missing product information
    for column in ["product_id", "product_name", "brand"]:
        if column in df.columns:
            print(
                f"Missing {column}:",
                df[column].isna().sum()
            )

    # Duplicate listing IDs
    if {"platform", "product_id"}.issubset(df.columns):
        duplicates = df.duplicated(
            subset=["platform", "product_id"]
        ).sum()

        print("Duplicate platform/product IDs:", duplicates)

    # Validate prices
    print("\nPrice validation:")

    for column in price_columns:

        if column not in df.columns:
            continue

        values = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        print(f"{column}:")
        print("  Missing or invalid:", values.isna().sum())
        print("  Zero or negative:", (values <= 0).sum())

    # Product names
    if "product_name" in df.columns:
        blank_names = (
            df["product_name"]
            .fillna("")
            .astype(str)
            .str.strip()
            .eq("")
            .sum()
        )

        print("\nBlank product names:", blank_names)

    # Quantity parsing
    if "quantity_value" in df.columns:
        print(
            "Unparsed quantities:",
            df["quantity_value"].isna().sum()
        )

    # Availability
    if "available" in df.columns:
        print("\nAvailability distribution:")
        print(df["available"].value_counts(dropna=False))

    elif "availability" in df.columns:
        print("\nAvailability distribution:")
        print(df["availability"].value_counts(dropna=False))

    # Platform distribution
    if "platform" in df.columns:
        print("\nProducts by platform:")
        print(df["platform"].value_counts())

    # Category distribution
    if "category" in df.columns:
        print("\nTop categories:")
        print(df["category"].value_counts().head(10))


# --------------------------------------------------
# 3. VALIDATE ALL INPUT SOURCES
# --------------------------------------------------

def validate_source_files():

    main_df = pd.read_csv(MAIN_FILE)

    validate_source(
        "MAIN PRODUCT CATALOGUE",
        main_df,
        [
            "product_id",
            "platform",
            "product_name",
            "mrp",
            "quantity",
            "normalized_name"
        ],
        ["mrp"]
    )

    quickcommerce_files = sorted(
        QUICKCOMMERCE_DIR.glob("*_normalized.csv")
    )

    for file in quickcommerce_files:

        df = pd.read_csv(file)

        validate_source(
            f"QUICKCOMMERCE: {file.name}",
            df,
            [
                "product_id",
                "platform",
                "product_name",
                "price",
                "mrp",
                "available",
                "quantity"
            ],
            ["price", "mrp"]
        )

    if MANUAL_FILE.exists():

        manual_df = pd.read_csv(MANUAL_FILE)

        validate_source(
            "MANUAL PRODUCT CATALOGUE",
            manual_df,
            [
                "canonical_product_id",
                "product_id",
                "platform",
                "product_name",
                "quantity",
                "mrp",
                "selling_price",
                "availability",
                "product_url"
            ],
            ["selling_price", "mrp"]
        )


# --------------------------------------------------
# 4. VALIDATE UNIFIED PRICE CATALOGUE
# --------------------------------------------------

def validate_purchase_readiness():

    print_section("UNIFIED PURCHASE-READINESS REPORT")

    df = build_price_catalog()

    df["price"] = pd.to_numeric(
        df["price"],
        errors="coerce"
    )

    eligible = df[
        (df["price"] > 0) &
        (df["available"].eq(True))
    ]

    print("\nTotal listings:", len(df))

    print(
        "Listings with actual selling prices:",
        df["price"].notna().sum()
    )

    print(
        "Listings with confirmed availability:",
        df["available"].eq(True).sum()
    )

    print(
        "Purchase-ready listings:",
        len(eligible)
    )

    print(
        "Listings without purchase-ready data:",
        len(df) - len(eligible)
    )

    print("\nPurchase-ready listings by platform:")

    print(
        eligible.groupby("platform")
        .size()
        .reindex(
            df["platform"].dropna().unique(),
            fill_value=0
        )
        .to_string()
    )

    print("\nPurchase-ready product sample:")

    columns = [
        "platform",
        "product_name",
        "price",
        "mrp",
        "available"
    ]

    print(
        eligible[columns]
        .head(20)
        .to_string(index=False)
    )

    if "canonical_product_id" in df.columns:

        print(
            "\nManual catalogue listings:",
            df["canonical_product_id"].notna().sum()
        )


# --------------------------------------------------
# 5. MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    print_section("CARTWISE DATA QUALITY VALIDATION")

    validate_source_files()

    validate_purchase_readiness()

    print_section("VALIDATION COMPLETE")