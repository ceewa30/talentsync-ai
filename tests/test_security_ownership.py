from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import Uuid, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.models.user import User
from app.security.ownership import get_owned, owned_query


class OwnershipBase(DeclarativeBase):
    pass


class OwnedRecord(OwnershipBase):
    __tablename__ = "test_owned_records"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    owner_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


def test_owner_isolation() -> None:
    engine = create_engine("sqlite://")
    OwnershipBase.metadata.create_all(engine)
    owner = User(id=uuid4())
    another_user = User(id=uuid4())
    owned_id, other_id, legacy_id = uuid4(), uuid4(), uuid4()
    try:
        with Session(engine) as db:
            db.add_all(
                [
                    OwnedRecord(id=owned_id, owner_id=owner.id),
                    OwnedRecord(id=other_id, owner_id=another_user.id),
                    OwnedRecord(id=legacy_id, owner_id=None),
                ]
            )
            db.commit()
            assert get_owned(db, OwnedRecord, owned_id, owner).id == owned_id
            assert [row.id for row in db.scalars(owned_query(OwnedRecord, owner))] == [
                owned_id
            ]
            for resource_id in (other_id, legacy_id):
                with pytest.raises(HTTPException) as error:
                    get_owned(db, OwnedRecord, resource_id, owner)
                assert error.value.status_code == 404
    finally:
        engine.dispose()
