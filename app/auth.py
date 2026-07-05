from fastapi import Request, HTTPException, Depends
from app.config import settings
import hashlib

def get_admin_token() -> str:
    # Use a simple hash of the password as the token for simplicity and statelessness
    return hashlib.sha256(settings.admin_password.encode()).hexdigest()

def verify_admin(request: Request):
    session_token = request.cookies.get("admin_session")
    if not session_token or session_token != get_admin_token():
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True
