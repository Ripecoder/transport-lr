from fastapi import APIRouter

from app.api import auth, company, lrs, tracking, dashboard, parties, summary, subscription

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(company.router)
api_router.include_router(lrs.router)
api_router.include_router(tracking.router)
api_router.include_router(dashboard.router)
api_router.include_router(parties.router)
api_router.include_router(summary.router)
api_router.include_router(subscription.router)
