from sqlalchemy.orm import Session

from app.cache import cache_clear
from app.config import get_settings
from app.database import SessionLocal
from app.models import Admin, PortalServerConfig, TeamCounter
from app.security import hash_secret
from app.services.validation import TEAM_BATCH_COUNTER_KEY, TEAM_BATCH_PREFIX

settings = get_settings()


def ensure_seed_data(db: Session) -> None:
    """Idempotently seed team counters and the initial administrator account."""
    for group_name, prefix in (
        (TEAM_BATCH_COUNTER_KEY, TEAM_BATCH_PREFIX),
        ("Group A", "GA"),
        ("Group B", "GB"),
    ):
        counter = (
            db.query(TeamCounter)
            .filter(TeamCounter.group_name == group_name)
            .first()
        )
        if counter is None:
            db.add(
                TeamCounter(group_name=group_name, prefix=prefix, last_number=0)
            )

    existing_admin = (
        db.query(Admin)
        .filter(Admin.username == settings.DEFAULT_ADMIN_USERNAME)
        .first()
    )
    if existing_admin is None:
        db.add(
            Admin(
                username=settings.DEFAULT_ADMIN_USERNAME,
                email=settings.DEFAULT_ADMIN_EMAIL,
                full_name=settings.DEFAULT_ADMIN_FULL_NAME,
                password_hash=hash_secret(settings.DEFAULT_ADMIN_PASSWORD),
                is_active=True,
            )
        )

    portal_cfg = db.query(PortalServerConfig).filter(PortalServerConfig.id == 1).first()
    if portal_cfg is None:
        cache_clear()
    if portal_cfg is None:
        db.add(
            PortalServerConfig(
                id=1,
                portal_status="RUNNING",
            )
        )

    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        ensure_seed_data(session)
        print("Database seed completed successfully.")
