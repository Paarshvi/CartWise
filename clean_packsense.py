
import pandas as pd

df = pd.read_csv(
    "data/raw/external/india_products.csv",
    dtype={"code": str}
)

x = df[
    df["product_name"].notna()
    & df["brands"].notna()
    & (df["pnns_groups_1"] == "unknown")
].copy()

tags = x["categories_tags"].fillna("").str.lower()
names = x["product_name"].fillna("").str.lower()
brands = x["brands"].fillna("").str.lower()

include = {
    "en:plant-based-foods-and-beverages",
    "en:plant-based-foods",
    "en:snacks",
    "en:condiments",
    "en:spices",
    "en:herbs-and-spices",
    "en:beverages",
    "en:dairies",
    "en:seeds",
    "en:teas",
    "en:coffees",
    "en:flours",
    "en:salts",
    "en:spreads",
    "en:food-additives",
    "en:food",
    "en:groceries"
}

exclude = {
    "en:dietary-supplements",
    "en:bodybuilding-supplements",
    "en:protein-powders",
    "en:whey-powder",
    "en:non-food-products",
    "en:alcoholic-beverages"
}

tag_sets = tags.apply(lambda t: set(t.split("|")))

has_grocery = tag_sets.apply(lambda t: bool(t & include))
has_excluded = tag_sets.apply(lambda t: bool(t & exclude))

bad_name = names.str.contains(
    r"brandy|whisky|whiskey|vodka|wine|beer|rum|protein powder|whey protein|whey isolate|protein supplement|supplement",
    regex=True
)

bad_brand = brands.str.contains(
    r"weinbrand|brandy|herbalife",
    regex=True
)

zero_quantity = pd.to_numeric(
    x["product_quantity"], errors="coerce"
).eq(0)

invalid_name = (
    names.str.match(r"^(a+|h+|unknown|test|n/?a)$")
    | (names.str.len() < 3)
)

keep = (
    has_grocery
    & ~has_excluded
    & ~bad_name
    & ~bad_brand
    & ~zero_quantity
    & ~invalid_name
)

clean = x[keep].copy()

output = "data/interim/packsense_grocery_candidates.csv"
clean.to_csv(output, index=False)

print("Saved records:", len(clean))
print("Output:", output)



