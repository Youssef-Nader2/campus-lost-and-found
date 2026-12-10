"""Small stand-ins shared by unit tests that run without PostgreSQL."""

from sqlalchemy.exc import OperationalError


def database_down():
    """A session factory that fails at once, like an unreachable database.

    Unit tests use a dummy DATABASE_URL; without this, pages that touch the
    database (e.g. the form's category suggestions) wait for a real connection
    attempt to time out.
    """
    raise OperationalError(
        "connect", {}, Exception("unit tests run without a database")
    )
