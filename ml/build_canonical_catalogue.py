import pandas as pd
from pathlib import Path


INPUT_FILE = Path("data/interim/packsense_grocery_candidates.csv")
OUTPUT_FILE = Path("data/processed/canonical_products.csv")


def get_barcode_status(code):
    if not isinstance(code, str):
        return "nonstandard_length"

    if len(code) not in [8, 12, 13, 14]:
        return "nonstandard_length"

    if not code.isdigit():
        return "invalid_format"

    digits = [int(x) for x in code]

    weighted_sum = sum(
        digit * (3 if (len(digits) - i) % 2 == 0 else 1)
        for i, digit in enumerate(digits[:-1])
    )

    expected = (10 - weighted_sum % 10) % 10

    if expected == digits[-1]:
        return "valid_gtin"

    return "invalid_checksum"


def build_catalogue():
    print("Loading PackSense candidates...")

    df = pd.read_csv(
        INPUT_FILE,
        dtype={"code": str}
    )

    print("Input records:", len(df))

    # Create stable CartWise canonical product IDs.
    df.insert(
        0,
        "canonical_product_id",
        [f"CW-PK-{i:06d}" for i in range(1, len(df) + 1)]
    )

    # Preserve the original barcode as a string.
    df["barcode"] = df["code"]

    # Validate barcode quality.
    df["barcode_status"] = df["barcode"].apply(get_barcode_status)

    # Standardise quantity fields.
    df["quantity_value"] = pd.to_numeric(
        df["product_quantity"],
        errors="coerce"
    )

    df["quantity_unit"] = df["product_quantity_unit"]

    # Track missing quantity information.
    df["quantity_status"] = df["quantity_value"].apply(
        lambda x: "available" if pd.notna(x) else "missing"
    )

    # Keep useful product identity and descriptive attributes.
    columns = [
        "canonical_product_id",
        "barcode",
        "barcode_status",
        "product_name",
        "brands",
        "quantity_value",
        "quantity_unit",
        "quantity_status",
        "pnns_groups_1",
        "pnns_groups_2",
        "categories_tags",
        "labels_tags",
        "nutrition_format",
        "nutrition_per",
        "energy_kcal",
        "proteins",
        "carbohydrates",
        "sugars",
        "fat",
        "saturated_fat",
        "fiber",
        "salt",
        "sodium",
        "nutriscore_grade",
        "nova_group",
        "environmental_score_grade",
        "source"
    ]

    # Mark where the product identity came from.
    df["source"] = "PackSense India"

    catalogue = df[columns].copy()

    # Save the canonical catalogue.
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    catalogue.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print("\nCanonical catalogue created successfully.")
    print("Output:", OUTPUT_FILE)
    print("Total products:", len(catalogue))

    print("\nBarcode status:")
    print(catalogue["barcode_status"].value_counts().to_string())

    print("\nQuantity status:")
    print(catalogue["quantity_status"].value_counts().to_string())

    print("\nFinal shape:", catalogue.shape)


if __name__ == "__main__":
    build_catalogue()
