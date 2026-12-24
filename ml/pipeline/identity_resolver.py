
import pandas as pd

from ml.pipeline.identity_registry import (
    find_canonical_id,
    register_identity,
    load_identity_registry,
)

from ml.pipeline.canonical_matching import (
    get_barcode_status,
    find_by_gtin,
    decide_product_match,
)

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CANONICAL_PATH = (
    PROJECT_ROOT / "data/processed/canonical_products.csv"
)


def load_canonical_catalogue():
    """Load existing canonical products."""

    if not CANONICAL_PATH.exists():
        raise FileNotFoundError("Canonical catalogue not found.")

    return pd.read_csv(
        CANONICAL_PATH,
        dtype={"barcode": "string"}
    )


def resolve_product_identity(
    incoming,
    source_id,
    source_record_id,
    registry=None,
    catalogue=None
):
    """
    Resolve an incoming product to an existing canonical identity.

    Returns a structured resolution result.
    """
    if registry is None:
        registry = load_identity_registry()
    # 1. Check whether this exact source record was imported before.
    source_match = find_canonical_id(
        identity_type="source_record",
        identity_value=source_record_id,
        identity_namespace=source_id,
        registry=registry,
    )

    if source_match:
        return {
            "status": "existing_source_identity",
            "canonical_product_id": source_match,
            "requires_review": False,
        }

    # 2. Check for an exact valid GTIN.
    barcode = incoming.get("barcode")

    if get_barcode_status(barcode) == "valid_gtin":
        registry_match = find_canonical_id(
            identity_type="gtin",
            identity_value=barcode,
            identity_namespace="global",
            registry=registry,
        )
        if registry_match:
            if catalogue is None:
                catalogue = load_canonical_catalogue()

            existing_rows = catalogue[
                catalogue["canonical_product_id"] == registry_match
            ]

            if len(existing_rows) != 1:
                raise ValueError(
                    f"Expected one canonical product for {registry_match}"
                )

            existing = existing_rows.iloc[0].to_dict()

            match_result = decide_product_match(
                incoming,
                existing
            )

            if match_result["requires_review"]:
                return {
                    "status": "review_required",
                    "canonical_product_id": registry_match,
                    "conflicts": match_result["conflicts"],
                    "requires_review": True,
                }

            register_identity(
                identity_type="source_record",
                identity_value=source_record_id,
                identity_namespace=source_id,
                source_id=source_id,
                canonical_product_id=registry_match,
            )

            return {
                "status": "exact_gtin_match",
                "canonical_product_id": registry_match,
                "requires_review": False,
            }

    # 3. Load the canonical catalogue.
    if catalogue is None:
        catalogue = load_canonical_catalogue()

    # 4. Evaluate potential matches.
    candidates = []

    for _, existing in catalogue.iterrows():

        result = decide_product_match(
            incoming,
            existing.to_dict()
        )

        if result["decision"] in (
            "exact_gtin_match",
            "high_confidence",
            "review",
        ):
            candidates.append({
                "canonical_product_id": existing[
                    "canonical_product_id"
                ],
                **result,
            })

    # 5. Resolve candidate ambiguity.
    exact_matches = [
        candidate for candidate in candidates
        if candidate["decision"] == "exact_gtin_match"
    ]

    if len(exact_matches) > 1:
        return {
            "status": "ambiguous",
            "candidates": exact_matches,
            "requires_review": True,
        }

    if len(exact_matches) == 1:
        selected = exact_matches[0]

        if selected["requires_review"]:
            return {
                "status": "review_required",
                "canonical_product_id": selected[
                    "canonical_product_id"
                ],
                "conflicts": selected["conflicts"],
                "requires_review": True,
            }

        return {
            "status": "exact_gtin_match",
            "canonical_product_id": selected[
                "canonical_product_id"
            ],
            "requires_review": False,
        }

    high_confidence = [
        candidate for candidate in candidates
        if candidate["decision"] == "high_confidence"
    ]

    if len(high_confidence) == 1:
        selected = high_confidence[0]

        return {
            "status": "review_required",
            "canonical_product_id": selected[
                "canonical_product_id"
            ],
            "score": selected["score"],
            "requires_review": True,
        }

    if candidates:
        return {
            "status": "ambiguous",
            "candidates": candidates,
            "requires_review": True,
        }

        # 6. No existing match: defer canonical creation.
        # A canonical product and its identity must be created together.
    return {
        "status": "new_identity_pending",
        "canonical_product_id": None,
        "requires_review": True,
    }
