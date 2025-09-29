import os
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

if not SECRET_KEY:
    logger.critical("FATAL: SECRET_KEY environment variable not set. JWT authentication will fail.")
    raise ValueError("SECRET_KEY environment variable is required for JWT authentication.")

# The 'tokenUrl' points to your login endpoint where clients obtain a token.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="talent/login") # Adjusted for talent service

# --- REMOVED: create_access_token function ---
# This service does not issue client-facing JWTs directly.
# The central application_user_service issues the final JWT.

def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Decodes and validates a JWT access token.
    Raises:
        HTTPException: If the token is invalid or expired.
    Returns:
        Dict[str, Any]: The decoded payload.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token expired.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        logger.warning("Invalid JWT token provided.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        logger.exception(f"Unexpected error decoding JWT: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during token processing",
        )

async def get_current_talent_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """
    FastAPI Dependency: Gets the current authenticated talent user's ID from the JWT.
    """
    payload = decode_access_token(token)
    user_id_str: str = payload.get("sub")
    if user_id_str is None:
        logger.warning("JWT payload missing 'sub' claim (user ID).")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return int(user_id_str)

async def get_current_active_user(user_id: int = Depends(get_current_talent_user_id)) -> Dict[str, Any]:
    """
    FastAPI Dependency: Fetches the full user object from the database based on the authenticated user ID.
    This provides more context for authorization checks (e.g., user is active).
    """
    from app.crud.talent import talent_crud
    from app.database import db

    logger.debug(f"Attempting to get active talent user for ID: {user_id}")
    try:
        async with db.pool.acquire() as conn:
            logger.debug(f"Acquired DB connection for talent user ID: {user_id}")
            user_record = await talent_crud.get_talent_by_id(conn, user_id)

            if not user_record:
                logger.warning(f"Authentication failed: Talent User ID {user_id} not found in talent table.")
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Talent user not found.")

            if not user_record.is_active:
                logger.warning(f"Authentication failed: Talent User ID {user_id} found but is inactive.")
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Talent user account is inactive.")

            logger.debug(f"Talent User ID {user_id} is active. Returning user data.")
            return user_record.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Critical error fetching active talent user data for ID {user_id} during authentication: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during talent user validation.")
    
    if is_active_db_value is None:
        logger.error(f"Talent record for {credentials.email} does not have 'is_active' field.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error: 'is_active' field missing in talent record."
        )