import pandas as pd

from backend.app.database.connection import db

from ml.price_engine import (
    initialize_matcher,
    search_catalog_products,
    find_cross_platform_matches,
    build_basket_candidates
)

from ml.basket_optimizer import optimize_basket


# Shared ML engine state
price_df = None
matcher = None


# Columns required by the existing hybrid matcher
REQUIRED_COLUMNS = [
    "normalized_name",
    "brand",
    "quantity_value",
    "quantity_unit",
    "pack_count",
    "category",
    "subcategory"
]


def load_catalog_from_mongodb():
    """
    Load retailer listings from MongoDB
    and convert them into the DataFrame expected by the ML engine.
    """

    records = list(
        db.product_listings.find(
            {},
            {"_id": 0}
        )
    )

    if not records:
        raise RuntimeError(
            "No product listings found in MongoDB."
        )

    df = pd.DataFrame(records)

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"MongoDB listings are missing required columns: "
            f"{missing_columns}"
        )

    # Restore the zero-based positional index required
    # by search, basket generation and cross-platform matching.
    df = df.reset_index(drop=True)

    print(f"Loaded {len(df)} listings from MongoDB.")

    return df


def initialize_ml_engine():
    """
    Load the MongoDB catalogue and initialize
    the hybrid matcher once when the API starts.
    """

    global price_df, matcher

    if matcher is not None:
        return

    print("\nLoading CartWise catalogue from MongoDB...")

    price_df = load_catalog_from_mongodb()

    print("Initializing CartWise ML matcher...")

    matcher = initialize_matcher(price_df)

    print("CartWise ML engine ready.")


def get_matcher():
    """Return the initialized matcher."""

    if matcher is None:
        raise RuntimeError(
            "ML engine has not been initialized."
        )

    return matcher


def dataframe_to_records(df):
    """Convert a DataFrame into JSON-safe records."""

    if df.empty:
        return []

    clean_df = df.astype(object).where(
        pd.notna(df),
        None
    )

    return clean_df.to_dict(orient="records")


def search_products(query, top_k=10):
    """Search the MongoDB-backed product catalogue."""

    current_matcher = get_matcher()

    results = search_catalog_products(
        current_matcher,
        query,
        top_k=top_k
    )

    return dataframe_to_records(results)


def match_product(product_name, platform, min_score=0.70):
    """Find equivalent products on other platforms."""

    current_matcher = get_matcher()

    df = current_matcher["df"]

    matching_products = df[
        (
            df["product_name"]
            .astype(str)
            .str.strip()
            .str.lower()
            == product_name.strip().lower()
        )
        &
        (
            df["platform"]
            .astype(str)
            .str.strip()
            .str.lower()
            == platform.strip().lower()
        )
    ]

    if matching_products.empty:
        return []

    reference_index = int(matching_products.index[0])

    results = find_cross_platform_matches(
        current_matcher,
        reference_index,
        min_score=min_score
    )

    return dataframe_to_records(results)


def optimize_shopping_basket(
    basket_items,
    strategy="cheapest",
    min_score=0.70
):
    """Generate candidates and optimize the shopping basket."""

    current_matcher = get_matcher()

    candidate_groups = build_basket_candidates(
        current_matcher,
        basket_items,
        min_score=min_score
    )

    result = optimize_basket(
        candidate_groups,
        strategy=strategy
    )

    result["items"] = dataframe_to_records(
        result["items"]
    )

    return result