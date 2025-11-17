import json
import secrets
from pathlib import Path
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from passlib.context import CryptContext

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Basic Auth security
security = HTTPBasic()

# Path to admins JSON file
ADMINS_FILE = Path("data/admins.json")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def load_admins() -> dict:
    """Load admins from JSON file."""
    if not ADMINS_FILE.exists():
        return {}

    with open(ADMINS_FILE, "r") as f:
        return json.load(f)


def save_admins(admins: dict) -> None:
    """Save admins to JSON file."""
    with open(ADMINS_FILE, "w") as f:
        json.dump(admins, f, indent=2)


def get_admin(username: str) -> Optional[dict]:
    """Get admin by username."""
    admins = load_admins()
    return admins.get(username)


def verify_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    """
    Verify admin credentials using HTTP Basic Auth.
    Returns username if valid, raises HTTPException otherwise.
    """
    admin = get_admin(credentials.username)

    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

    # Verify password
    if not verify_password(credentials.password, admin["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

    return credentials.username


def create_admin(username: str, password: str) -> dict:
    """Create a new admin user."""
    admins = load_admins()

    if username in admins:
        raise ValueError(f"Admin '{username}' already exists")

    admin = {
        "username": username,
        "password_hash": hash_password(password)
    }

    admins[username] = admin
    save_admins(admins)

    return {"username": username}


def delete_admin(username: str) -> bool:
    """Delete an admin user. Returns True if deleted, False if not found."""
    admins = load_admins()

    if username not in admins:
        return False

    del admins[username]
    save_admins(admins)

    return True
