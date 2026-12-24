from collections import Counter

from ml.pipeline.ingestion import ingest_source
from ml.pipeline.source_registry import load_source_config
from ml.pipeline.validation import validate_source_data
from ml.pipeline.normalization import normalize_records
from ml.pipeline.identity_registry import load_identity_registry
from ml.pipeline.identity_resolver import (
    load_canonical_catalogue,
    resolve_product_identity,
)

def run_pipeline(source_id):
    """
    Execute the universal data pipeline for one source.
    """

    print(f"\nStarting pipeline: {source_id}")

    # 1. Load source configuration
    source = load_source_config(source_id)

    # 2. Ingest source records
    df = ingest_source(source_id)

    # 3. Validate records
    validation_report = validate_source_data(df, source)

    print("\nValidation report:")
    print(validation_report)

    if not validation_report["valid"]:
        raise ValueError(
            "Source validation failed. Identity resolution stopped."
        )

    # 4. Normalise records
    normalized_df = normalize_records(df, source)

    print(f"\nNormalised records: {len(normalized_df)}")

    # 5. Load reference data ONCE
    registry = load_identity_registry()
    catalogue = load_canonical_catalogue()

    print(f"Registry identities: {len(registry)}")
    print(f"Canonical products: {len(catalogue)}")

    # 6. Resolve identities
    results = []

    for _, row in normalized_df.iterrows():

        incoming = row.to_dict()

        result = resolve_product_identity(
            incoming=incoming,
            source_id=source_id,
            source_record_id=row["barcode"],
            registry=registry,
            catalogue=catalogue,
        )

        results.append(result)

    # 7. Summarise results
    status_counts = Counter(
        result["status"] for result in results
    )

    print("\nIdentity resolution summary:")
    print(f"Total records: {len(results)}")

    for status, count in sorted(status_counts.items()):
        print(f"{status}: {count}")

    return {
        "source_id": source_id,
        "total_records": len(results),
        "validation": validation_report,
        "status_counts": dict(status_counts),
        "results": results,
    }