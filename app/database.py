from time import sleep

from django.db import connections


def wait_for_database():
    for attempt in range(10):
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
            return
        except Exception as error:
            connections.close_all()
            if attempt == 9:
                raise RuntimeError("Не удалось подключиться к базе данных") from error
            sleep(2)
