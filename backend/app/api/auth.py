from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.crud import (
    get_user_by_email,
    authenticate_user,
    create_user,
    get_company,
    add_audit_log,
)
from app.auth import create_access_token, get_password_hash
from app.models import User
from app.schemas import UserCreate, UserOut, UserLogin

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=False,  # set True behind HTTPS
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post("/login")
def login(response: Response, login: UserLogin, request: Request, db: Session = Depends(deps.get_db)):
    user = authenticate_user(db, login.email, login.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token({"sub": str(user.id), "email": user.email, "role": user.role})
    _set_auth_cookie(response, token)
    add_audit_log(db, "login", "user", str(user.id), None, user, request.client.host if request.client else None)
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
def register(user_in: UserCreate, db: Session = Depends(deps.get_db)):
    company = get_company(db)
    if not company:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company not configured. Setup company first.")
    if get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = create_user(db, user_in, company.id)
    return user
