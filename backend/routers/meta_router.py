"""
Metadata router for app summary and dataset/model status.
"""

from fastapi import APIRouter

from api_models import AppSummaryResponse
from metadata_service import app_summary

router = APIRouter(prefix="/api/meta", tags=["Meta"])


@router.get("/summary", response_model=AppSummaryResponse)
def get_summary():
    return app_summary()
