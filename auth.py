from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from dotenv import load_dotenv
from jose import jwt
from datetime import datetime, timezone, timedelta
import os
import urllib.parse
import requests
from database import fetch_or_create_user

load_dotenv()

router = APIRouter()

CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
SECRET_KEY = os.environ.get("SECRET_KEY")
ALGORITHM = "HS256"

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"

def create_jwt_token(payload: dict):
    expiry = datetime.utcnow() + timedelta(hours=24)
    payload["exp"] = expiry
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

# ===========================
# APIs
# ===========================

@router.get("/auth/google")
async def google_auth():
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
    token = create_jwt_token({
        "user_id": user["id"],
        "is_paid": user["is_paid"]
    })
    response = RedirectResponse(url=f"{DOMAIN_BASE}/dashboard")
    response.set_cookie(
        key="token",
        value=token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=60*60*24
    )
    return response
