import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.config")

from django.core.management import execute_from_command_line
from app.config import HTTP_HOST, HTTP_PORT

if __name__ == "__main__":
    command = sys.argv[1:] or ["runserver", f"{HTTP_HOST}:{HTTP_PORT}"]
    execute_from_command_line([sys.argv[0], *command])
