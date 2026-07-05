from fastapi import APIRouter, Request, Form, Depends, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import Optional

from app.database import get_db
from app.models import Provider, Account, AccountProvider, AccessKey
from app.config import settings
from app.auth import get_admin_token

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

def get_current_admin(request: Request) -> bool:
    session_token = request.cookies.get("admin_session")
    if session_token and session_token == get_admin_token():
        return True
    return False

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if get_current_admin(request):
        return RedirectResponse(url="/admin", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"request": request})

@router.post("/login")
async def login(request: Request, password: str = Form(...)):
    if password == settings.admin_password:
        response = RedirectResponse(url="/admin", status_code=302)
        response.set_cookie(key="admin_session", value=get_admin_token(), max_age=31536000, httponly=True)
        return response
    return templates.TemplateResponse(request, "login.html", {"request": request, "error": "Invalid password"})

@router.get("/logout")
async def logout():
    response = RedirectResponse(url="/admin/login", status_code=302)
    response.delete_cookie("admin_session")
    return response

@router.get("/", response_class=HTMLResponse)
@router.get("/{section:path}", response_class=HTMLResponse)
async def admin_panel(request: Request, section: str = "", db: AsyncSession = Depends(get_db)):
    if not get_current_admin(request):
        return RedirectResponse(url="/admin/login", status_code=302)

    providers = (await db.execute(select(Provider))).scalars().all()

    # Load accounts with their account_providers and provider names
    accounts_result = await db.execute(
        select(Account).options(
            selectinload(Account.account_providers).selectinload(AccountProvider.provider)
        )
    )
    accounts = accounts_result.scalars().all()

    # Serialize accounts
    accounts_data = []
    for a in accounts:
        acc_data = {
            "id": a.id,
            "name": a.name,
            "proxy_url": a.proxy_url or "",
            "account_providers": []
        }
        for ap in a.account_providers:
            acc_data["account_providers"].append({
                "id": ap.id,
                "account_id": ap.account_id,
                "provider_id": ap.provider_id,
                "provider_name": ap.provider.name,
                "api_key": ap.api_key,
            })
        accounts_data.append(acc_data)

    # Load access keys with full relationship data
    stmt = select(AccessKey).options(
        selectinload(AccessKey.account_provider).selectinload(AccountProvider.provider),
        selectinload(AccessKey.account_provider).selectinload(AccountProvider.account)
    )
    access_keys_result = await db.execute(stmt)
    keys = access_keys_result.scalars().all()

    keys_data = []
    for k in keys:
        keys_data.append({
            "id": k.id,
            "name": k.name,
            "key": k.key,
            "account_name": k.account_provider.account.name,
            "provider_name": k.account_provider.provider.name,
            "account_provider_id": k.account_provider_id
        })

    # Account providers for route selection dropdown
    ap_result = await db.execute(
        select(AccountProvider).options(
            selectinload(AccountProvider.provider),
            selectinload(AccountProvider.account)
        )
    )
    account_providers = ap_result.scalars().all()
    ap_data = []
    for ap in account_providers:
        ap_data.append({
            "id": ap.id,
            "account_name": ap.account.name,
            "provider_name": ap.provider.name,
        })

    return templates.TemplateResponse(request, "admin.html", {
        "request": request,
        "providers": providers,
        "accounts": accounts_data,
        "access_keys": keys_data,
        "account_providers": ap_data,
    })
