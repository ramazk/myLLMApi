from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List, Optional
import uuid

from app.database import get_db
from app.models import Provider, Account, AccountProvider, AccessKey
from app.auth import verify_admin

router = APIRouter(dependencies=[Depends(verify_admin)])

# --- Providers ---
class ProviderCreate(BaseModel):
    name: str
    base_url: str

class ProviderUpdate(BaseModel):
    name: str
    base_url: str

@router.get("/providers")
async def get_providers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Provider))
    return result.scalars().all()

@router.post("/providers")
async def create_provider(provider: ProviderCreate, db: AsyncSession = Depends(get_db)):
    new_prov = Provider(name=provider.name, base_url=provider.base_url)
    db.add(new_prov)
    await db.commit()
    await db.refresh(new_prov)
    return new_prov

@router.put("/providers/{id}")
async def update_provider(id: int, data: ProviderUpdate, db: AsyncSession = Depends(get_db)):
    prov = await db.get(Provider, id)
    if not prov:
        raise HTTPException(status_code=404, detail="Provider not found")
    prov.name = data.name
    prov.base_url = data.base_url
    await db.commit()
    await db.refresh(prov)
    return prov

@router.delete("/providers/{id}")
async def delete_provider(id: int, db: AsyncSession = Depends(get_db)):
    prov = await db.get(Provider, id)
    if prov:
        await db.delete(prov)
        await db.commit()
    return {"status": "ok"}

# --- Accounts ---
class AccountCreate(BaseModel):
    name: str
    proxy_url: Optional[str] = None

class AccountUpdate(BaseModel):
    name: str
    proxy_url: Optional[str] = None

@router.get("/accounts")
async def get_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Account).options(
            selectinload(Account.account_providers).selectinload(AccountProvider.provider)
        )
    )
    accounts = result.scalars().all()
    # Serialize with provider names
    return [
        {
            "id": a.id,
            "name": a.name,
            "proxy_url": a.proxy_url,
            "account_providers": [
                {
                    "id": ap.id,
                    "account_id": ap.account_id,
                    "provider_id": ap.provider_id,
                    "provider_name": ap.provider.name,
                    "api_key": ap.api_key,
                }
                for ap in a.account_providers
            ],
        }
        for a in accounts
    ]

@router.post("/accounts")
async def create_account(account: AccountCreate, db: AsyncSession = Depends(get_db)):
    new_acc = Account(name=account.name, proxy_url=account.proxy_url)
    db.add(new_acc)
    await db.commit()
    await db.refresh(new_acc)
    return new_acc

@router.put("/accounts/{id}")
async def update_account(id: int, data: AccountUpdate, db: AsyncSession = Depends(get_db)):
    acc = await db.get(Account, id)
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")
    acc.name = data.name
    acc.proxy_url = data.proxy_url
    await db.commit()
    await db.refresh(acc)
    return acc

@router.delete("/accounts/{id}")
async def delete_account(id: int, db: AsyncSession = Depends(get_db)):
    acc = await db.get(Account, id)
    if acc:
        await db.delete(acc)
        await db.commit()
    return {"status": "ok"}

# --- Account Providers (API Keys) ---
class AccountProviderCreate(BaseModel):
    account_id: int
    provider_id: int
    api_key: str

class AccountProviderUpdate(BaseModel):
    api_key: str

@router.get("/account_providers")
async def get_account_providers(db: AsyncSession = Depends(get_db)):
    stmt = select(AccountProvider).options(
        selectinload(AccountProvider.provider),
        selectinload(AccountProvider.account)
    )
    result = await db.execute(stmt)
    aps = result.scalars().all()
    return [
        {
            "id": ap.id,
            "account_id": ap.account_id,
            "account_name": ap.account.name,
            "provider_id": ap.provider_id,
            "provider_name": ap.provider.name,
            "api_key": ap.api_key,
        }
        for ap in aps
    ]

@router.post("/account_providers")
async def create_account_provider(data: AccountProviderCreate, db: AsyncSession = Depends(get_db)):
    # Enforce one-provider-per-account: if account already has a linked provider, update it
    stmt = select(AccountProvider).where(AccountProvider.account_id == data.account_id)
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        existing.provider_id = data.provider_id
        existing.api_key = data.api_key
        await db.commit()
        await db.refresh(existing)
        return existing
    ap = AccountProvider(account_id=data.account_id, provider_id=data.provider_id, api_key=data.api_key)
    db.add(ap)
    await db.commit()
    await db.refresh(ap)
    return ap

@router.put("/account_providers/{id}")
async def update_account_provider(id: int, data: AccountProviderUpdate, db: AsyncSession = Depends(get_db)):
    ap = await db.get(AccountProvider, id)
    if not ap:
        raise HTTPException(status_code=404, detail="Account provider not found")
    ap.api_key = data.api_key
    await db.commit()
    await db.refresh(ap)
    return ap

@router.delete("/account_providers/{id}")
async def delete_account_provider(id: int, db: AsyncSession = Depends(get_db)):
    ap = await db.get(AccountProvider, id)
    if ap:
        await db.delete(ap)
        await db.commit()
    return {"status": "ok"}

# --- Access Keys ---
class AccessKeyCreate(BaseModel):
    name: str
    account_provider_id: int

@router.get("/access_keys")
async def get_access_keys(db: AsyncSession = Depends(get_db)):
    stmt = select(AccessKey).options(
        selectinload(AccessKey.account_provider).selectinload(AccountProvider.provider),
        selectinload(AccessKey.account_provider).selectinload(AccountProvider.account)
    )
    result = await db.execute(stmt)
    keys = result.scalars().all()
    # Serialize for UI easily
    return [
        {
            "id": k.id,
            "name": k.name,
            "key": k.key,
            "account_name": k.account_provider.account.name,
            "provider_name": k.account_provider.provider.name,
            "account_provider_id": k.account_provider_id
        }
        for k in keys
    ]

@router.post("/access_keys")
async def create_access_key(data: AccessKeyCreate, db: AsyncSession = Depends(get_db)):
    new_key = f"sk-myllmapi-{uuid.uuid4().hex}"
    ak = AccessKey(name=data.name, key=new_key, account_provider_id=data.account_provider_id)
    db.add(ak)
    await db.commit()
    await db.refresh(ak)
    return ak

@router.delete("/access_keys/{id}")
async def delete_access_key(id: int, db: AsyncSession = Depends(get_db)):
    ak = await db.get(AccessKey, id)
    if ak:
        await db.delete(ak)
        await db.commit()
    return {"status": "ok"}
