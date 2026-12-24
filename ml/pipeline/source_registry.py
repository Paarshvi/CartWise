
from pathlib import Path
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config" / "data_sources"


def load_source_config(source_id):
    """
    Load and validate a data source configuration.
    """

    config_path = CONFIG_DIR / f"{source_id}.yaml"

    if not config_path.exists():
        raise FileNotFoundError(
            f"Source configuration not found: {config_path}"
        )

    with open(config_path, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict) or "source" not in config:
        raise ValueError("Configuration must contain a 'source' section.")

    source = config["source"]

    required_fields = [
        "id",
        "name",
        "type",
        "record_type",
        "path",
        "field_mapping"
    ]

    missing = [
        field for field in required_fields
        if field not in source
    ]

    if missing:
        raise ValueError(
            f"Missing required configuration fields: {missing}"
        )

    if source["record_type"] not in [
        "canonical_product",
        "retailer_listing"
    ]:
        raise ValueError(
            f"Unsupported record type: {source['record_type']}"
        )

    if not isinstance(source["field_mapping"], dict):
        raise ValueError("field_mapping must be a dictionary.")

    return source


def list_sources():
    """
    Return all registered source configuration names.
    """

    return sorted(
        path.stem
        for path in CONFIG_DIR.glob("*.yaml")
    )

