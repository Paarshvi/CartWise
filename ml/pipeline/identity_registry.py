
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CANONICAL_PATH = (
    PROJECT_ROOT / "data/processed/canonical_products.csv"
)

SOURCE_PATH = (
    PROJECT_ROOT / "data/interim/packsense_grocery_candidates.csv"
)

REGISTRY_PATH = (
    PROJECT_ROOT / "data/processed/canonical_identity_registry.csv"
)


REGISTRY_COLUMNS = [
    "identity_type",
    "identity_namespace",
    "identity_value",
    "canonical_product_id",
    "source_id",
]


def build_initial_registry():
    """
    Bootstrap the identity registry while preserving
    every existing canonical product ID.
    """

    canonical = pd.read_csv(
        CANONICAL_PATH,
        dtype={"barcode": "string"}
    )

    source = pd.read_csv(
        SOURCE_PATH,
        dtype={"code": "string"}
    )

    # Source codes must be present and unique.
    if source["code"].isna().any():
        raise ValueError("Source contains missing codes.")

    if source["code"].duplicated().any():
        raise ValueError("Source contains duplicate codes.")

    # Canonical barcodes must also be unique.
    if canonical["barcode"].isna().any():
        raise ValueError("Canonical catalogue contains missing barcodes.")

    if canonical["barcode"].duplicated().any():
        raise ValueError("Canonical catalogue contains duplicate barcodes.")

    # Match existing canonical records to their original
    # PackSense source records using the exact code.
    merged = canonical.merge(
        source[["code"]],
        left_on="barcode",
        right_on="code",
        how="left",
        validate="one_to_one",
        indicator=True
    )

    unmatched = merged[merged["_merge"] != "both"]

    if not unmatched.empty:
        raise ValueError(
            f"{len(unmatched)} canonical records could not "
            "be matched to PackSense source codes."
        )

    rows = []

    for _, record in merged.iterrows():
        canonical_id = record["canonical_product_id"]
        source_code = str(record["code"]).strip()
        barcode = str(record["barcode"]).strip()
        barcode_status = record["barcode_status"]

        # Every PackSense record gets a source-specific identity.
        rows.append({
            "identity_type": "source_record",
            "identity_namespace": "packsense_india",
            "identity_value": source_code,
            "canonical_product_id": canonical_id,
            "source_id": "packsense_india",
        })

        # Only valid GTINs receive global barcode identities.
        if barcode_status == "valid_gtin":
            rows.append({
                "identity_type": "gtin",
                "identity_namespace": "global",
                "identity_value": barcode,
                "canonical_product_id": canonical_id,
                "source_id": "packsense_india",
            })

    registry = pd.DataFrame(rows, columns=REGISTRY_COLUMNS)

    # Ensure each identity maps to exactly one canonical product.
    duplicate_identities = registry.duplicated(
        subset=[
            "identity_type",
            "identity_namespace",
            "identity_value"
        ],
        keep=False
    )

    if duplicate_identities.any():
        raise ValueError("Duplicate identities detected in registry.")

    # Never overwrite an existing registry during bootstrap.
    if REGISTRY_PATH.exists():
        raise FileExistsError(
            f"Registry already exists: {REGISTRY_PATH}"
        )

    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)

    registry.to_csv(REGISTRY_PATH, index=False)

    print("Identity registry created successfully.")
    print("Registry records:", len(registry))
    print("Source identities:", (registry["identity_type"] == "source_record").sum())
    print("GTIN identities:", (registry["identity_type"] == "gtin").sum())
    print("Unique canonical products:", registry["canonical_product_id"].nunique())
    print("Saved to:", REGISTRY_PATH)


def load_identity_registry():
    """Load and validate the persistent identity registry."""

    if not REGISTRY_PATH.exists():
        raise FileNotFoundError(
            "Identity registry does not exist. "
            "Run the bootstrap first."
        )

    registry = pd.read_csv(
        REGISTRY_PATH,
        dtype={
            "identity_value": "string",
            "canonical_product_id": "string",
        }
    )

    identity_key = [
        "identity_type",
        "identity_namespace",
        "identity_value"
    ]

    if registry.duplicated(subset=identity_key).any():
        raise ValueError("Registry contains duplicate identities.")

    return registry


def find_canonical_id(
    identity_type,
    identity_value,
    identity_namespace,
    registry=None
):
    """
    Resolve an existing identity to its canonical product ID.

    Accepts an optional preloaded registry to avoid repeated CSV reads.
    """

    if identity_value is None or pd.isna(identity_value):
        return None

    identity_value = str(identity_value).strip()

    if not identity_value:
        return None

    if registry is None:
        registry = load_identity_registry()

    matches = registry[
        (registry["identity_type"] == identity_type)
        & (registry["identity_namespace"] == identity_namespace)
        & (registry["identity_value"] == identity_value)
    ]

    if matches.empty:
        return None

    if len(matches) > 1:
        raise ValueError(
            f"Identity resolves to multiple products: {identity_value}"
        )

    return matches.iloc[0]["canonical_product_id"]

def register_identity(
    identity_type,
    identity_value,
    identity_namespace,
    source_id,
    canonical_product_id=None
):
    """
    Register an identity against a canonical product.

    Existing identities retain their original mapping.
    New identities can be attached to an existing canonical ID.
    A new canonical ID is created only when no ID is supplied.
    """

    if identity_value is None or pd.isna(identity_value):
        raise ValueError("Identity value cannot be empty.")

    identity_value = str(identity_value).strip()

    if not identity_value:
        raise ValueError("Identity value cannot be empty.")

    registry = load_identity_registry()

    identity_key = (
        (registry["identity_type"] == identity_type)
        & (registry["identity_namespace"] == identity_namespace)
        & (registry["identity_value"] == identity_value)
    )

    existing = registry[identity_key]

    # Existing identity: never silently remap it.
    if not existing.empty:
        if len(existing) > 1:
            raise ValueError("Identity has multiple canonical mappings.")

        existing_id = existing.iloc[0]["canonical_product_id"]

        if (
            canonical_product_id is not None
            and canonical_product_id != existing_id
        ):
            raise ValueError(
                "Identity is already assigned to a different "
                "canonical product."
            )

        return existing_id

    registered_ids = set(registry["canonical_product_id"])

    # Attach the new identity to an explicitly resolved product.
    if canonical_product_id is not None:

        if canonical_product_id not in registered_ids:
            raise ValueError(
                "Cannot attach identity to an unknown canonical ID."
            )

    # Otherwise allocate a genuinely new canonical ID.
    else:
        numbers = (
            registry["canonical_product_id"]
            .dropna()
            .str.extract(r"^CW-PK-(\d+)$")[0]
            .dropna()
            .astype(int)
        )

        next_number = numbers.max() + 1

        canonical_product_id = f"CW-PK-{next_number:06d}"

    new_record = pd.DataFrame([{
        "identity_type": identity_type,
        "identity_namespace": identity_namespace,
        "identity_value": identity_value,
        "canonical_product_id": canonical_product_id,
        "source_id": source_id,
    }])

    updated = pd.concat(
        [registry, new_record],
        ignore_index=True
    )

    temporary_path = REGISTRY_PATH.with_suffix(".tmp")
    updated.to_csv(temporary_path, index=False)
    temporary_path.replace(REGISTRY_PATH)

    return canonical_product_id
