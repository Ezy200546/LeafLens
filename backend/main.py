# LeafLens backend (FastAPI)
import os

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Address of the Next.js site. On Vercel, set FRONTEND_URL in the project settings.
FRONTEND = os.environ.get("FRONTEND_URL", "http://localhost:3000")
jwks = jwt.PyJWKClient(f"{FRONTEND}/api/auth/jwks")  # Better Auth public keys

app = FastAPI(title="LeafLens API")

# Let the Next.js pages (port 3000) call this API (port 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND],
    allow_methods=["*"],
    allow_headers=["*"],
)


def current_user(creds: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    """Check the Better Auth JWT from the 'Authorization: Bearer ...' header."""
    try:
        key = jwks.get_signing_key_from_jwt(creds.credentials)
        return jwt.decode(
            creds.credentials,
            key,
            algorithms=["EdDSA", "ES256", "RS256"],
            issuer=FRONTEND,
            audience=FRONTEND,
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/me")
def me(user: dict = Depends(current_user)):
    return {"id": user["sub"], "name": user.get("name"), "email": user.get("email"), "role": user.get("role")}

