
import pandas as pd
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    accuracy_score,
)

from ml.pipeline.canonical_matching import decide_product_match
from ml.normalize_products import normalize_text


def find_listings(catalogue, product_name, platform):
    """Return every exact catalogue listing for a product and platform."""

    normalized_name = normalize_text(str(product_name))
    normalized_platform = str(platform).strip().lower()

    matches = catalogue[
        (catalogue["platform"].astype(str).str.strip().str.lower()
         == normalized_platform)
        & (catalogue["normalized_name"] == normalized_name)
    ]

    return matches


def main():

    eval_df = pd.read_csv(
        "data/processed/entity_matching_eval.csv"
    )

    catalogue = pd.read_csv(
        "data/processed/cartwise_normalized.csv"
    )

    results = []

    for _, pair in eval_df.iterrows():

        first = find_listings(
            catalogue,
            pair["product_1"],
            pair["platform_1"],
        )

        second = find_listings(
            catalogue,
            pair["product_2"],
            pair["platform_2"],
        )

        # Track missing records independently.
        if first.empty or second.empty:

            results.append({
                "product_1": pair["product_1"],
                "product_2": pair["product_2"],
                "label": int(pair["label"]),
                "matches_1": len(first),
                "matches_2": len(second),
                "status": "not_found",
            })

            continue

        # Evaluate every possible listing combination.
        pair_results = []

        for _, listing_1 in first.iterrows():
            for _, listing_2 in second.iterrows():

                result = decide_product_match(
                    listing_1.to_dict(),
                    listing_2.to_dict(),
                )

                predicted_match = result["decision"] in (
                    "exact_gtin_match",
                    "high_confidence",
                    "review",
                )

                pair_results.append({
                    "decision": result["decision"],
                    "score": result["score"],
                    "conflicts": result["conflicts"],
                    "predicted_match": predicted_match,
                })

        # Conservative aggregation:
        # If any listing combination predicts a match,
        # the evaluation pair is predicted as a match.
        predicted_match = any(
            result["predicted_match"]
            for result in pair_results
        )

        results.append({
            "product_1": pair["product_1"],
            "product_2": pair["product_2"],
            "label": int(pair["label"]),
            "matches_1": len(first),
            "matches_2": len(second),
            "decision": [
                result["decision"] for result in pair_results
            ],
            "predicted_match": predicted_match,
            "correct": predicted_match == bool(pair["label"]),
            "status": "resolved",
        })

    results_df = pd.DataFrame(results)

    print("\nEVALUATION RESULTS")
    print(results_df.to_string(index=False))

    resolved = results_df[
        results_df["status"] == "resolved"
    ]

    not_found = results_df[
        results_df["status"] == "not_found"
    ]

    print("\nEVALUATION SUMMARY")
    print("Total pairs:", len(results_df))
    print("Resolved pairs:", len(resolved))
    print("Unresolved pairs:", len(not_found))

    coverage = len(resolved) / len(results_df) * 100

    print(f"Catalogue coverage: {coverage:.2f}%")

    if not resolved.empty:

        y_true = resolved["label"].astype(int)
        y_pred = resolved["predicted_match"].astype(int)

        print("\nMATCHING METRICS")
        print(f"Accuracy:  {accuracy_score(y_true, y_pred):.4f}")
        print(f"Precision: {precision_score(y_true, y_pred, zero_division=0):.4f}")
        print(f"Recall:    {recall_score(y_true, y_pred, zero_division=0):.4f}")
        print(f"F1 Score:  {f1_score(y_true, y_pred, zero_division=0):.4f}")

        print("\nCONFUSION MATRIX")
        print(confusion_matrix(y_true, y_pred, labels=[0, 1]))

    else:
        print("No resolved pairs to evaluate.")


if __name__ == "__main__":
    main()
