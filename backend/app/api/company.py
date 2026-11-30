from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, Request, UploadFile, File
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import get_company, create_company, update_company, add_audit_log
from app.models import User, Company
from app.schemas import CompanyCreate, CompanyUpdate, CompanyOut

router = APIRouter(prefix="/company", tags=["company"])


@router.get("", response_model=CompanyOut, include_in_schema=False)
@router.get("/", response_model=CompanyOut)
def get_company_settings(current_user: User = Depends(deps.get_current_user), db: Session = Depends(deps.get_db)):
    company = get_company(db)
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not configured")
    return company


@router.post("/", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def create_company_settings(
    company_in: CompanyCreate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_admin),
):
    if get_company(db):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company already configured")
    company = create_company(db, company_in)
    add_audit_log(db, "create", "company", str(company.id), None, current_user, request.client.host if request.client else None)
    db.commit()
    return company


@router.put("", response_model=CompanyOut, include_in_schema=False)
@router.put("/", response_model=CompanyOut)
def update_company_settings(
    company_in: CompanyUpdate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_admin),
):
    if not get_company(db):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not configured")
    company = update_company(db, company_in)
    add_audit_log(db, "update", "company", str(company.id), None, current_user, request.client.host if request.client else None)
    db.commit()
    return company
