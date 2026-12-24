import re
import pandas as pd
from pathlib import Path

try:
    from .hybrid_matching import prepare_matcher, match_products
    from .basket_optimizer import optimize_basket
    from .normalize_products import extract_quantity, normalize_products
except ImportError:
    from hybrid_matching import prepare_matcher, match_products
    from basket_optimizer import optimize_basket
    from .normalize_products import extract_quantity, normalize_products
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
MANUAL_CATALOG_PATH = (
    PROJECT_ROOT / "data/raw/manual_catalogue/products.csv"
)
def parse_availability(value):

    if pd.isna(value):
        return False

    if isinstance(value, bool):
        return value

    if isinstance(value, (int, float)):
        return value == 1

    value = str(value).strip().lower()

    if value in {"true", "yes", "1", "available", "in stock"}:
        return True

    if value in {"false", "no", "0", "unavailable", "out of stock"}:
        return False

    return False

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

    if MANUAL_CATALOG_PATH.exists():
        manual_df = pd.read_csv(MANUAL_CATALOG_PATH)
    else:
        manual_df = pd.DataFrame()

    print("Main dataset:", len(main_df), "listings")
    print("QuickCommerce datasets:", len(quickcommerce_dfs))
    print("Manual catalogue:", len(manual_df), "listings")

    return main_df, quickcommerce_dfs, manual_df


# --------------------------------------------------
# 3. STANDARDIZE PRICE LISTINGS
# --------------------------------------------------

def build_price_listing(row, source):

    if source == "quickcommerce":

        price = row.get("price")
        mrp = row.get("mrp")
        available = parse_availability(row.get("available"))
        eta = row.get("eta")
        inventory = row.get("inventory")

    elif source == "manual":

        price = row.get("selling_price")
        mrp = row.get("mrp")
        available = parse_availability(row.get("availability"))
        eta = None
        inventory = None

    else:

        # Main catalogue contains MRP, not confirmed selling prices.
        price = None
        mrp = row.get("mrp")
        available = None
        eta = None
        inventory = None

    deeplink = (
        row.get("product_url")
        if source == "manual"
        else row.get("deeplink")
    )

    timestamp = (
        row.get("collected_at")
        if source == "manual"
        else row.get("timestamp")
    )

    return {
        "canonical_product_id": row.get("canonical_product_id"),
        "product_id": row.get("product_id"),
        "platform": row.get("platform"),
        "product_name": row.get("product_name"),
        "brand": row.get("brand"),
        "variant": row.get("variant"),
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
        "deeplink": deeplink,
        "image_url": row.get("image_url"),
        "timestamp": timestamp
    }


