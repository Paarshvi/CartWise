
from fastapi import APIRouter, HTTPException, Query

from backend.app.services.ml_service import search_products
from backend.app.database.connection import db


router = APIRouter(
    prefix="/products",
    tags=["Products"]
)


@router.get("/search")
def search_products_endpoint(
    q: str = Query(..., min_length=1, description="Product search query"),
    top_k: int = Query(10, ge=1, le=50)
):
    try:
        results = search_products(
            query=q,
            top_k=top_k
        )

        return {
            "query": q,
            "count": len(results),
            "results": results
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )


@router.get("/all")
def get_all_products(
    platform: str | None = None,
    limit: int = Query(50, ge=1, le=200)
):
    try:
        query = {}

        if platform:
            query["platform"] = {
                "$regex": f"^{platform}$",
                "$options": "i"
            }

        products = list(
            db.product_listings.find(
                query,
                {"_id": 0}
            ).limit(limit)
        )

        return {
            "count": len(products),
            "products": products
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
