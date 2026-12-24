import re
import pandas as pd
from rapidfuzz import fuzz
from ml.pipeline.product_synonyms import normalize_with_synonyms

from ml.normalize_products import normalize_text

def get_product_brand(product):
    """
    Support both retailer and canonical catalogue schemas.
    """

    brand = product.get("brand")

    if brand is None or pd.isna(brand) or not str(brand).strip():
        brand = product.get("brands")

    if brand is None or pd.isna(brand):
        return ""

    return normalize_text(brand)

def detect_product_conflicts(incoming, existing):
    """
    Identify evidence that two records must not be merged.

    Returns a list of conflict reasons.
    """

    conflicts = []

    # 1. Different valid GTINs are a hard conflict.
    incoming_barcode = incoming.get("barcode")
    existing_barcode = existing.get("barcode")

    incoming_status = get_barcode_status(incoming_barcode)
    existing_status = get_barcode_status(existing_barcode)

    if (
        incoming_status == "valid_gtin"
        and existing_status == "valid_gtin"
        and str(incoming_barcode).strip()
        != str(existing_barcode).strip()
    ):
        conflicts.append("different_valid_gtins")

    # 2. Different brands are a conflict when both are known.
    incoming_brand = get_product_brand(incoming)
    existing_brand = get_product_brand(existing)

    if incoming_brand and existing_brand:
        if incoming_brand != existing_brand:
            conflicts.append("different_brands")

    # 3. Different known quantities are a conflict.
    incoming_quantity = incoming.get("quantity_value")
    existing_quantity = existing.get("quantity_value")

    incoming_unit = incoming.get("quantity_unit")
    existing_unit = existing.get("quantity_unit")

    if (
        pd.notna(incoming_quantity)
        and pd.notna(existing_quantity)
    ):
        if (
            incoming_unit != existing_unit
            or float(incoming_quantity) != float(existing_quantity)
        ):
            conflicts.append("different_pack_sizes")

    # 4. Different specific product forms are a conflict.
    incoming_name = normalize_with_synonyms(
        incoming.get("product_name", "")
    )

    existing_name = normalize_with_synonyms(
        existing.get("product_name", "")
    )

    form_groups = {
        "powder": ["powder"],
        "whole": ["whole", "whole seed"],
        "spray": ["spray"],
        "liquid": ["liquid"],
        "tablet": ["tablet", "tablets"],
        "capsule": ["capsule", "capsules"],
    }

    def get_form(name):
        words = set(name.split())

        for form, terms in form_groups.items():
            if any(
                set(term.split()).issubset(words)
                for term in terms
            ):
                return form

        return None

    incoming_form = get_form(incoming_name)
    existing_form = get_form(existing_name)

    if (
        incoming_form is not None
        and existing_form is not None
        and incoming_form != existing_form
    ):
        conflicts.append("different_product_forms")

    return conflicts



def get_barcode_status(code):
    """
    Validate GTIN-8, GTIN-12, GTIN-13 and GTIN-14 barcodes.
    """

    if code is None:
        return "missing"

    code = str(code).strip()

    if not code:
        return "missing"

    if not code.isdigit():
        return "invalid_format"

    if len(code) not in (8, 12, 13, 14):
        return "nonstandard_length"

    digits = [int(digit) for digit in code]

    weighted_sum = sum(
        digit * (3 if (len(digits) - i) % 2 == 0 else 1)
        for i, digit in enumerate(digits[:-1])
    )

    expected_check_digit = (10 - weighted_sum % 10) % 10

    if expected_check_digit == digits[-1]:
        return "valid_gtin"

    return "invalid_checksum"

def find_by_gtin(barcode, canonical_catalogue):
    """
    Find an existing canonical product using an exact valid GTIN.

    Returns the matching canonical product ID,
    or None if no exact match exists.
    """

    if get_barcode_status(barcode) != "valid_gtin":
        return None

    barcode = str(barcode).strip()

    matches = canonical_catalogue[
        (canonical_catalogue["barcode"].astype("string").str.strip() == barcode)
        & (canonical_catalogue["barcode_status"] == "valid_gtin")
    ]

    if matches.empty:
        return None

    if len(matches) > 1:
        raise ValueError(
            f"Multiple canonical products found for GTIN: {barcode}"
        )

    return matches.iloc[0]["canonical_product_id"]
