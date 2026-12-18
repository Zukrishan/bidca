"""Admin seed (ported from the startup logic in app/main.py). Not wired in yet."""
from datetime import datetime, timezone
from sqlalchemy import select

from app.config import logger, ADMIN_EMAIL, ADMIN_PASSWORD
from app.models import User
from app.security import hash_password, verify_password


async def seed_admin(session) -> None:
    existing = (await session.execute(select(User).where(User.email == ADMIN_EMAIL))).scalar_one_or_none()
    if existing is None:
        session.add(User(
            email=ADMIN_EMAIL,
            password_hash=hash_password(ADMIN_PASSWORD),
            full_name="Admin",
            city="Vancouver",
            postal_code="V6B1A1",
            province="British Columbia",
            role="admin",
            verification_status="verified",
            verification_badge=True,
            seller_rating=5.0,
            email_verified=True,
            email_verified_at=datetime.now(timezone.utc),
            onboarding_completed_at=datetime.now(timezone.utc),
        ))
        await session.commit()
        logger.info("Admin user seeded")
    elif not verify_password(ADMIN_PASSWORD, existing.password_hash):
        existing.password_hash = hash_password(ADMIN_PASSWORD)
        await session.commit()
        logger.info("Admin password updated")
