
import pandas as pd


def validate_source_data(df, source):
    """
    Validate mapped source records without deleting data.
    """

    rules = source.get("validation", {})

    required_fields = rules.get("required", [])
    optional_fields = rules.get("optional", [])

    errors = []
    warnings = []

    # Check required columns
    for field in required_fields:
        if field not in df.columns:
            errors.append(f"Missing required column: {field}")
            continue

        missing_count = (
            df[field].isna()
            | df[field].astype(str).str.strip().eq("")
        ).sum()

        if missing_count:
            errors.append(
                f"{field}: {missing_count} missing values"
            )

    # Check optional columns
    for field in optional_fields:
        if field not in df.columns:
            warnings.append(
                f"Optional column missing: {field}"
            )

    # Check quantity values
    if "quantity_value" in df.columns:
        numeric_values = pd.to_numeric(
            df["quantity_value"],
            errors="coerce"
        )

        invalid_count = (
            df["quantity_value"].notna()
            & numeric_values.isna()
        ).sum()

        if invalid_count:
            warnings.append(
                f"Invalid quantity values: {invalid_count}"
            )

    # Check barcode format without removing records
    if "barcode" in df.columns:
        barcode_values = df["barcode"].dropna().astype(str)

        invalid_barcodes = barcode_values[
            ~barcode_values.str.fullmatch(r"\d+")
        ]

        if len(invalid_barcodes):
            warnings.append(
                f"Non-numeric barcode values: {len(invalid_barcodes)}"
            )

    report = {
        "source_id": source["id"],
        "total_records": len(df),
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings
    }

    return report
