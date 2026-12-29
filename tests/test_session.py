from sqlalchemy import text

from app.db.session import get_session


def test_get_session_yields_a_working_session() -> None:
    sessions = get_session()
    session = next(sessions)

    assert session.scalar(text("SELECT 1")) == 1

    sessions.close()
