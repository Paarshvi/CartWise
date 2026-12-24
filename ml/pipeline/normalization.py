
import pandas as pd

from ml.normalize_products import (
    normalize_text,
    extract_quantity
)


def normalize_records(df, source):
    """
    Normalize canonical products and retailer listings
    using their shared CartWise fields.
    """

    df = df.copy()

    # Normalize product names
    if "product_name" in df.columns:
        df["normalized_name"] = (
            df["product_name"].apply(normalize_text)
        )

    # Normalize brand names
    if "brand" in df.columns:
        df["normalized_brand"] = (
            df["brand"].apply(normalize_text)
        )

    # Resolve quantity
    if "quantity" in df.columns:
        quantities = df["quantity"].apply(extract_quantity)

        parsed_values = quantities.apply(lambda x: x[0])
        parsed_units = quantities.apply(lambda x: x[1])
        parsed_packs = quantities.apply(lambda x: x[2])

        if "quantity_value" not in df.columns:
            df["quantity_value"] = parsed_values
        else:
            df["quantity_value"] = (
                df["quantity_value"].combine_first(parsed_values)
            )

        if "quantity_unit" not in df.columns:
            df["quantity_unit"] = parsed_units
        else:
            df["quantity_unit"] = (
                df["quantity_unit"].combine_first(parsed_units)
            )

        if "pack_count" not in df.columns:
            df["pack_count"] = parsed_packs

    # Ensure canonical quantity fields are numeric
    if "quantity_value" in df.columns:
        df["quantity_value"] = pd.to_numeric(
            df["quantity_value"],
            errors="coerce"
        )

    # Normalize quantity units
    if "quantity_unit" in df.columns:
        df["quantity_unit"] = (
            df["quantity_unit"]
            .astype("string")
            .str.strip()
            .str.lower()
        )

    # Track quantity availability
    if "quantity_value" in df.columns:
        df["quantity_status"] = df["quantity_value"].apply(
            lambda value: (
                "available" if pd.notna(value) else "missing"
            )
        )

    # Preserve source information
    df["source_id"] = source["id"]
    df["source"] = source["name"]
    df["record_type"] = source["record_type"]

    return df
