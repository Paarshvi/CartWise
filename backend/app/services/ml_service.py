
import pandas as pd

from ml.price_engine import (
    build_price_catalog,
    initialize_matcher,
    search_catalog_products,
    find_cross_platform_matches,
    build_basket_candidates
)

from ml.basket_optimizer import optimize_basket


# Shared ML engine state
price_df = None
matcher = None


def initialize_ml_engine():
    """
    Load the product catalogue and initialize
    the hybrid matcher once when the API starts.
    """

    global price_df, matcher

    if matcher is not None:
        return

    print("Loading CartWise product catalogue...")

    price_df = build_price_catalog()

    print("Initializing CartWise ML matcher...")

    matcher = initialize_matcher(price_df)

    print("CartWise ML engine ready.")


def get_matcher():
    """Return the initialized matcher."""

    if matcher is None:
        raise RuntimeError("ML engine has not been initialized.")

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
    """Search the product catalogue."""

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
        (df["product_name"].astype(str).str.strip().str.lower()
         == product_name.strip().lower())
        &
        (df["platform"].astype(str).str.strip().str.lower()
         == platform.strip().lower())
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
