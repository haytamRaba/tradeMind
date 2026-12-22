"""Public Moroccan market and news listings for the trading lab."""

from typing import Literal

from fastapi import APIRouter

from app.market_data.morocco import market_data, news_data

router = APIRouter(tags=["Morocco market"])


@router.get("/morocco/market")
def get_morocco_market():
    return market_data()


@router.get("/morocco/news/{category}")
def get_morocco_news(category: Literal["overview", "economics"]):
    return news_data(category)