def get_category_tags(product):
    """
    Extract normalized category tags from a product.

    Example:
    en:plant-based-foods|en:spices|en:cardamom

    becomes:
    {"plant-based-foods", "spices", "cardamom"}
    """

    raw_tags = product.get("categories_tags")

    if not isinstance(raw_tags, str) or not raw_tags.strip():
        return set()

    tags = set()

    for tag in raw_tags.split("|"):
        tag = tag.strip().lower()

        if tag.startswith("en:"):
            tag = tag[3:]

        tag = re.sub(r"[^a-z0-9]+", "-", tag).strip("-")

        if tag and tag not in {"unknown", "food", "groceries"}:
            tags.add(tag)

    return tags

def score_product_match(incoming, existing):
    """
    Score whether two products represent the same canonical identity.

    Returns a score between 0 and 1.
    """

    # Never merge two different valid GTINs.
    incoming_barcode = incoming.get("barcode")
    existing_barcode = existing.get("barcode")

    if (
        get_barcode_status(incoming_barcode) == "valid_gtin"
        and get_barcode_status(existing_barcode) == "valid_gtin"
        and str(incoming_barcode).strip() != str(existing_barcode).strip()
    ):
        return 0.0

    # Compare normalized product names.
    incoming_name = normalize_with_synonyms(
        incoming.get("product_name", "")
        )
    existing_name = normalize_with_synonyms(
        existing.get("product_name", "")
        )

    name_score = fuzz.token_sort_ratio(
        incoming_name,
        existing_name
    ) / 100

    # Compare brands.
    incoming_brand = get_product_brand(incoming)
    existing_brand = get_product_brand(existing)

    if incoming_brand and existing_brand:
        brand_score = fuzz.ratio(
            incoming_brand,
            existing_brand
        ) / 100
    else:
        brand_score = None

    # Compare quantities.
    incoming_quantity = incoming.get("quantity_value")
    existing_quantity = existing.get("quantity_value")

    incoming_unit = incoming.get("quantity_unit")
    existing_unit = existing.get("quantity_unit")

    if pd.notna(incoming_quantity) and pd.notna(existing_quantity):
        if incoming_unit != existing_unit:
            quantity_score = 0.0
        elif incoming_quantity == existing_quantity:
            quantity_score = 1.0
        else:
            quantity_score = 0.0
    else:
        # Missing quantity is unknown, not a mismatch.
        quantity_score = None


            # Compare normalized category tags.
    incoming_tags = get_category_tags(incoming)
    existing_tags = get_category_tags(existing)

    if incoming_tags and existing_tags:
        shared_tags = incoming_tags.intersection(existing_tags)
        total_tags = incoming_tags.union(existing_tags)

        category_score = len(shared_tags) / len(total_tags)
    else:
        category_score = None

    # Only include evidence that is actually available.
    components = [
        (name_score, 0.50),
        (brand_score, 0.25),
        (quantity_score, 0.20),
        (category_score, 0.05)
    ]

    available = [
        (score, weight)
        for score, weight in components
        if score is not None
    ]

    total_weight = sum(weight for _, weight in available)

    if total_weight == 0:
        return 0.0

    return sum(
        score * weight for score, weight in available
    ) / total_weight

def classify_match(score):
    """
    Convert a similarity score into a matching decision.
    Thresholds are provisional and require evaluation.
    """

    if score >= 0.90:
        return "high_confidence"

    if score >= 0.70:
        return "review"

    return "no_match"

def decide_product_match(incoming, existing):
    """
    Make a matching decision using identity evidence,
    conflict detection and similarity scoring.

    Returns a structured decision.
    """

    incoming_barcode = incoming.get("barcode")
    existing_barcode = existing.get("barcode")

    incoming_status = get_barcode_status(incoming_barcode)
    existing_status = get_barcode_status(existing_barcode)

    # Exact valid GTIN: identity match, but report data inconsistencies.
    if (
        incoming_status == "valid_gtin"
        and existing_status == "valid_gtin"
        and str(incoming_barcode).strip()
        == str(existing_barcode).strip()
    ):
        conflicts = detect_product_conflicts(incoming, existing)

        return {
            "decision": "exact_gtin_match",
            "score": 1.0,
            "conflicts": conflicts,
            "requires_review": bool(conflicts),
        }

    # Different valid GTINs must never be merged.
    conflicts = detect_product_conflicts(incoming, existing)

    if "different_valid_gtins" in conflicts:
        return {
            "decision": "no_match",
            "score": 0.0,
            "conflicts": conflicts,
            "requires_review": False,
        }

    # Any other hard conflict prevents automatic merging.
    if conflicts:
        return {
            "decision": "no_match",
            "score": None,
            "conflicts": conflicts,
            "requires_review": True,
        }

    score = score_product_match(incoming, existing)

    return {
        "decision": classify_match(score),
        "score": round(score, 4),
        "conflicts": [],
        "requires_review": score >= 0.70,
    }
