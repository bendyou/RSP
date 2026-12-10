from time import monotonic

from app.errors import Conflict, Forbidden, InvalidInput

started_at = monotonic()


def get_health(name, version, environment):
    return {
        "status": "pass",
        "app_name": name,
        "version": version,
        "environment": environment,
        "uptime_seconds": int(monotonic() - started_at),
    }


class ServerService:
    def __init__(self, servers):
        self.servers = servers

    def create(self, owner_id, **values):
        self._validate(values)
        values["name"] = values["name"].strip()
        values["host"] = values["host"].strip()
        values["username"] = values["username"].strip()
        return self.servers.create(owner_id, **values)

    def get(self, server_id, owner_id=None):
        server = self.servers.get_by_id(server_id)
        if owner_id is not None and server.created_by_id != owner_id:
            raise Forbidden("Сервер принадлежит другому пользователю")
        return server

    def list(self, owner_id, limit, offset):
        return self.servers.list(owner_id, limit, offset)

    def update(self, server_id, owner_id, **values):
        self.get(server_id, owner_id)
        self._validate(values)
        values["name"] = values["name"].strip()
        values["host"] = values["host"].strip()
        values["username"] = values["username"].strip()
        return self.servers.update(server_id, owner_id, **values)

    def delete(self, server_id, owner_id):
        self.get(server_id, owner_id)
        self.servers.delete(server_id, owner_id)

    @staticmethod
    def _validate(values):
        for field in ("name", "host", "username"):
            if not values.get(field, "").strip():
                raise InvalidInput(f"Поле {field} обязательно")
        if not 1 <= int(values.get("port", 22)) <= 65535:
            raise InvalidInput("Порт должен быть от 1 до 65535")


class MetricService:
    fields = ("cpu_percent", "memory_percent", "disk_percent")

    def __init__(self, servers, metrics):
        self.servers = servers
        self.metrics = metrics

    def create(self, owner_id, server_id, **values):
        server = self.servers.get_by_id(server_id)
        if owner_id is not None and server.created_by_id != owner_id:
            raise Forbidden("Сервер принадлежит другому пользователю")
        if not server.is_active:
            raise Conflict("Мониторинг приостановленного сервера недоступен")
        for field in self.fields:
            value = values[field]
            if not 0 <= value <= 100:
                raise InvalidInput(f"Поле {field} должно быть от 0 до 100")
        return self.metrics.create(server_id, **values)

    def list(self, owner_id, server_id, limit, offset):
        server = self.servers.get_by_id(server_id)
        if owner_id is not None and server.created_by_id != owner_id:
            raise Forbidden("Сервер принадлежит другому пользователю")
        return self.metrics.list(server_id, limit, offset)
