"""Create the default admin + test user.  Usage: docker compose exec backend python -m scripts.seed"""
import asyncio

from sqlalchemy import select

from core.config import get_settings
from core.security import hash_password
from db import SessionLocal, engine
from models import User


async def main() -> None:
    s = get_settings()
    accounts = [
        ("admin@example.com", s.seed_admin_password, "admin"),
        ("user@example.com", s.seed_user_password, "user"),
    ]
    async with SessionLocal() as db:
        for email, password, role in accounts:
            existing = await db.scalar(select(User).where(User.email == email))
            if existing:
                print(f"= {email} already exists ({existing.role})")
                continue
            db.add(User(email=email, hashed_password=hash_password(password), role=role))
            print(f"+ created {role}: {email}")
        await db.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