# --------------------------------------------------
# 4. BUILD COMPLETE PRICE CATALOG
# --------------------------------------------------
def build_price_catalog():

    main_df, quickcommerce_dfs, manual_df = load_product_data()

    listings = []

    # 1. Existing main catalogue
    for _, row in main_df.iterrows():

        listings.append(
            build_price_listing(row, source="main")
        )


    # 2. Prepare manual catalogue mappings
    if not manual_df.empty:

        manual_df = normalize_products(manual_df)

        for column in ["category", "subcategory"]:
            if column not in manual_df.columns:
                manual_df[column] = None

    # Create lookup using platform + product_id
    manual_lookup = {}

    for _, row in manual_df.iterrows():

        key = (
            str(row.get("platform")).strip().lower(),
            str(row.get("product_id")).strip()
        )

        manual_lookup[key] = row

    matched_manual_ids = set()

    # 3. Add QuickCommerce listings with canonical ID enrichment
    for qc_df in quickcommerce_dfs:

        for _, row in qc_df.iterrows():

            listing = build_price_listing(
                row,
                source="quickcommerce"
            )

            key = (
                str(row.get("platform")).strip().lower(),
                str(row.get("product_id")).strip()
            )

            if key in manual_lookup:

                manual_row = manual_lookup[key]

                listing["canonical_product_id"] = (
                    manual_row.get("canonical_product_id")
                )

                matched_manual_ids.add(key)

            listings.append(listing)

    # 4. Append only genuinely new manual listings
    for _, row in manual_df.iterrows():

        key = (
            str(row.get("platform")).strip().lower(),
            str(row.get("product_id")).strip()
        )

        if key not in matched_manual_ids:

            listings.append(
                build_price_listing(row, source="manual")
            )


    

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
def search_catalog_products(matcher, query, top_k=10):
    """
    Search the catalog using a natural shopping query.
    Rank relevant products and prioritize requested brand and quantity.
    """

    df = matcher["df"].copy()

    query = str(query).lower().strip()

    if not query:
        return pd.DataFrame()

    # Extract requested quantity
    query_quantity, query_unit, query_pack = extract_quantity(query)

    # Remove quantity from query before matching product keywords
    search_text = re.sub(
        r"\d+(?:\.\d+)?\s*[x×]?\s*\d*(?:\.\d+)?\s*(ml|l|g|kg|pcs?|pieces?|sheets?|sets?)",
        " ",
        query
    )

    search_text = re.sub(r"[^a-z0-9\s]", " ", search_text)
    search_text = " ".join(search_text.split())

    # Identify requested brand
    known_brands = (
        df["brand"]
        .dropna()
        .astype(str)
        .str.lower()
        .unique()
    )

    requested_brand = next(
        (
            brand for brand in sorted(known_brands, key=len, reverse=True)
            if brand and re.search(
                rf"\b{re.escape(brand)}\b",
                search_text
            )
        ),
        None
    )

    # Remove brand from search keywords
    if requested_brand:
        search_text = re.sub(
            rf"\b{re.escape(requested_brand)}\b",
            " ",
            search_text
        )

    keywords = search_text.split()
    plural_aliases = {
        "batteries": "battery",
        "biscuits": "biscuit",
        "eggs": "egg",
        "cookies": "cookie",
        "noodles": "noodle",
        "chips": "chip",
        "pieces": "piece",
        "sheets": "sheet",
        "sets": "set",
        "tabs": "tab",
        "tablets": "tablet",
        "units": "unit",
        "packs": "pack"
    }

    keywords = [
        plural_aliases.get(word, word)
        for word in keywords
    ]

    if not keywords:
        return pd.DataFrame()

    scores = []
    for index, row in df.iterrows():

        product_name = str(row.get("normalized_name", "")).lower()
        brand = str(row.get("brand", "")).strip().lower()

        ordered_tokens = product_name.split()

        # Normalize plurals in product names.
        product_tokens = [
            plural_aliases.get(word, word)
            for word in ordered_tokens
        ]

        # Find the position of every requested keyword.
        matched_positions = []

        for keyword in keywords:

            positions = [
                i for i, word in enumerate(product_tokens)
                if word == keyword
            ]

            if not positions:
                break

            matched_positions.append(positions[0])

        # Reject products missing any requested keyword.
        if len(matched_positions) != len(keywords):
            continue

        # 1. Keyword coverage
        coverage_score = 1.0

        # 2. Reward keywords appearing close together.
        span = max(matched_positions) - min(matched_positions) + 1

        compactness_score = min(
            1.0,
            len(keywords) / span
        )

        # 3. Slightly prioritize more focused product names.
        title_score = (
            len(keywords) / max(len(product_tokens), 1)
        )

        score = (
            0.70 * coverage_score +
            0.20 * compactness_score +
            0.10 * title_score
        )

        # 4. Penalize bundled or multi-product listings
        # when the user didn't explicitly request a bundle.
        bundle_markers = {
            "combo", "bundle", "regime",
            "kit", "2in1", "duo",
            "conditioner", "pack"
        }

        if (
            bundle_markers.intersection(product_tokens)
            and not bundle_markers.intersection(keywords)
        ):
            score -= 0.15

        # 5. Require the requested brand.
        if requested_brand:

            if brand != requested_brand:
                continue

            score += 0.25

        # 6. Require the exact requested quantity.
        if query_quantity is not None:

            candidate_quantity = row.get("quantity_value")
            candidate_pack = row.get("pack_count")

            if (
                pd.isna(candidate_quantity)
                or pd.isna(candidate_pack)
                or abs(float(candidate_quantity) - query_quantity) > 1e-9
                or str(row.get("quantity_unit", "")).lower() != query_unit
                or abs(float(candidate_pack) - query_pack) > 1e-9
            ):
                continue

            score += 0.25

        scores.append({
            "index": index,
            "search_score": round(max(score, 0), 4)
            })
    if not scores:
        return pd.DataFrame()

    results = pd.DataFrame(scores)

    results = results.sort_values(
        "search_score",
        ascending=False
    ).head(top_k)

    return df.loc[results["index"]].assign(
        search_score=results["search_score"].values
    )



