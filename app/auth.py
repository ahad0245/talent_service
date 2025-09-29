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

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

if not SECRET_KEY:
    logger.critical("FATAL: SECRET_KEY environment variable not set. JWT authentication will fail.")
    raise ValueError("SECRET_KEY environment variable is required for JWT authentication.")

# The 'tokenUrl' points to your login endpoint where clients obtain a token.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="talent/login") # Adjusted for talent service


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Creates a new JWT access token.
    Args:
        data (dict): The payload to encode into the token (e.g., {"sub": user_id}).
        expires_delta (timedelta, optional): How long the token should be valid for.
                                             Defaults to ACCESS_TOKEN_EXPIRE_MINUTES.
    Returns:
        str: The encoded JWT string.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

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
    from .crud.talent import talent_crud # <--- IMPORTANT: This is now talent_crud
    from .database import db

    logger.debug(f"Attempting to get active talent user for ID: {user_id}")
    try:
        async with db.pool.acquire() as conn:
            logger.debug(f"Acquired DB connection for talent user ID: {user_id}")
            # Fetch the full talent data, including active status
            user_record = await talent_crud.get_talent_by_id(conn, user_id) # <--- IMPORTANT: Use talent_crud

            if not user_record:
                logger.warning(f"Authentication failed: Talent User ID {user_id} not found in talent table.")
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Talent user not found.")

            # Check if is_active attribute exists and is True
            # Assuming 'is_active' is a BOOLEAN in DB for talent table
            if not hasattr(user_record, 'is_active') or not user_record.is_active:
                logger.warning(f"Authentication failed: Talent User ID {user_id} found but is inactive or missing is_active attribute.")
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Talent user account is inactive or invalid.")

            logger.debug(f"Talent User ID {user_id} is active. Returning user data.")
            return user_record.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Critical error fetching active talent user data for ID {user_id} during authentication: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during talent user validation.")

# No specific "admin" role for talent is assumed unless defined later.
async def get_current_active_talent_user(user: Dict[str, Any] = Depends(get_current_active_user)) -> Dict[str, Any]:
    """
    FastAPI Dependency: Ensures the current user is an active talent user.
    This is a wrapper around get_current_active_user to ensure the user is a talent user.
    """
    if not user or 'talent_id' not in user:
        logger.warning("Authentication failed: No valid talent user data found.")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid talent user data.")
    
    logger.debug(f"Current active talent user validated: {user['talent_id']}")
    return user # Return the full user data for further processing
# Note: This assumes the talent user data includes a 'talent_id' field.