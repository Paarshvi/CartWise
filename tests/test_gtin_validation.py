
import pytest

from ml.pipeline.canonical_matching import get_barcode_status
from ml.pipeline.canonical_matching import decide_product_match


@pytest.mark.parametrize(
    "barcode",
    [
        "96385074",          # GTIN-8
        "036000291452",      # GTIN-12
        "4006381333931",     # GTIN-13
        "10012345000017",    # GTIN-14
    ],
)
def test_valid_gtin_formats(barcode):
    assert get_barcode_status(barcode) == "valid_gtin"


@pytest.mark.parametrize(
    "barcode, expected",
    [
        (None, "missing"),
        ("", "missing"),
        ("   ", "missing"),
        ("ABC123456789", "invalid_format"),
        ("1234567", "nonstandard_length"),
        ("123456789012345", "nonstandard_length"),
        ("4006381333932", "invalid_checksum"),
        ("036000291453", "invalid_checksum"),
    ],
)
def test_invalid_gtin_values(barcode, expected):
    assert get_barcode_status(barcode) == expected

def test_different_valid_gtins_never_match():
    incoming = {
        "barcode": "4006381333931",
        "product_name": "Amul Butter 500 g",
        "brand": "Amul",
        "quantity_value": 500,
        "quantity_unit": "g",
    }

    existing = {
        "barcode": "036000291452",
        "product_name": "Amul Butter 500 g",
        "brand": "Amul",
        "quantity_value": 500,
        "quantity_unit": "g",
    }

    result = decide_product_match(incoming, existing)

    assert result["decision"] == "no_match"
    assert result["score"] == 0.0
    assert "different_valid_gtins" in result["conflicts"]


def test_same_valid_gtin_matches_exactly():
    incoming = {
        "barcode": "4006381333931",
        "product_name": "Product A",
        "brand": "Brand A",
    }

    existing = {
        "barcode": "4006381333931",
        "product_name": "Product A",
        "brand": "Brand A",
    }

    result = decide_product_match(incoming, existing)

    assert result["decision"] == "exact_gtin_match"
    assert result["score"] == 1.0
    assert result["requires_review"] is False

def test_invalid_gtin_does_not_create_exact_match():
    incoming = {
        "barcode": "4006381333932",
        "product_name": "Product A",
        "brand": "Brand A",
    }

    existing = {
        "barcode": "4006381333932",
        "product_name": "Product A",
        "brand": "Brand A",
    }

    result = decide_product_match(incoming, existing)

    assert result["decision"] != "exact_gtin_match"


def test_different_brands_prevent_matching():
    incoming = {
        "product_name": "Butter 500 g",
        "brand": "Amul",
    }

    existing = {
        "product_name": "Butter 500 g",
        "brand": "Mother Dairy",
    }

    result = decide_product_match(incoming, existing)

    assert result["decision"] == "no_match"
    assert "different_brands" in result["conflicts"]
    assert result["requires_review"] is True


def test_different_quantities_prevent_matching():
    incoming = {
        "product_name": "Milk",
        "brand": "Amul",
        "quantity_value": 500,
        "quantity_unit": "ml",
    }

    existing = {
        "product_name": "Milk",
        "brand": "Amul",
        "quantity_value": 1,
        "quantity_unit": "L",
    }

    result = decide_product_match(incoming, existing)

    assert result["decision"] == "no_match"
    assert "different_pack_sizes" in result["conflicts"]
    assert result["requires_review"] is True


def test_different_product_forms_prevent_matching():
    incoming = {
        "product_name": "Turmeric Powder",
        "brand": "Brand A",
    }

    existing = {
        "product_name": "Turmeric Liquid",
        "brand": "Brand A",
    }

    result = decide_product_match(incoming, existing)

    assert result["decision"] == "no_match"
    assert "different_product_forms" in result["conflicts"]
    assert result["requires_review"] is True
