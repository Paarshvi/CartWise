from ml.price_engine import build_price_catalog
from backend.app.database.connection import db
from pymongo import UpdateOne


def import_products():
    df = build_price_catalog()

    records = df.astype(object).where(
        df.notna(), None
    ).to_dict(orient="records")

    operations = [
        UpdateOne(
            {"product_id": record["product_id"]},
            {"$set": record},
            upsert=True
        )
        for record in records
    ]

    result = db.product_listings.bulk_write(
        operations,
        ordered=False
    )

    print(f"Listings processed: {len(records)}")
    print(f"Inserted: {result.upserted_count}")
    print(f"Updated: {result.modified_count}")
    print(f"Total in MongoDB: {db.product_listings.count_documents({})}")


if __name__ == "__main__":
    import_products()
