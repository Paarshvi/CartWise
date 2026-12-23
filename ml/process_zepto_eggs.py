
import json
import pandas as pd
from pathlib import Path

from normalize_products import normalize_products

# Paths
input_file = Path("data/raw/zepto_eggs_sample.json")
output_file = Path("data/interim/zepto_eggs_normalized.csv")

# Load raw JSON
with open(input_file, "r") as file:
    data = json.load(file)

products = data["data"]["products"]

rows = []

for product in products:
    rows.append({
        "product_id": product["id"],
        "platform": "Zepto",
        "product_name": product["name"],
        "brand": product["brand"],
        "mrp": product["mrp"],
        "category": "Eggs & Poultry",
        "subcategory": "Eggs",
        "quantity": product["quantity"],
        "timestamp": None,
        "image_url": product["images"][0] if product["images"] else None,
        "deeplink": product["deeplink"]
    })

df = pd.DataFrame(rows)

# Normalize using existing pipeline
normalized_df = normalize_products(df)

output_file.parent.mkdir(parents=True, exist_ok=True)
normalized_df.to_csv(output_file, index=False)

print("Raw products:", len(df))
print("Normalized products:", len(normalized_df))
print("\nNormalized egg listings:")
print(
    normalized_df[
        ["product_name", "brand", "quantity",
         "quantity_value", "quantity_unit", "pack_count"]
    ].to_string(index=False)
)

print("\nSaved to:", output_file)
