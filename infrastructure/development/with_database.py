"""Build the local Docker DSN without placing it in command arguments or output."""

import os
import sys
import uuid
from urllib.parse import quote


def main() -> None:
    arguments = sys.argv[1:]
    if not arguments:
        raise SystemExit("Pass a command to run with the local database.")
    name = os.environ["POSTGRES_DB"]
    if arguments[0] == "pytest":
        if os.environ.get("STACKNOVA_DISPOSABLE_DATABASE") != "1":
            raise SystemExit("Run pytest through the isolated Compose test service.")
        name = "stacknova_checks_" + uuid.uuid4().hex[:12]
    user = quote(os.environ["POSTGRES_USER"], safe="")
    password = quote(os.environ["POSTGRES_PASSWORD"], safe="")
    host = os.environ["POSTGRES_HOST"]
    os.environ["DATABASE_URL"] = f"postgresql+asyncpg://{user}:{password}@{host}:5432/{quote(name, safe='')}"
    if arguments[0] == "migrate":
        from alembic import command
        from alembic.config import Config

        config = Config("alembic.ini")
        print("Database revision before upgrade:", flush=True)
        command.current(config)
        command.upgrade(config, "head")
        print("Database revision after upgrade:", flush=True)
        command.current(config, check_heads=True)
        return
    # Replace the launcher so Docker signals reach the requested foreground process.
    os.execvp(arguments[0], arguments)  # noqa: S606


if __name__ == "__main__":
    main()
