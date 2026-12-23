
import glob
from pathlib import Path
import re
import pandas as pd


def normalize_text(text):
    """Clean and standardize product text."""

    if pd.isna(text):
        return ""

    text = str(text).lower()

    # Standardize litre/liter variations
    text = text.replace("litres", "l")
    text = text.replace("liters", "l")
    text = text.replace("litre", "l")
    text = text.replace("liter", "l")

    # Remove punctuation
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    # Remove extra spaces
    text = re.sub(r"\s+", " ", text).strip()

    return text


def extract_quantity(text):
    """Extract standardized quantity, unit and pack count."""

    if pd.isna(text):
        return None, None, 1

    text = str(text).lower().strip()

    # 1. Multipack quantities: 2 x 250 ml, 3 x 500 g
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*(ml|l|g|kg)",
        text
    )

    if match:
        pack_count = float(match.group(1))
        value = float(match.group(2))
        unit = match.group(3)

        if unit == "l":
            value *= 1000
            unit = "ml"
        elif unit == "kg":
            value *= 1000
            unit = "g"

        return value, unit, pack_count

    # 2. Pack containing a specified number of pieces
    # Example: 1 pack (6 pcs)
    match = re.search(
        r"(?:\d+\s*)?pack\s*\(\s*(\d+(?:\.\d+)?)\s*"
        r"(pc|pcs|piece|pieces)\s*\)",
        text
    )

    if match:
        return float(match.group(1)), "pcs", 1

    # 3. Explicit pack of N
    # Examples: Pack of: 1, Pack of 12
    match = re.search(
        r"pack\s+of\s*:?\s*(\d+(?:\.\d+)?)",
        text
    )

    if match:
        return float(match.group(1)), "pcs", 1

    # 4. Weight and volume
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(ml|l|g|kg)\b",
        text
    )

    if match:
        value = float(match.group(1))
        unit = match.group(2)

        if unit == "l":
            value *= 1000
            unit = "ml"
        elif unit == "kg":
            value *= 1000
            unit = "g"

        return value, unit, 1

    # 5. Length: 9 mtr, 2 metres, 5 m
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(mtr|meters?|metres?|m)\b",
        text
    )

    if match:
        return float(match.group(1)), "m", 1

    # 6. Count-based quantities
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*"
        r"(pc|pcs|piece|pieces|sheet|sheets|set|sets|"
        r"tab|tabs|tablet|tablets|battery|batteries|"
        r"unit|units|u)\b",
        text
    )

    if match:
        value = float(match.group(1))
        unit = match.group(2)

        if unit in {
            "pc", "pcS", "piece", "pieces",
            "battery", "batteries", "unit", "units", "u"
        }:
            unit = "pcs"
        elif unit in {"tab", "tabS", "tablet", "tablets"}:
            unit = "tabs"
        elif unit in {"sheet", "sheets"}:
            unit = "sheets"
        elif unit in {"set", "sets"}:
            unit = "sets"

        return value, unit, 1

    # 7. Generic packs: 1 pack
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*pack\b",
        text
    )

    if match:
        return float(match.group(1)), "pack", 1

    return None, None, 1
def normalize_products(df):
    """Apply normalization to the product dataset."""

    df = df.copy()

    # 1. Normalize product names
    df["normalized_name"] = (
        df["product_name"].apply(normalize_text)
    )

    # 2. Extract quantity from quantity field,
    # falling back to product name if necessary.
    def resolve_quantity(row):

        field_result = extract_quantity(row.get("quantity"))
        name_result = extract_quantity(row.get("product_name"))

        # Use product name if quantity field is missing or unparseable.
        if field_result[0] is None:
            return name_result

        # Prefer specific quantities over generic pack/unit counts.
        if (
            field_result[0] == 1
            and field_result[1] in {"pack", "pcs"}
            and name_result[0] is not None
            and not (
                name_result[0] == 1
                and name_result[1] in {"pack", "pcs"}
            )
        ):
            return name_result

        return field_result
    quantities = df.apply(resolve_quantity, axis=1)

    # 3. Store normalized quantity attributes
    df["quantity_value"] = quantities.apply(lambda x: x[0])
    df["quantity_unit"] = quantities.apply(lambda x: x[1])
    df["pack_count"] = quantities.apply(lambda x: x[2])

    # 4. Categorize quantity units
    df["quantity_type"] = df["quantity_unit"].map({
        "ml": "volume",
        "g": "weight",
        "m": "length",
        "pcs": "count",
        "tabs": "count",
        "sheets": "count",
        "sets": "count",
        "pack": "count"
    })

    # 5. Remove products without names
    df = df[
        df["normalized_name"].str.len() > 0
    ]

    # 6. Remove duplicate product listings
    df = df.drop_duplicates(
        subset=["platform", "product_id"]
    )

    return df


def process_quickcommerce_files():
    """Normalize standardized QuickCommerce CSV files."""

    input_dir = Path("data/interim/quickcommerce")
    output_dir = Path("data/processed/quickcommerce")

    output_dir.mkdir(parents=True, exist_ok=True)

    input_files = list(input_dir.glob("*.csv"))

    if not input_files:
        print("No QuickCommerce CSV files found.")
        return

    for input_file in input_files:

        print(f"\nProcessing: {input_file.name}")

        df = pd.read_csv(input_file)

        if not {"product_id", "platform", "product_name", "quantity"}.issubset(df.columns):
            print("Skipping: Required columns are missing.")
            continue

        normalized_df = normalize_products(df)

        output_file = output_dir / f"{input_file.stem}_normalized.csv"

        normalized_df.to_csv(output_file, index=False)

        print("Original products:", len(df))
        print("Normalized products:", len(normalized_df))
        print("Saved to:", output_file)



if __name__ == "__main__":

    input_files = glob.glob("data/raw/*.xlsx")
    all_data = []

    for input_file in input_files:

        print(f"\nProcessing: {input_file}")

        df = pd.read_excel(input_file)

        df = df.rename(columns={
            "Product ID": "product_id",
            "Platform": "platform",
            "Name": "product_name",
            "Brand": "brand",
            "MRP": "mrp",
            "Category": "category",
            "Subcategory": "subcategory",
            "Quantity": "quantity",
            "Updated at": "timestamp",
            "Image URL": "image_url",
            "Deeplink": "deeplink"
        })

        normalized_df = normalize_products(df)
        all_data.append(normalized_df)

        print(f"Normalized {len(normalized_df)} products")

    if all_data:

        combined_df = pd.concat(all_data, ignore_index=True)

        print("\n===== COMBINED DATASET =====")
        print("Total products:", len(combined_df))

        print("\nProducts by platform:")
        print(combined_df["platform"].value_counts())

        output_file = Path("data/processed/cartwise_normalized.csv")
        combined_df.to_csv(output_file, index=False)

        print(f"\nSaved combined dataset to {output_file}")

    else:
        print("\nNo Excel datasets found. Existing main dataset left untouched.")

    print("\n===== QUICKCOMMERCE NORMALIZATION =====")
    process_quickcommerce_files()
