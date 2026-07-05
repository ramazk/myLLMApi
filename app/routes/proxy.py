from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import httpx
import json

from app.database import get_db
from app.models import AccessKey, AccountProvider, Provider, Account

router = APIRouter()

async def get_access_key_record(db: AsyncSession, key_string: str) -> AccessKey:
    stmt = (
        select(AccessKey)
        .options(
            selectinload(AccessKey.account_provider).selectinload(AccountProvider.provider),
            selectinload(AccessKey.account_provider).selectinload(AccountProvider.account)
        )
        .where(AccessKey.key == key_string)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

@router.api_route("", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
@router.api_route("/", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
async def proxy_catch_all(request: Request, path: str = "", db: AsyncSession = Depends(get_db)):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header. Expected 'Bearer <key>'")
    
    token = auth_header.split(" ")[1]
    
    access_key = await get_access_key_record(db, token)
    if not access_key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    account_provider = access_key.account_provider
    provider = account_provider.provider
    account = account_provider.account

    # Prepare target URL
    base_url = provider.base_url.rstrip("/")
    target_url = f"{base_url}/{path}"
    
    # Prepare headers, replace Authorization with the real provider API key
    # Also drop host header so httpx calculates it correctly
    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("authorization", None)
    headers.pop("Authorization", None)
    headers["Authorization"] = f"Bearer {account_provider.api_key}"

    # Prepare proxy
    proxy_url = account.proxy_url
    if proxy_url and proxy_url.strip() == "":
        proxy_url = None

    # Forward the request
    body = await request.body()
    
    client_args = {"verify": False, "timeout": httpx.Timeout(10.0, read=60.0)}  # Sometimes proxies have custom certs
    if proxy_url:
        client_args["proxy"] = proxy_url


    
    client = httpx.AsyncClient(**client_args)
    try:
        req = client.build_request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=body,
            params=request.query_params
        )
        
        response = await client.send(req, stream=True)
        
        # Extract response headers we want to keep
        res_headers = dict(response.headers)
        res_headers.pop("content-encoding", None)
        res_headers.pop("content-length", None)
        res_headers.pop("transfer-encoding", None)
        
        async def generate():
            try:
                async for chunk in response.aiter_bytes():
                    yield chunk
            finally:
                await response.aclose()
                await client.aclose()
            
        return StreamingResponse(
            generate(), 
            status_code=response.status_code, 
            headers=res_headers
        )
    except httpx.RequestError as exc:
        await client.aclose()
        raise HTTPException(status_code=502, detail=f"Bad Gateway: Error connecting to upstream {str(exc)}")

