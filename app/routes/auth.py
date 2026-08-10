from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..security import flash, get_csrf_token, validate_csrf, verify_password
from ..web import render

router = APIRouter()


@router.get("/login")
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)
    return render(request, "login.html", {"section": "login"})


@router.post("/login")
async def login(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    username = str(form.get("username", "")).strip()
    password = str(form.get("password", ""))
    user = db.scalars(select(User).where(User.username == username)).first()
    if not user or not user.active or not verify_password(password, user.password_hash):
        flash(request, "Usuário ou senha inválidos.", "error")
        return RedirectResponse("/login", status_code=303)
    request.session.clear()
    request.session["user_id"] = user.id
    get_csrf_token(request)
    flash(request, f"Bem-vindo, {user.full_name}.", "success")
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
async def logout(request: Request):
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
