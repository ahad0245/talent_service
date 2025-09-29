import os
import httpx
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# Load the URL for the Application User Service from environment variables
APPLICATION_USER_SERVICE_URL = os.getenv("APPLICATION_USER_SERVICE_URL")
if not APPLICATION_USER_SERVICE_URL:
    logger.critical("FATAL: APPLICATION_USER_SERVICE_URL not set in .env. Application user sync will fail.")
    raise ValueError("APPLICATION_USER_SERVICE_URL is required for syncing with central authentication.")

class ApplicationUserSyncService:
    """
    Service to synchronize user creation with the central Application User Service.
    """
    def __init__(self):
        self.client = httpx.AsyncClient()

    async def create_app_user_entry(
        self,
        user_id: int,
        user_type: str, # e.g., 'backoffice', 'candidate', 'company'
        username: str,
        users_email: str,
        company_id: Optional[int] = None,
        company_name: Optional[str] = None,
        status: str = "active"
    ) -> Dict[str, Any]:
        """
        Sends a request to the central Application User Service to create a new
        entry in its 'application_users' table.
        """
        if not APPLICATION_USER_SERVICE_URL:
            logger.error("APPLICATION_USER_SERVICE_URL is not set, cannot sync application user.")
            raise RuntimeError("Application User Service URL not configured.")

        # Define the endpoint on the Application User Service to create an application user
        sync_endpoint = f"{APPLICATION_USER_SERVICE_URL}/application-users/" # Assuming this path in central service
        
        payload = {
            "user_id": user_id,
            "user_type": user_type,
            "username": username,
            "users_email": users_email,
            "company_id": company_id,
            "company_name": company_name,
            "status": status
        }
        
        logger.info(f"Attempting to sync new {user_type} user (ID: {user_id}, Email: {users_email}) to central auth service at {sync_endpoint}")
        
        try:
            response = await self.client.post(sync_endpoint, json=payload, timeout=10.0)
            response.raise_for_status() # Raise an exception for 4xx/5xx responses
            
            logger.info(f"Successfully synced {user_type} user (ID: {user_id}, Email: {users_email}) to central auth service.")
            return response.json()
        except httpx.HTTPStatusError as exc:
            logger.error(f"Failed to sync {user_type} user (ID: {user_id}) to central auth service. Status: {exc.response.status_code}, Detail: {exc.response.text}", exc_info=True)
            raise RuntimeError(f"Failed to sync application user: {exc.response.text}")
        except httpx.RequestError as exc:
            logger.error(f"Network error while syncing {user_type} user (ID: {user_id}) to central auth service: {exc}", exc_info=True)
            raise RuntimeError(f"Network error syncing application user: {exc.args[0]}")
        except Exception as e:
            logger.exception(f"Unexpected error during application user sync for {user_id}: {e}", exc_info=True)
            raise RuntimeError(f"Unexpected error syncing application user: {e}")

# Instantiate the sync service
app_user_sync_service = ApplicationUserSyncService()
