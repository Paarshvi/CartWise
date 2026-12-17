
import re
import pandas as pd


# --------------------------------------------------
# 1. ETA PARSING
# --------------------------------------------------

def parse_eta(eta):

    if pd.isna(eta):
        return None

    text = str(eta).lower()

    match = re.search(r"(\d+(?:\.\d+)?)\s*(min|minute)", text)

    if match:
        return float(match.group(1))

    match = re.search(r"(\d+(?:\.\d+)?)\s*(hr|hour)", text)

    if match:
        return float(match.group(1)) * 60

    return None


# --------------------------------------------------
# 2. PREPARE CANDIDATES
# --------------------------------------------------

def prepare_candidates(candidates):

    df = pd.DataFrame(candidates).copy()

    required = ["platform", "product_name", "price"]

    for column in required:
        if column not in df.columns:
            raise ValueError(f"Missing required column: {column}")

    df["price"] = pd.to_numeric(
        df["price"], errors="coerce"
    )

    if "eta" not in df.columns:
        df["eta"] = None

    if "available" not in df.columns:
        df["available"] = None

    df["eta_minutes"] = df["eta"].apply(parse_eta)

    # Exclude explicitly unavailable products.
    df = df[df["available"] != False]

    return df


# --------------------------------------------------
# 3. OPTIMIZE ONE BASKET ITEM
# --------------------------------------------------

def select_candidate(candidates, strategy):

    df = prepare_candidates(candidates)

    if strategy == "cheapest":

        df = df.dropna(subset=["price"])

        if df.empty:
            return None

        return df.sort_values("price").iloc[0]

    if strategy == "fastest":

        df = df.dropna(
        subset=["price", "eta_minutes"]
    )

        if df.empty:
            return None

        return df.sort_values("eta_minutes").iloc[0]

    if strategy == "best_value":

        df = df.dropna(subset=["price"])

        if df.empty:
            return None

        # If ETA is unavailable for every candidate,
        # fall back to price-only selection.
        if df["eta_minutes"].isna().all():
            return df.sort_values("price").iloc[0]

        # Require known ETA for a fair price-time comparison.
        df = df.dropna(subset=["eta_minutes"])

        if df.empty:
            return None

        price_range = df["price"].max() - df["price"].min()
        eta_range = (
            df["eta_minutes"].max() -
            df["eta_minutes"].min()
        )

        df["price_score"] = (
            (df["price"] - df["price"].min()) /
            price_range if price_range > 0 else 0
        )

        df["eta_score"] = (
            (df["eta_minutes"] - df["eta_minutes"].min()) /
            eta_range if eta_range > 0 else 0
        )

        # 70% price importance, 30% delivery speed.
        df["value_score"] = (
            0.70 * df["price_score"] +
            0.30 * df["eta_score"]
        )

        return df.sort_values("value_score").iloc[0]

    raise ValueError(
        "Strategy must be cheapest, fastest, or best_value."
    )


# --------------------------------------------------
# 4. OPTIMIZE COMPLETE BASKET
# --------------------------------------------------

def optimize_basket(candidate_groups, strategy="cheapest"):

    if not candidate_groups:
        raise ValueError("Basket cannot be empty.")

    if strategy not in ["cheapest", "fastest", "best_value"]:
        raise ValueError("Invalid optimization strategy.")

    selected_items = []
    unavailable_items = []

    for item_name, candidates in candidate_groups.items():

        selected = select_candidate(
            candidates,
            strategy
        )

        if selected is None:
            unavailable_items.append(item_name)
            continue

        selected_items.append({
            "basket_item": item_name,
            "product_name": selected["product_name"],
            "platform": selected["platform"],
            "price": selected["price"],
            "eta": selected["eta"],
            "eta_minutes": selected["eta_minutes"],
            "available": selected["available"],
            "deeplink": selected.get("deeplink")
        })

    result_df = pd.DataFrame(selected_items)

    total_price = (
        result_df["price"].sum()
        if not result_df.empty else 0
    )

    known_etas = (
        result_df["eta_minutes"].dropna()
        if not result_df.empty else pd.Series(dtype=float)
    )

    return {
        "strategy": strategy,
        "items": result_df,
        "total_price": round(float(total_price), 2),
        "latest_eta_minutes": (
            float(known_etas.max())
            if not known_etas.empty else None
        ),
        "platform_count": (
            result_df["platform"].nunique()
            if not result_df.empty else 0
        ),
        "unavailable_items": unavailable_items,
        "complete": len(unavailable_items) == 0
    }
