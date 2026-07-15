"""
auth.py — Authentication Router (Google OAuth & Admin Login)

GET     /auth/google           — Redirects to Google login
GET     /auth/google/callback  — OAuth Callback handler (signs in user, sets cookies)
POST    /admin/login           — Admin credentials sign-in
DELETE  /auth/logout           — Clears auth cookies & deletes refresh token
POST    /auth/refresh          — Rotates/generates a new access token using refresh token
"""
import os
import urllib.parse
import requests
import secrets
from rate_limiter import limiter
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel
from jose import jwt
from datetime import datetime, timedelta
from database import (
    fetch_or_create_user,
    create_refresh_token, 
    delete_refresh_token,
    delete_refresh_token_by_user_id,
    get_refresh_token,
    get_user_by_id,
    verify_admin_credentials,
    get_admin_by_id
)

load_dotenv()

router = APIRouter()

IS_PROD = os.getenv("IS_PROD", "false").strip().lower() == "true"
CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
SECRET_KEY = os.environ.get("SECRET_KEY")
ALGORITHM = "HS256"

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"

ACCESS_TOKEN_AGE_MINUTES = 15
REFRESH_TOKEN_AGE_DAYS = 1

ADMIN_ACCESS_TOKEN_AGE_MINUTES = 15
ADMIN_REFRESH_TOKEN_AGE_DAYS = 30

LOGOUT_REDIRECT_URL = {
    "user": "/login",
    "admin": "/admin/login",
}

# ===========================================================================================
# Pydantic models
# ===========================================================================================

class AdminLogin(BaseModel):
    username: str
    password: str

# ===========================================================================================
# Helper functions
# ===========================================================================================

def create_jwt_token(payload: dict, is_admin: bool = False):
    expiry = datetime.utcnow() + timedelta(minutes = ADMIN_ACCESS_TOKEN_AGE_MINUTES if is_admin else ACCESS_TOKEN_AGE_MINUTES)
    payload["exp"] = expiry
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_jwt_token(token: str):
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

def _generate_refreshed_access_token(request: Request) -> tuple[str, str]:
    """Pure helper: validates the refresh_token cookie and returns (new_access_token, role).
    Raises HTTPException on any failure. Does NOT touch any Response/cookie —
    callers decide what to do with the returned token (set a cookie, or just use it)."""
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token found")

    token_info = get_refresh_token(token)
    if not token_info:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    expires_at = datetime.strptime(token_info["expires_at"], "%Y-%m-%d %H:%M:%S")
    if expires_at < datetime.utcnow():
        raise HTTPException(status_code=401, detail="Refresh token expired")

    if token_info["role"] == "user":
        user = get_user_by_id(token_info["user_id"])
        if not user:
            raise HTTPException(status_code=401, detail="Invalid token")
        access_token = create_jwt_token({
            "user_id": user["id"],
            "iat": datetime.utcnow(),
            "is_paid": user["is_paid"]
        })
    elif token_info["role"] == "admin":
        admin = get_admin_by_id(token_info["admin_id"])
        if not admin:
            raise HTTPException(status_code=401, detail="Invalid token")
        access_token = create_jwt_token({
            "admin_id": admin["id"],
            "iat": datetime.utcnow(),
        }, True)
    else:
        raise HTTPException(status_code=401, detail="Invalid role")

    return access_token, token_info["role"]

def _set_auth_cookies(response: Response, access_token: str, role: str, refresh_token: str = None):
    """Sets access_token + role cookies always. Sets refresh_token cookie too,
    but only if one is passed in (login issues a new refresh_token; a plain
    access-token refresh reuses the existing one and doesn't touch this cookie)."""
    role_max_age = 60*60*24*(
        ADMIN_REFRESH_TOKEN_AGE_DAYS if role == "admin" else REFRESH_TOKEN_AGE_DAYS
    )
    access_max_age = 60*(ADMIN_ACCESS_TOKEN_AGE_MINUTES if role == "admin" else ACCESS_TOKEN_AGE_MINUTES)

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=IS_PROD,
        samesite="lax",
        max_age=access_max_age
    )
    response.set_cookie(
        key="role",
        value=role,
        httponly=False,
        secure=IS_PROD,
        samesite="lax",
        max_age=role_max_age
    )
    if refresh_token is not None:
        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            secure=IS_PROD,
            samesite="lax",
            max_age=role_max_age
        )

def _clear_auth_cookies(response: Response):
    """Clears all three auth cookies, matching the secure/samesite attributes
    they were set with — some browsers won't overwrite/delete a cookie if the
    deleting Set-Cookie header doesn't match those attributes."""
    for key in ("access_token", "refresh_token", "role"):
        response.delete_cookie(key, secure=IS_PROD, samesite="lax")

# ===========================================================================================
# RBAC
# ===========================================================================================

def require_role(request: Request, role: list[str], response: Response = None) -> dict:
    """Helper to enforce role-based access control inside the function body.
    If the access_token cookie is missing/expired and a valid refresh_token exists,
    this transparently refreshes it. Pass `response` (the route's own Response/JSONResponse)
    so the refreshed access_token cookie actually gets sent back to the browser —
    without it, the refresh still works for this one request but the browser's
    cookie won't be updated, so the same refresh will repeat every request."""
    token = request.cookies.get("access_token")
    if not token:
        try:
            token, refreshed_role = _generate_refreshed_access_token(request)
            if response is not None:
                _set_auth_cookies(response, token, refreshed_role)
        except HTTPException:
            raise HTTPException(status_code=401, detail="Session expired. Please login again.")
    
    try:
        payload = decode_jwt_token(token)
        
        # Check role based on keys in the token payload
        token_role = "admin" if "admin_id" in payload else "user" if "user_id" in payload else None
        
        if token_role not in role:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        payload["role"] = token_role

        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token verification failed: {e}")

