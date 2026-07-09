from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from dotenv import load_dotenv
import os
import urllib.parse
# import requests

load_dotenv()

router = APIRouter()

CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"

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

