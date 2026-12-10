import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.config")

from django.core.management import execute_from_command_line
from app.config import DB_HOST, HTTP_HOST, HTTP_PORT

if __name__ == "__main__":
    command = sys.argv[1:] or ["runserver", f"{HTTP_HOST}:{HTTP_PORT}"]
    if command[0] == "runserver" and DB_HOST:
        import django

        django.setup()
        from app.database import wait_for_database

        wait_for_database()
    execute_from_command_line([sys.argv[0], *command])