# ===========================================================================================
# User Auth APIs
# ===========================================================================================

@router.get("/auth/google")
async def google_auth(request: Request):
    """Redirects to Google for authentication."""
    if not CLIENT_ID:
        raise HTTPException(status_code=500, detail="Google OAuth not configured")

    DOMAIN_BASE = os.environ.get("DOMAIN_BASE")
    if not DOMAIN_BASE:
        raise HTTPException(status_code=500, detail="Domain base not configured")
    REDIRECT_URI = f"{DOMAIN_BASE}/auth/google/callback"
    params = urllib.parse.urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
    })
    return RedirectResponse(url = f"{GOOGLE_AUTH_URL}?{params}")

@router.get("/auth/google/callback")
def google_callback(request: Request):
    error = request.query_params.get("error")
    code = request.query_params.get("code")

    if error or not code:
        raise HTTPException(status_code=400, detail=f"Google OAuth callback failed: {error}")
    
    DOMAIN_BASE = os.environ.get("DOMAIN_BASE")
    if not DOMAIN_BASE:
        raise HTTPException(status_code=500, detail="Domain base not configured")
    REDIRECT_URI = f"{DOMAIN_BASE}/auth/google/callback"
    
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    params = {
        "code": code,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uri": REDIRECT_URI,
        "grant_type": "authorization_code",
    }
    res = requests.post(TOKEN_URL, data=params)
    if res.status_code != 200:
        raise HTTPException(status_code=res.status_code, detail=f"Failed to exchange auth code for tokens: {res.text}")
    
    tokens = res.json()
    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(status_code=400, detail="No access token in response")
    
    USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
    headers = {
        "Authorization": f"Bearer {access_token}",
    }
    res = requests.get(USERINFO_URL, headers=headers)
    if res.status_code != 200:
        raise HTTPException(status_code=res.status_code, detail=f"Failed to fetch user info: {res.text}")
    
    userinfo = res.json()
    google_id = userinfo.get("sub")
    email = userinfo.get("email")
    name = userinfo.get("name")
    profile_picture_url = userinfo.get("picture")

    if not google_id or not email:
        raise HTTPException(status_code=400, detail="Missing required user information")

    user = fetch_or_create_user(google_id, name, email, profile_picture_url)
    access_token = create_jwt_token({
        "user_id": user["id"],
        "iat": datetime.utcnow(),
        "is_paid": user["is_paid"]
    })

    # Delete all old refresh token for the user
    delete_refresh_token_by_user_id(user["id"])

    # Creating new refresh token
    token = secrets.token_urlsafe(32)
    create_refresh_token(
        token=token,
        duration=REFRESH_TOKEN_AGE_DAYS,
        role="user",
        user_id=user["id"]
    )

    response = RedirectResponse(url=f"{DOMAIN_BASE}/dashboard")
    _set_auth_cookies(response, access_token=access_token, role="user", refresh_token=token)

    return response

# ===========================================================================================
# Admin Auth APIs
# ===========================================================================================

@router.post("/admin/login")
@limiter.limit("6/minute")
async def admin_login(request: Request, admin_login_request: AdminLogin):
    try:
        username = admin_login_request.username
        password = admin_login_request.password

        admin = verify_admin_credentials(username, password)
        if not admin:
            raise HTTPException(status_code=401, detail="Invalid username or password")

        access_token = create_jwt_token({
            "admin_id": admin["id"],
            "iat": datetime.utcnow(),
        }, True)

        token = secrets.token_urlsafe(32)
        create_refresh_token(
            token=token,
            duration=ADMIN_REFRESH_TOKEN_AGE_DAYS,
            role="admin",
            admin_id=admin["id"]
        )

        response = JSONResponse(content={"status": "ok"})
        _set_auth_cookies(response, access_token=access_token, role="admin", refresh_token=token)
        return response
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}")

# ===========================================================================================
# Logout APIs
# ===========================================================================================

@router.delete("/auth/logout")
def logout(request: Request):
    try:
        token = request.cookies.get("refresh_token")
        if not token:
            raise HTTPException(status_code=401, detail="No token found")
        token_info = get_refresh_token(token)
        if not token_info:
            raise HTTPException(status_code=401, detail="Invalid token")
        DOMAIN_BASE = os.environ.get("DOMAIN_BASE")
        if not DOMAIN_BASE:
            raise HTTPException(status_code=500, detail="Domain base not configured")
        delete_refresh_token(token)
        response = RedirectResponse(url=f"{DOMAIN_BASE}{LOGOUT_REDIRECT_URL[token_info['role']]}")
        _clear_auth_cookies(response)
        return response
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to logout: {e}")

# ===========================================================================================
# Refresh token APIs
# ===========================================================================================

@router.post("/auth/refresh")
def refresh_access_token(request: Request):
    DOMAIN_BASE = os.environ.get("DOMAIN_BASE")
    if not DOMAIN_BASE:
        raise HTTPException(status_code=500, detail="Domain base not configured")

    def back_to_login():
        response = RedirectResponse(url=f"{DOMAIN_BASE}/login")
        _clear_auth_cookies(response)
        return response

    try:
        access_token, role = _generate_refreshed_access_token(request)
    except HTTPException:
        return back_to_login()

    response = JSONResponse(content={"status": "ok"})
    _set_auth_cookies(response, access_token, role)
    return response