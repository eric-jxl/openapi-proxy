from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from .. import crud, schemas
from ..database import get_db

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, db: AsyncSession = Depends(get_db)):
    summary = await crud.get_summary(db)
    logs = await crud.list_recent_logs(db, limit=30)
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"summary": summary, "logs": logs},
    )


@router.get("/api/dashboard/summary", response_model=schemas.DashboardSummary)
async def dashboard_summary(db: AsyncSession = Depends(get_db)):
    summary = await crud.get_summary(db)
    return schemas.DashboardSummary(**summary)


@router.get("/api/dashboard/logs", response_model=list[schemas.ProxyLogResponse])
async def dashboard_logs(limit: int = 100, db: AsyncSession = Depends(get_db)):
    logs = await crud.list_recent_logs(db, limit=limit)
    return [schemas.ProxyLogResponse.model_validate(item) for item in logs]
