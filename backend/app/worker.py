"""Run with python -m app.worker; multiple processes can safely share the queue."""
import asyncio
import logging

from app.database import SessionLocal, engine
from app.services.jobs import process_one

logger = logging.getLogger(__name__)


async def run() -> None:
    try:
        while True:
            try:
                async with SessionLocal() as db:
                    processed = await process_one(db)
                if not processed:
                    await asyncio.sleep(1)
            except Exception as exc:
                logger.error("Worker polling failed: %s", type(exc).__name__)
                await asyncio.sleep(3)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
