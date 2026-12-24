
import pandas as pd
import pytest

from ml.pipeline import identity_resolver


def test_multiple_plausible_candidates_are_ambiguous(monkeypatch):
    catalogue = pd.DataFrame([
        {"canonical_product_id": "CW-001"},
        {"canonical_product_id": "CW-002"},
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        identity_resolver,
        "decide_product_match",
        lambda incoming, existing: {
            "decision": "review",
            "score": 0.80,
            "conflicts": [],
            "requires_review": True,
        },
    )

    result = identity_resolver.resolve_product_identity(
        incoming={"product_name": "Amul Milk"},
        source_id="test_source",
        source_record_id="TEST-001",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "ambiguous"
    assert result["requires_review"] is True
    assert len(result["candidates"]) == 2


def test_no_match_returns_new_identity_pending(monkeypatch):
    catalogue = pd.DataFrame([
        {"canonical_product_id": "CW-001"},
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        identity_resolver,
        "decide_product_match",
        lambda incoming, existing: {
            "decision": "no_match",
            "score": 0.20,
            "conflicts": [],
            "requires_review": False,
        },
    )

    result = identity_resolver.resolve_product_identity(
        incoming={"product_name": "Unlisted Product"},
        source_id="test_source",
        source_record_id="TEST-002",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "new_identity_pending"
    assert result["canonical_product_id"] is None
    assert result["requires_review"] is True


def test_existing_source_identity_returns_existing_canonical_id(monkeypatch):
    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: "CW-PK-000123",
    )

    result = identity_resolver.resolve_product_identity(
        incoming={"product_name": "Amul Butter"},
        source_id="packsense_india",
        source_record_id="1234567890123",
        registry=pd.DataFrame(),
        catalogue=pd.DataFrame(),
    )

    assert result["status"] == "existing_source_identity"
    assert result["canonical_product_id"] == "CW-PK-000123"
    assert result["requires_review"] is False


def test_registered_gtin_resolves_to_existing_canonical_product(monkeypatch):
    catalogue = pd.DataFrame([
        {
            "canonical_product_id": "CW-PK-000123",
            "barcode": "4006381333931",
            "barcode_status": "valid_gtin",
            "product_name": "Product A",
            "brand": "Brand A",
        }
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: (
            None if kwargs["identity_type"] == "source_record"
            else "CW-PK-000123"
        ),
    )

    registered = {}

    def fake_register_identity(**kwargs):
        registered.update(kwargs)

    monkeypatch.setattr(
        identity_resolver,
        "register_identity",
        fake_register_identity,
    )

    result = identity_resolver.resolve_product_identity(
        incoming={
            "barcode": "4006381333931",
            "product_name": "Product A",
            "brand": "Brand A",
        },
        source_id="test_source",
        source_record_id="TEST-003",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "exact_gtin_match"
    assert result["canonical_product_id"] == "CW-PK-000123"
    assert result["requires_review"] is False

    assert registered["identity_type"] == "source_record"
    assert registered["canonical_product_id"] == "CW-PK-000123"

def test_gtin_match_with_conflicts_requires_review(monkeypatch):
    catalogue = pd.DataFrame([
        {
            "canonical_product_id": "CW-PK-000123",
            "barcode": "4006381333931",
            "barcode_status": "valid_gtin",
            "product_name": "Product A",
            "brand": "Brand A",
        }
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: (
            None if kwargs["identity_type"] == "source_record"
            else "CW-PK-000123"
        ),
    )

    monkeypatch.setattr(
        identity_resolver,
        "register_identity",
        lambda **kwargs: pytest.fail(
            "Conflicting identity must not be registered automatically"
        ),
    )

    result = identity_resolver.resolve_product_identity(
        incoming={
            "barcode": "4006381333931",
            "product_name": "Product A",
            "brand": "Different Brand",
        },
        source_id="test_source",
        source_record_id="TEST-004",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "review_required"
    assert result["canonical_product_id"] == "CW-PK-000123"
    assert result["requires_review"] is True
    assert "different_brands" in result["conflicts"]

def test_gtin_match_with_conflicts_requires_review(monkeypatch):
    catalogue = pd.DataFrame([
        {
            "canonical_product_id": "CW-PK-000123",
            "barcode": "4006381333931",
            "barcode_status": "valid_gtin",
            "product_name": "Product A",
            "brand": "Brand A",
        }
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: (
            None if kwargs["identity_type"] == "source_record"
            else "CW-PK-000123"
        ),
    )

    monkeypatch.setattr(
        identity_resolver,
        "register_identity",
        lambda **kwargs: pytest.fail(
            "Conflicting identity must not be registered"
        ),
    )

    result = identity_resolver.resolve_product_identity(
        incoming={
            "barcode": "4006381333931",
            "product_name": "Product A",
            "brand": "Different Brand",
        },
        source_id="test_source",
        source_record_id="TEST-004",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "review_required"
    assert result["requires_review"] is True
    assert "different_brands" in result["conflicts"]


def test_high_confidence_single_candidate_requires_review(monkeypatch):
    catalogue = pd.DataFrame([
        {"canonical_product_id": "CW-001"},
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        identity_resolver,
        "decide_product_match",
        lambda incoming, existing: {
            "decision": "high_confidence",
            "score": 0.95,
            "conflicts": [],
            "requires_review": True,
        },
    )

    result = identity_resolver.resolve_product_identity(
        incoming={"product_name": "Amul Milk"},
        source_id="test_source",
        source_record_id="TEST-005",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "review_required"
    assert result["canonical_product_id"] == "CW-001"
    assert result["score"] == 0.95
    assert result["requires_review"] is True


def test_duplicate_canonical_gtin_identity_raises_error(monkeypatch):
    catalogue = pd.DataFrame([
        {"canonical_product_id": "CW-001"},
        {"canonical_product_id": "CW-001"},
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: (
            None if kwargs["identity_type"] == "source_record"
            else "CW-001"
        ),
    )

    monkeypatch.setattr(
        identity_resolver,
        "load_canonical_catalogue",
        lambda: catalogue,
    )

    with pytest.raises(ValueError, match="Expected one canonical product"):
        identity_resolver.resolve_product_identity(
            incoming={"barcode": "4006381333931"},
            source_id="test_source",
            source_record_id="TEST-006",
            registry=pd.DataFrame(),
        )


def test_ambiguous_candidates_are_not_automatically_registered(monkeypatch):
    catalogue = pd.DataFrame([
        {"canonical_product_id": "CW-001"},
        {"canonical_product_id": "CW-002"},
    ])

    monkeypatch.setattr(
        identity_resolver,
        "find_canonical_id",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        identity_resolver,
        "decide_product_match",
        lambda incoming, existing: {
            "decision": "review",
            "score": 0.80,
            "conflicts": [],
            "requires_review": True,
        },
    )

    monkeypatch.setattr(
        identity_resolver,
        "register_identity",
        lambda **kwargs: pytest.fail(
            "Ambiguous candidates must not be registered automatically"
        ),
    )

    result = identity_resolver.resolve_product_identity(
        incoming={"product_name": "Milk"},
        source_id="test_source",
        source_record_id="TEST-007",
        registry=pd.DataFrame(),
        catalogue=catalogue,
    )

    assert result["status"] == "ambiguous"
    assert result["requires_review"] is True
    assert len(result["candidates"]) == 2



