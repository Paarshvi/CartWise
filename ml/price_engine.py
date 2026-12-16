
import pandas as pd
from pathlib import Path
from hybrid_matching import prepare_matcher, match_products


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MAIN_DATA_PATH = (
    PROJECT_ROOT / "data/processed/cartwise_normalized.csv"
)

QUICKCOMMERCE_DIR = (
    PROJECT_ROOT / "data/processed/quickcommerce"
)


# --------------------------------------------------
# 2. LOAD PRODUCT DATA
# --------------------------------------------------

def load_product_data():

    main_df = pd.read_csv(MAIN_DATA_PATH)

    quickcommerce_files = list(
        QUICKCOMMERCE_DIR.glob("*_normalized.csv")
    )

    quickcommerce_dfs = [
        pd.read_csv(file)
        for file in quickcommerce_files
    ]

    print("Main dataset:", len(main_df), "listings")
    print(
        "QuickCommerce datasets:",
        len(quickcommerce_dfs)
    )

    return main_df, quickcommerce_dfs


# --------------------------------------------------
# 3. STANDARDIZE PRICE LISTINGS
# --------------------------------------------------

def build_price_listing(row, source):

    if source == "quickcommerce":

        price = row.get("price")
        mrp = row.get("mrp")
        available = row.get("available")
        eta = row.get("eta")
        inventory = row.get("inventory")

    else:

        # Existing dataset only contains MRP.
        # Do not treat MRP as actual selling price.

        price = None
        mrp = row.get("mrp")
        available = None
        eta = None
        inventory = None

    return {
        "product_id": row.get("product_id"),
        "platform": row.get("platform"),
        "product_name": row.get("product_name"),
        "brand": row.get("brand"),
        "price": price,
        "mrp": mrp,
        "available": available,
        "inventory": inventory,
        "eta": eta,
        "quantity": row.get("quantity"),
        "quantity_value": row.get("quantity_value"),
        "quantity_unit": row.get("quantity_unit"),
        "pack_count": row.get("pack_count"),
        "quantity_type": row.get("quantity_type"),
        "category": row.get("category"),
        "subcategory": row.get("subcategory"),
        "normalized_name": row.get("normalized_name"),
        "deeplink": row.get("deeplink"),
        "image_url": row.get("image_url"),
        "timestamp": row.get("timestamp")
    }


# --------------------------------------------------
# 4. BUILD COMPLETE PRICE CATALOG
# --------------------------------------------------

def build_price_catalog():

    main_df, quickcommerce_dfs = load_product_data()

    listings = []

    # Process existing platform listings
    for _, row in main_df.iterrows():

        listing = build_price_listing(
            row,
            source="main"
        )

        listings.append(listing)

    # Process QuickCommerce listings
    for qc_df in quickcommerce_dfs:

        for _, row in qc_df.iterrows():

            listing = build_price_listing(
                row,
                source="quickcommerce"
            )

            listings.append(listing)

    price_df = pd.DataFrame(listings)

    print("\nCombined price catalog:")
    print("Total listings:", len(price_df))

    print("\nPlatform distribution:")
    print(price_df["platform"].value_counts())

    return price_df
# --------------------------------------------------
# 5. INITIALIZE HYBRID MATCHER
# --------------------------------------------------

def initialize_matcher(price_df):

    print("\nInitializing hybrid matcher...")

    matcher = prepare_matcher(price_df)

    print("Hybrid matcher initialized successfully.")

    return matcher

# --------------------------------------------------
# 6. MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    price_df = build_price_catalog()

    matcher = initialize_matcher(price_df)

    print("\nStandardized listings:")
    print(
        price_df[
            [
                "platform",
                "product_name",
                "price",
                "mrp",
                "available",
                "eta"
            ]
        ].head(10).to_string(index=False)
    )