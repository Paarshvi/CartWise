
from pathlib import Path
import json
import pandas as pd

from ml.pipeline.source_registry import load_source_config, PROJECT_ROOT


def read_source_file(source):
    """Read a supported source file into a DataFrame."""

    file_path = PROJECT_ROOT / source["path"]

    if not file_path.exists():
        raise FileNotFoundError(
            f"Source file not found: {file_path}"
        )

    file_type = source["type"].lower()
    options = source.get("options", {})

    if file_type == "csv":
        return pd.read_csv(
            file_path,
            encoding=options.get("encoding", "utf-8"),
            sep=options.get("delimiter", ","),
            dtype={"code": str}
        )

    if file_type == "xlsx":
        return pd.read_excel(file_path)

    if file_type == "json":
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        records_path = options.get("records_path")

        if records_path:
            for key in records_path.split("."):
                data = data[key]

        return pd.json_normalize(data)

    raise ValueError(
        f"Unsupported source type: {file_type}"
    )



def map_source_fields(df, source):
    """Map source-specific columns to CartWise field names."""

    field_mapping = source["field_mapping"]

    missing_columns = [
        column
        for column in field_mapping.values()
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing source columns: {missing_columns}"
        )

    mapped_data = {
        target_column: df[source_column]
        for target_column, source_column in field_mapping.items()
    }

    return pd.DataFrame(mapped_data, index=df.index).copy()



def ingest_source(source_id):
    """Load, map and annotate a configured data source."""

    source = load_source_config(source_id)

    print(f"\nIngesting source: {source['name']}")

    raw_df = read_source_file(source)

    print("Raw records:", len(raw_df))

    mapped_df = map_source_fields(
        raw_df,
        source
    )

    mapped_df["source"] = source["name"]
    mapped_df["source_id"] = source["id"]
    mapped_df["record_type"] = source["record_type"]

    print("Mapped records:", len(mapped_df))
    print("Mapped columns:", len(mapped_df.columns))

    return mapped_df