def build_basket_candidates(
    matcher,
    basket_items,
    min_score=0.70
):
    """
    Search natural shopping queries and prepare
    eligible candidates for basket optimization.
    """

    df = matcher["df"]
    candidate_groups = {}

    for item_name in basket_items:

        search_results = search_catalog_products(
            matcher,
            item_name,
            top_k=10
        )

        if search_results.empty:
            candidate_groups[item_name] = []
            continue

        all_listings = []

        # Process each relevant search result.
        for reference_index in search_results.index:

            reference = df.loc[reference_index]

            all_listings.append({
                "platform": reference["platform"],
                "product_name": reference["product_name"],
                "price": reference["price"],
                "available": reference["available"],
                "eta": reference["eta"],
                "deeplink": reference["deeplink"]
            })

            # Find equivalent products on other platforms.
            matches = find_cross_platform_matches(
                matcher,
                reference_index,
                min_score=min_score
            )

            if not matches.empty:
                all_listings.extend(
                    matches.to_dict("records")
                )

        candidates = []
        seen = set()

        for listing in all_listings:

            price = pd.to_numeric(
                listing.get("price"),
                errors="coerce"
            )

            available = parse_availability(
                listing.get("available")
            )

            # Require an actual price and confirmed availability.
            if pd.isna(price) or not available:
                continue

            # Avoid duplicate listings.
            key = (
                listing["platform"],
                listing["product_name"]
            )

            if key in seen:
                continue

            seen.add(key)

            candidates.append({
                "platform": listing["platform"],
                "product_name": listing["product_name"],
                "price": float(price),
                "available": True,
                "eta": listing.get("eta"),
                "deeplink": listing.get("deeplink")
            })

        candidate_groups[item_name] = candidates

    return candidate_groups

# --------------------------------------------------
# 6. RUN COMPLETE BASKET OPTIMIZATION
# --------------------------------------------------

def run_basket_optimization(
    basket_items,
    strategy="cheapest",
    min_score=0.70
):
    """
    Search basket items, generate eligible candidates,
    and optimize the complete basket.
    """

    price_df = build_price_catalog()

    matcher = initialize_matcher(price_df)

    candidate_groups = build_basket_candidates(
        matcher,
        basket_items,
        min_score=min_score
    )

    result = optimize_basket(
        candidate_groups,
        strategy=strategy
    )

    result["items"] = result["items"].to_dict(
        orient="records"
    )

    return result
# --------------------------------------------------
# 6. FIND CROSS-PLATFORM PRODUCT MATCHES
# --------------------------------------------------

def find_cross_platform_matches(
    matcher,
    reference_index,
    min_score=0.70
):

    df = matcher["df"]

    reference_product = df.iloc[reference_index]
    reference_platform = reference_product["platform"]

    matches = []

    for candidate_index in range(len(df)):

        candidate = df.iloc[candidate_index]

        # Skip the reference product itself
        if candidate_index == reference_index:
            continue

        # Only compare products from other platforms
        if candidate["platform"] == reference_platform:
            continue

        scores = match_products(
            matcher,
            reference_index,
            candidate_index
        )

        # Keep only confident matches
        if scores["prediction"] != 1:
            continue

        if scores["final_score"] < min_score:
            continue

        matches.append({
            "platform": candidate["platform"],
            "product_name": candidate["product_name"],
            "brand": candidate["brand"],
            "price": candidate["price"],
            "mrp": candidate["mrp"],
            "available": candidate["available"],
            "eta": candidate["eta"],
            "match_score": round(
                scores["final_score"], 3
            ),
            "quantity_score": scores["quantity_score"],
            "deeplink": candidate["deeplink"]
        })

    results = pd.DataFrame(matches)

    if results.empty:
        return results

    # Sort using actual selling prices only.
    # Missing prices will appear last.
    results["price"] = pd.to_numeric(
        results["price"],
        errors="coerce"
    )

    results = results.sort_values(
        by="price",
        ascending=True,
        na_position="last"
    )

    return results


# --------------------------------------------------
# 7. MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    price_df = build_price_catalog()

    matcher = initialize_matcher(price_df)

    print("\nProducts with extracted quantities:")

    print(
        price_df[
            price_df["quantity_value"].notna()
        ][
            [
                "platform",
                "product_name",
                "quantity",
                "quantity_value",
                "quantity_unit",
                "pack_count"
            ]
        ].head(25).to_string(index=False)
    )
