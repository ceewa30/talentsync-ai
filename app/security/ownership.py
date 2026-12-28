from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def owned_query(model, user: User):
    return select(model).where(model.owner_id == user.id)


def get_owned(
    db: Session,
    model,
    resource_id: UUID,
    user: User,
):
    statement = owned_query(model, user).where(model.id == resource_id)

    resource = db.scalar(statement)

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Resource not found.",
        )

    return resource
