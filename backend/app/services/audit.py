from sqlalchemy.orm import Session

from ..models import AuditLog, Notification


def audit(db: Session, user, action: str, entity_type: str | None = None, entity_id: int | None = None, **details):
    db.add(
        AuditLog(
            organization_id=getattr(user, "organization_id", None),
            user_id=getattr(user, "id", None),
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
    )


def notify(db: Session, organization_id: int, title: str, message: str, link: str | None = None, user_id: int | None = None):
    db.add(Notification(organization_id=organization_id, user_id=user_id, title=title, message=message, link=link))
