
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.ml_service import optimize_shopping_basket


router = APIRouter(
    prefix="/basket",
    tags=["Basket Optimization"]
)


class BasketRequest(BaseModel):
    basket_items: list[str] = Field(
        ...,
        min_length=1,
        description="Products requested by the user"
    )

    strategy: Literal[
        "cheapest",
        "fastest",
        "best_value"
    ] = "cheapest"

    min_score: float = Field(
        default=0.70,
        ge=0,
        le=1
    )


@router.post("/optimize")
def optimize_basket_endpoint(request: BasketRequest):

    try:
        result = optimize_shopping_basket(
            basket_items=request.basket_items,
            strategy=request.strategy,
            min_score=request.min_score
        )

        return result

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )
