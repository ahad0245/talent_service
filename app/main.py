# import uvicorn
# import logging
# from contextlib import asynccontextmanager
# from fastapi import FastAPI, HTTPException, status
# from app.database import db # Import the db instance for THIS service
# from app.routers import talent # Import the talent router for THIS service


import uvicorn
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware  #

# ⬇️ FIXED: use package-correct imports
from .database import db              # was: from app.database import db
from .routers import talent          # was: from app.routers import talent


# --- Explicit Logging Configuration for the entire application ---
root_logger = logging.getLogger()
root_logger.setLevel(logging.DEBUG)

formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

if root_logger.handlers:
    for handler in root_logger.handlers:
        root_logger.removeHandler(handler)

log_file_path = 'talent_service.log' # Specific log file for this service
file_handler = logging.FileHandler(log_file_path, mode='a')
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(formatter)
root_logger.addHandler(file_handler)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.INFO)
stream_handler.setFormatter(formatter)
root_logger.addHandler(stream_handler)

logging.getLogger("uvicorn").addHandler(file_handler)
logging.getLogger("uvicorn").addHandler(stream_handler)
logging.getLogger("uvicorn.access").addHandler(file_handler)
logging.getLogger("uvicorn.access").addHandler(stream_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.info("--- Talent Service starting up ---")
    try:
        await db.connect()
        logging.info("--- Talent Service startup complete ---")
        yield
    except Exception as e:
        logging.critical(f"--- FATAL: Talent Service failed to start due to database connection error: {e} ---", exc_info=True)
        raise
    finally:
        await db.disconnect()
        logging.info("--- Talent Service shutdown complete ---")

app = FastAPI(
    title="Talent Service",
    description="A dedicated microservice for managing talent records.",
    version="0.1.0",
    lifespan=lifespan,
    # Define security scheme for OpenAPI docs
    components={
        "securitySchemes": {
            "BearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": "JWT Authorization header using the Bearer scheme. Example: 'Bearer your_token_here'"
            }
        }
    }
)

# ⬇️ 2. ADD THIS MIDDLEWARE CONFIGURATION
origins = [
    "http://localhost:5173",  # Your Vue app's origin
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# ⬆️ END OF NEW CODE

app.include_router(talent.router)

@app.get("/", summary="Root endpoint for Talent Service")
async def root():
    return {"message": "Welcome to the Talent Service!"}

@app.get("/health/db", summary="Database Health Check for Talent Service", response_model=dict)
async def db_health_check():
    try:
        await db.test_connection()
        return {"status": "Database connection healthy", "detail": "Successfully connected to PostgreSQL for Talent Service."}
    except Exception as e:
        logging.error(f"Database health check failed for Talent Service: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database connection failed for Talent Service: {e}"
        )

if __name__ == "__main__":
    uvicorn.run(
        "talent_service.app.main:app",
        host="0.0.0.0",
        port=8002, # <--- Unique port for Talent Service
        reload=True,
        workers=1,
        log_level="info"
    )
