from backend.app.database.connection import db


def setup_database():
    # Create collections if they do not already exist
    collections = [
        "product_listings",
        "products",
        "price_history"
    ]

    existing = db.list_collection_names()

    for collection in collections:
        if collection not in existing:
            db.create_collection(collection)
            print(f"Created collection: {collection}")
        else:
            print(f"Collection already exists: {collection}")

    # Product listing indexes
    db.product_listings.create_index(
        "product_id",
        unique=True
    )

    db.product_listings.create_index("platform")
    db.product_listings.create_index("normalized_name")
    db.product_listings.create_index("brand")
    db.product_listings.create_index("category")

    db.product_listings.create_index([
        ("platform", 1),
        ("normalized_name", 1)
    ])

    # Canonical product indexes
    db.products.create_index("normalized_name")
    db.products.create_index("brand")
    db.products.create_index("category")

    # Price history indexes
    db.price_history.create_index([
        ("product_id", 1),
        ("timestamp", -1)
    ])

    print("\nMongoDB collections and indexes are ready!")


if __name__ == "__main__":
    setup_database()
