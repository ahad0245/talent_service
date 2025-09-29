# This file is part of a FastAPI microservice that connects to a PostgreSQL database using asyncpg.
# It manages a connection pool for high concurrency and provides methods to connect, disconnect, and acquire connections.
# The code is designed to be used with FastAPI's dependency injection system.
#     Developer = "Eijaz Khan"
#     Developer_email = "ajaz@i8is.com"
#     Created Date= "04-07-2025",
#     version="1.0.0",
#     description="A FastAPI microservice demonstrating high-concurrency PostgreSQL access with asyncpg without ORM.",
#     lifespan=lifespan
# )
#-----------------------------------------------------------------------------------------------------
# Changes Logs
#-----------------------------------------------------------------------------------------------------
# Date: 2025-07-04
# By: Eijaz Khan
# Description: Initial implementation of the Database class for managing PostgreSQL connections using asyncpg.
# This class includes methods for connecting to the database, acquiring connections from a pool, and testing the connection.
# It also includes error handling and logging for better debugging and monitoring.
#-----------------------------------------------------------------------------------------------------
# File: microservices/talent_service/app/database.py
import os
import asyncpg
import logging
import asyncio
from dotenv import load_dotenv, find_dotenv
from typing import Optional, AsyncGenerator
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)

load_dotenv()

class Database:
    def __init__(self):
        logger.debug("Database class instance created. Loading environment variables.")
        self.postgres_host: Optional[str] = os.getenv("POSTGRES_HOST")
        self.postgres_port: Optional[str] = os.getenv("POSTGRES_PORT")
        self.postgres_user: Optional[str] = os.getenv("POSTGRES_USER")
        self.postgres_password: Optional[str] = os.getenv("POSTGRES_PASSWORD")
        self.postgres_db: Optional[str] = os.getenv("POSTGRES_DB")

        if not all([self.postgres_host, self.postgres_port, self.postgres_user,
                    self.postgres_password, self.postgres_db]):
            logger.critical("Missing one or more PostgreSQL environment variables. "
                            "Application cannot proceed without full database configuration. "
                            "Please check your .env file for POSTGRES_HOST, POSTGRES_PORT, "
                            "POSTGRES_USER, POSTGRES_PASSWORD, and POSTGRES_DB.")
            raise ValueError("Incomplete PostgreSQL environment configuration.")

        self.database_url: str = (
            f"postgresql://{self.postgres_user}:"
            f"{self.postgres_password.replace('@', '%40')}@"
            f"{self.postgres_host}:{self.postgres_port}/"
            f"{self.postgres_db}"
        ).strip()

        if not self.database_url:
            logger.critical("Constructed DATABASE_URL is empty. Check environment variables.")
            raise ValueError("Empty DATABASE_URL after construction.")

        logger.info(f"Constructed DATABASE_URL: {self.database_url.split('//')[0]}//{self.postgres_user}:********@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}")

        self.min_pool_size: int = int(os.getenv("POSTGRES_POOL_MIN", 5))
        self.max_pool_size: int = int(os.getenv("POSTGRES_POOL_MAX", 100))
        self.pool_timeout: int = int(os.getenv("POSTGRES_POOL_TIMEOUT", 60))

        logger.info(f"Configuring asyncpg connection pool: min_size={self.min_pool_size}, max_size={self.max_pool_size}, timeout={self.pool_timeout}s")

        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        logger.info(f"Attempting to connect to PostgreSQL...")
        try:
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=self.min_pool_size,
                max_size=self.max_pool_size,
                timeout=self.pool_timeout,
            )
            logger.info("PostgreSQL connection pool established successfully.")
            await self.test_connection()
            logger.info("Initial database connection test successful.")

        except asyncpg.exceptions.PostgresError as e:
            logger.critical(f"FATAL ERROR: PostgreSQL specific error during connection pool setup or initial test: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.critical(f"FATAL ERROR: Unexpected error during connection pool setup or initial test: {e}", exc_info=True)
            raise

    async def disconnect(self):
        if self.pool:
            logger.info("Closing PostgreSQL connection pool...")
            try:
                await self.pool.close()
                self.pool = None
                logger.info("PostgreSQL connection pool closed successfully.")
            except Exception as e:
                logger.error(f"Error closing PostgreSQL connection pool: {e}", exc_info=True)
        else:
            logger.info("PostgreSQL connection pool was not active, no need to close.")

    async def get_connection(self) -> AsyncGenerator[asyncpg.Connection, None]:
        if not self.pool:
            logger.error("Attempted to acquire connection but database pool is not initialized.")
            raise RuntimeError("Database connection pool is not initialized. "
                               "Ensure `db.connect()` is called at application startup.")
        try:
            async with self.pool.acquire() as connection:
                logger.debug(f"Acquired connection from pool: {connection}")
                yield connection
            logger.debug(f"Released connection to pool.")

        except asyncio.TimeoutError:
            logger.error(f"Timed out waiting for a connection from the pool after {self.pool_timeout} seconds.")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection unavailable. Please try again later."
            )
        except asyncpg.exceptions.PostgresError as e:
            logger.error(f"PostgreSQL error during connection acquisition: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"A database error occurred during connection acquisition: {e}"
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.exception(f"Unexpected error in get_connection dependency: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"An unexpected server error occurred in database dependency."
            )

    async def test_connection(self):
        if not self.pool:
            logger.error("Cannot test connection: Database pool is not initialized for health check.")
            raise RuntimeError("Database pool not initialized. Cannot perform health check.")
        try:
            async with self.pool.acquire() as connection:
                result = await connection.fetchval("SELECT version();")
                logger.debug(f"Database health check query successful. PostgreSQL Version: {result.split(',')[0].strip()}")
                return True
        except asyncio.TimeoutError:
            logger.error(f"Timed out during database health check after {self.pool_timeout} seconds.", exc_info=True)
            raise
        except asyncpg.exceptions.PostgresError as e:
            logger.error(f"PostgreSQL specific error during database health check: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.exception(f"General error during database health check: {e}", exc_info=True)
            raise

db = Database()
