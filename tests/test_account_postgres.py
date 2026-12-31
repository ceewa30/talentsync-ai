"""Opt-in concurrency checks in a fresh schema of a disposable PostgreSQL test DB."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.api.account import _reserve_password_attempt, change_password
from app.models.user import User
from app.security.account_schemas import PasswordChange
from app.security.passwords import hash_password, verify_password


def test_postgres_atomic_attempts_and_password_rotation() -> None:
    url = os.getenv("TEST_ACCOUNT_DATABASE_URL")
    if not url:
        pytest.skip("Use a disposable PostgreSQL database for concurrency tests.")
    engine = create_engine(url, hide_parameters=True)
    if engine.dialect.name != "postgresql":
        engine.dispose()
        pytest.fail("TEST_ACCOUNT_DATABASE_URL must refer to a disposable PostgreSQL database.")
    schema = f"test_accounts_{uuid4().hex}"
    scoped = engine.execution_options(schema_translate_map={None: schema})
    old_password = "synthetic-original-password"
    try:
        with engine.begin() as conn:
            conn.execute(CreateSchema(schema))
        User.__table__.create(scoped)
        with Session(scoped) as db:
            user = User(email="concurrency@example.com", password_hash=hash_password(old_password))
            db.add(user)
            db.flush()
            uid = user.id
            db.commit()

        attempt_barrier = Barrier(8)

        def reserve(_index: int) -> int:
            with Session(scoped) as db:
                attempt_barrier.wait(timeout=20)
                try:
                    _reserve_password_attempt(db, uid, 0)
                    return 200
                except HTTPException as exc:
                    return exc.status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(reserve, range(8)))
        assert results.count(200) == 5
        assert results.count(429) == 3
        with Session(scoped) as db:
            record = db.get(User, uid)
            assert record is not None and record.password_change_attempts == 5
            db.execute(update(User).where(User.id == uid).values(password_change_attempts=0, password_change_window_started_at=None))
            db.commit()

        rotate_barrier = Barrier(2)
        candidates = ["synthetic-new-password-one", "synthetic-new-password-two"]

        def rotate(candidate: str) -> tuple[str, int]:
            with Session(scoped) as db:
                user = db.get(User, uid)
                assert user is not None and user.token_version == 0
                rotate_barrier.wait(timeout=20)
                try:
                    response = change_password(PasswordChange(current_password=old_password, new_password=candidate), user, db)
                    return candidate, response.status_code
                except HTTPException as exc:
                    return candidate, exc.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            changes = list(pool.map(rotate, candidates))
        assert sorted(code for _, code in changes) == [204, 401]
        winner = next(password for password, code in changes if code == 204)
        with Session(scoped) as db:
            record = db.get(User, uid)
            assert record is not None and record.token_version == 1
            assert verify_password(winner, record.password_hash)
    finally:
        # Drop ONLY the randomly named schema created by this test.
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True, if_exists=True))
        engine.dispose()
