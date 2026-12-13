from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.core.limiter import limiter
from app.crud import (
    get_user_by_email,
    authenticate_user,
    create_user,
    get_company,
    add_audit_log,
    audit_snapshot,
)
from app.auth import create_access_token, get_password_hash
from app import models, trial
from app.models import User
from app.schemas import UserCreate, UserOut, UserLogin

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post("/login")
@limiter.limit("10/minute")
def login(response: Response, login: UserLogin, request: Request, db: Session = Depends(deps.get_db)):
    user = authenticate_user(db, login.email, login.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    trial_started = trial.start_trial_on_login(db, user.company_id)
    token = create_access_token({"sub": str(user.id), "email": user.email, "role": user.role})
    _set_auth_cookie(response, token)
    ip_address = request.client.host if request.client else None
    add_audit_log(db, "login", "user", str(user.id), None, user, ip_address)
    if trial_started:
        db.expire_all()
        company = db.query(models.Company).filter(models.Company.id == user.company_id).first()
        if company:
            add_audit_log(
                db,
                "start_trial",
                "company",
                str(company.id),
                None,
                user,
                ip_address,
                after_values=audit_snapshot(
                    company, ["subscription_status", "trial_started_at", "trial_ends_at"]
                ),
            )
    db.commit()
    return {"user": UserOut.model_validate(user), "message": "Logged in"}


@router.post("/logout")
def logout(response: Response, request: Request, db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    response.delete_cookie(key="access_token", path="/")
    add_audit_log(db, "logout", "user", str(current_user.id), None, current_user, request.client.host if request.client else None)
    db.commit()
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(deps.get_current_user)):
    return current_user


@router.post("/register", response_model=UserOut)
def register(
    user_in: UserCreate,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    company = get_company(db)
    if not company:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company not configured. Setup company first.")
    if get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    if user_in.role not in ("admin", "employee"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Role must be admin or employee")
    user = create_user(db, user_in, company.id)
    return user
