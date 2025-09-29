import os, asyncio, asyncpg
from dotenv import load_dotenv

load_dotenv()  # loads your .env file

async def main():
    try:
        conn = await asyncpg.connect(
            host=os.getenv("POSTGRES_HOST"),
            port=os.getenv("POSTGRES_PORT"),
            user=os.getenv("POSTGRES_USER"),
            password=os.getenv("POSTGRES_PASSWORD"),
            database=os.getenv("POSTGRES_DB"),
        )
        version = await conn.fetchval("SELECT version();")
        print("✅ Connected! PostgreSQL version:", version)
        await conn.close()
    except Exception as e:
        print("❌ Connection failed:", e)

asyncio.run(main())
