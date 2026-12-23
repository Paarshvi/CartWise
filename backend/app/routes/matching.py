
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.ml_service import match_product


router = APIRouter(
    prefix="/products",
    tags=["Product Matching"]
)


class MatchRequest(BaseModel):
    product_name: str = Field(..., min_length=1)
    platform: str = Field(..., min_length=1)
    min_score: float = Field(default=0.70, ge=0, le=1)


@router.post("/match")
def match_products_endpoint(request: MatchRequest):
    try:
        results = match_product(
            product_name=request.product_name,
            platform=request.platform,
            min_score=request.min_score
        )

        return {
            "product_name": request.product_name,
            "platform": request.platform,
            "count": len(results),
            "matches": results
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )
