import uuid


def new_id() -> str:
    """New primary key for rows created after the Postgres migration."""
    return uuid.uuid4().hex
