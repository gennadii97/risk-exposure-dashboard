from fastapi import APIRouter
from app.api.v1 import exposure, instruments

router = APIRouter()
router.include_router(exposure.router)
router.include_router(instruments.router)