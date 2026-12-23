
import os
import re
import json
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_env_path = PROJECT_ROOT / ".env"

from dotenv import load_dotenv
load_dotenv(load_env_path)

API_KEY = os.getenv("QUICKCOMMERCE_API_KEY")

API_URL = "https://api.quickcommerceapi.com/v1/search"

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw" / "quickcommerce"
INTERIM_DATA_DIR = PROJECT_ROOT / "data" / "interim" / "quickcommerce"

RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
INTERIM_DATA_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. API SEARCH
# --------------------------------------------------

def search_products(query, latitude, longitude, pincode, platform):
    """Fetch products from the QuickCommerce API."""

    if not API_KEY:
        raise ValueError(
            "API key not found. Check QUICKCOMMERCE_API_KEY in .env"
        )

    headers = {
        "X-API-Key": API_KEY
    }

    params = {
        "q": query,
        "lat": latitude,
        "lon": longitude,
        "platform": platform
    }

    if pincode:
        params["pincode"] = pincode

    try:
        response = requests.get(
            API_URL,
            headers=headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()
        return response.json()

    except requests.exceptions.Timeout:
        raise RuntimeError("API request timed out.")

    except requests.exceptions.HTTPError as error:
        raise RuntimeError(
            f"API returned an HTTP error: {error}"
        )

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"API connection failed: {error}"
        )

    except ValueError:
        raise RuntimeError("API returned invalid JSON.")


# --------------------------------------------------
# 3. STANDARDIZE API RESPONSE
# --------------------------------------------------

def standardize_products(data, platform, pincode):
    """Convert API products into CartWise's standard format."""

    try:
        products = data["data"]["products"]
    except (KeyError, TypeError):
        raise ValueError(
            "Unexpected API response structure. "
            "Could not find data.products."
        )

    if not isinstance(products, list):
        raise ValueError("API products field is not a list.")

    standardized = []

    collection_timestamp = datetime.now().isoformat()

    for product in products:
        if not isinstance(product, dict):
            continue

        platform_info = product.get("platform") or {}

        if not isinstance(platform_info, dict):
            platform_info = {}

        standardized.append({
            "platform": platform,
            "pincode": pincode,
            "product_id": product.get("id"),
            "product_name": product.get("name"),
            "brand": product.get("brand"),
            "price": product.get("offer_price"),
            "mrp": product.get("mrp"),
            "quantity": product.get("quantity"),
            "available": product.get("available"),
            "inventory": product.get("inventory"),
            "eta": platform_info.get("sla"),
            "store_id": product.get("store_id"),
            "timestamp": collection_timestamp
        })

    return standardized


# --------------------------------------------------
# 4. SAVE RAW API RESPONSE
# --------------------------------------------------

def save_raw_response(data, filename):
    """Preserve the original API response as JSON."""

    filepath = RAW_DATA_DIR / filename

    with open(filepath, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    print(f"Raw API response saved: {filepath}")


# --------------------------------------------------
# 5. SAVE STANDARDIZED DATA
# --------------------------------------------------

def save_products(products, filename):
    """Save standardized listings as CSV."""

    df = pd.DataFrame(products)

    filepath = INTERIM_DATA_DIR / filename

    df.to_csv(filepath, index=False)

    print(f"Saved {len(df)} products to {filepath}")

    return df


# --------------------------------------------------
# 6. REUSABLE COLLECTION FUNCTION
# --------------------------------------------------

def collect_products(query, latitude, longitude, pincode, platform):
    """Search, standardize and save products for one platform."""

    print(f"\nSearching {platform} for: {query}")

    data = search_products(
        query,
        latitude,
        longitude,
        pincode,
        platform
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    safe_query = re.sub(r"[^a-zA-Z0-9]+", "_", query).strip("_")
    safe_platform = re.sub(
        r"[^a-zA-Z0-9]+", "_", platform
    ).strip("_")

    base_name = f"{safe_platform}_{safe_query}_{timestamp}"

    save_raw_response(
        data,
        f"{base_name}.json"
    )

    products = standardize_products(
        data,
        platform,
        pincode
    )

    df = save_products(
        products,
        f"{base_name}.csv"
    )

    print(f"Products collected: {len(df)}")

    return df

# --------------------------------------------------
# 7. MULTI-PLATFORM COLLECTION
# --------------------------------------------------

def collect_multiple_platforms(
    query,
    latitude,
    longitude,
    pincode,
    platforms
):
    """Collect the same product query across multiple platforms."""

    results = []

    for platform in platforms:
        try:
            df = collect_products(
                query=query,
                latitude=latitude,
                longitude=longitude,
                pincode=pincode,
                platform=platform
            )

            results.append(df)

        except Exception as error:
            print(f"Failed for {platform}: {error}")

    if results:
        combined = pd.concat(results, ignore_index=True)
        print(f"\nTotal products collected: {len(combined)}")
        return combined

    print("\nNo products collected.")
    return pd.DataFrame()

# --------------------------------------------------
# 8. MULTI-PLATFORM TEST COLLECTION
# --------------------------------------------------

if __name__ == "__main__":

    latitude = os.getenv("CARTWISE_LATITUDE")
    longitude = os.getenv("CARTWISE_LONGITUDE")

    if not latitude or not longitude:
        raise ValueError(
            "Set CARTWISE_LATITUDE and CARTWISE_LONGITUDE in .env"
        )

    latitude = float(latitude)
    longitude = float(longitude)

    pincode = "110085"
    query = "shampoo"

    platforms = [
        "BlinkIt",
        "Zepto",
        "Swiggy",
        "BigBasket",
        "DMart",
        "JioMart",
        "Minutes"
    ]

    combined_df = collect_multiple_platforms(
        query=query,
        latitude=latitude,
        longitude=longitude,
        pincode=pincode,
        platforms=platforms
    )

    print("\nCollection summary:")
    if not combined_df.empty:
        print(combined_df.groupby("platform").size())
        print("\nTotal products:", len(combined_df))
