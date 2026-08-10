from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import AuditLog, User
from ..security import ensure_role, flash, hash_password, validate_csrf, verify_password
from ..utils import bool_from_form
from ..web import add_audit, render

router = APIRouter(prefix="/usuarios", tags=["Usuários"])
account_router = APIRouter(tags=["Conta e auditoria"])
VALID_ROLES = {"admin", "operator", "viewer"}


def _apply_user(user: User, form, *, require_password: bool) -> None:
    username = str(form.get("username", "")).strip()
    full_name = str(form.get("full_name", "")).strip()
    role = str(form.get("role", "operator")).strip()
    password = str(form.get("password", ""))
    if not username or not full_name:
        raise ValueError("Usuário e nome completo são obrigatórios.")
    if role not in VALID_ROLES:
        raise ValueError("Perfil inválido.")
    if require_password and not password:
        raise ValueError("Senha é obrigatória.")
    user.username = username
    user.full_name = full_name
    user.role = role
    user.active = bool_from_form(form.get("active"))
    if password:
        user.password_hash = hash_password(password)


@router.get("")
def list_users(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    items = db.scalars(select(User).order_by(User.full_name)).all()
    return render(request, "users/list.html", {"section": "users", "users": items})


@router.get("/novo")
def new_user_page(request: Request):
    ensure_role(request, "admin")
    return render(
        request,
        "users/form.html",
        {
            "section": "users",
            "user_item": User(active=True, role="operator"),
            "mode": "create",
        },
    )


@router.post("/novo")
async def create_user(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    item = User()
    try:
        _apply_user(item, form, require_password=True)
        db.add(item)
        db.flush()
        add_audit(
            db,
            request,
            "create",
            "user",
            item.id,
            username=item.username,
            role=item.role,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Este nome de usuário já está em uso."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "users/form.html",
            {
                "section": "users",
                "user_item": item,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Usuário cadastrado.", "success")
    return RedirectResponse("/usuarios", status_code=303)


@router.get("/{user_id}/editar")
def edit_user_page(user_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    item = db.get(User, user_id)
    if item is None:
        raise HTTPException(404)
    return render(
        request,
        "users/form.html",
        {"section": "users", "user_item": item, "mode": "edit"},
    )


@router.post("/{user_id}/editar")
async def edit_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    item = db.get(User, user_id)
    if item is None:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    was_active_admin = item.role == "admin" and item.active
    try:
        _apply_user(item, form, require_password=False)
        if request.state.user.id == item.id and not item.active:
            raise ValueError("Você não pode inativar o próprio usuário.")
        if was_active_admin and (item.role != "admin" or not item.active):
            other_active_admins = (
                db.scalar(
                    select(func.count())
                    .select_from(User)
                    .where(
                        User.id != item.id,
                        User.role == "admin",
                        User.active.is_(True),
                    )
                )
                or 0
            )
            if other_active_admins == 0:
                raise ValueError(
                    "O último administrador ativo não pode ser rebaixado ou inativado."
                )
        add_audit(
            db,
            request,
            "update",
            "user",
            item.id,
            username=item.username,
            role=item.role,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Este nome de usuário já está em uso."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "users/form.html",
            {
                "section": "users",
                "user_item": item,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Usuário atualizado.", "success")
    return RedirectResponse("/usuarios", status_code=303)


@router.post("/{user_id}/excluir")
async def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    item = db.get(User, user_id)
    if item is None:
        raise HTTPException(404)
    if request.state.user.id == item.id:
        flash(request, "Você não pode excluir o próprio usuário.", "error")
        return RedirectResponse("/usuarios", status_code=303)
    if item.role == "admin" and item.active:
        active_admins = (
            db.scalar(
                select(func.count())
                .select_from(User)
                .where(User.role == "admin", User.active.is_(True))
            )
            or 0
        )
        if active_admins <= 1:
            flash(
                request, "O último administrador ativo não pode ser excluído.", "error"
            )
            return RedirectResponse("/usuarios", status_code=303)
    username = item.username
    db.delete(item)
    add_audit(db, request, "delete", "user", user_id, username=username)
    db.commit()
    flash(request, "Usuário excluído.", "success")
    return RedirectResponse("/usuarios", status_code=303)


@account_router.get("/minha-conta/senha")
def password_page(request: Request):
    return render(request, "users/password.html", {"section": "account"})


@account_router.post("/minha-conta/senha")
async def change_password(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    item = db.get(User, request.state.user.id)
    current_password = str(form.get("current_password", ""))
    new_password = str(form.get("new_password", ""))
    confirmation = str(form.get("confirmation", ""))
    if not verify_password(current_password, item.password_hash):
        flash(request, "Senha atual incorreta.", "error")
        return RedirectResponse("/minha-conta/senha", status_code=303)
    if new_password != confirmation:
        flash(request, "A confirmação da nova senha não confere.", "error")
        return RedirectResponse("/minha-conta/senha", status_code=303)
    try:
        item.password_hash = hash_password(new_password)
    except ValueError as exc:
        flash(request, str(exc), "error")
        return RedirectResponse("/minha-conta/senha", status_code=303)
    add_audit(db, request, "change_password", "user", item.id)
    db.commit()
    flash(request, "Senha alterada.", "success")
    return RedirectResponse("/", status_code=303)


@account_router.get("/auditoria")
def audit_log(
    request: Request, entity: str = "", action: str = "", db: Session = Depends(get_db)
):
    ensure_role(request, "admin")
    stmt = select(AuditLog).options(joinedload(AuditLog.user))
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    entries = db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(500)).all()
    return render(
        request,
        "audit/list.html",
        {
            "section": "audit",
            "entries": entries,
            "filter_entity": entity,
            "filter_action": action,
        },
    )
