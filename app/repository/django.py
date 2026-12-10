from django.contrib.auth import get_user_model
from django.db import DataError, IntegrityError, transaction

from app.errors import AlreadyExists, Conflict, InvalidInput, NotFound
from app.models import Server, ServerMetric

User = get_user_model()


def map_integrity_error(error):
    cause = error.__cause__
    code = getattr(cause, "sqlstate", None) or getattr(cause, "pgcode", None)
    message = str(cause or error).lower()
    if code == "23505" or "unique constraint" in message:
        return AlreadyExists("Запись уже существует")
    if code == "23503" or "foreign key constraint" in message:
        return Conflict("Запись связана с другими данными")
    if code in {"23514", "22P02", "22003"} or "check constraint" in message:
        return InvalidInput("Нарушено ограничение данных")
    return Conflict("Невозможно сохранить запись")


def _find(query):
    try:
        return query.get()
    except (User.DoesNotExist, Server.DoesNotExist, ServerMetric.DoesNotExist) as error:
        raise NotFound("Запись не найдена") from error


class DjangoUserRepository:
    def create(self, email, password):
        try:
            with transaction.atomic():
                return User.objects.create_user(username=email, email=email, password=password)
        except (DataError, IntegrityError) as error:
            raise map_integrity_error(error) from error

    def get_by_id(self, user_id):
        return _find(User.objects.filter(pk=user_id))

    def get_by_email(self, email):
        return _find(User.objects.filter(email__iexact=email))

    def list(self, limit=100, offset=0):
        return list(User.objects.order_by("id")[offset:offset + limit])

    def update(self, user_id, **values):
        user = self.get_by_id(user_id)
        for field in ("email", "is_staff", "is_active"):
            if field in values:
                setattr(user, field, values[field])
        try:
            user.save()
        except (DataError, IntegrityError) as error:
            raise map_integrity_error(error) from error
        return user

    def delete(self, user_id):
        user = self.get_by_id(user_id)
        user.delete()


class DjangoServerRepository:
    fields = {"name", "host", "port", "username", "auth_type", "password", "private_key", "passphrase", "is_active"}

    def create(self, owner_id, **values):
        try:
            with transaction.atomic():
                return Server.objects.create(created_by_id=owner_id, **{k: v for k, v in values.items() if k in self.fields})
        except (DataError, IntegrityError) as error:
            raise map_integrity_error(error) from error

    def get_by_id(self, server_id, owner_id=None):
        query = Server.objects.filter(pk=server_id)
        if owner_id is not None:
            query = query.filter(created_by_id=owner_id)
        return _find(query)

    def list(self, owner_id, limit=100, offset=0):
        query = Server.objects.all() if owner_id is None else Server.objects.filter(created_by_id=owner_id)
        return list(query.order_by("-created_at", "id")[offset:offset + limit])

    def update(self, server_id, owner_id, **values):
        server = self.get_by_id(server_id, owner_id)
        for field in self.fields:
            if field in values:
                setattr(server, field, values[field])
        try:
            server.save()
        except (DataError, IntegrityError) as error:
            raise map_integrity_error(error) from error
        return server

    def delete(self, server_id, owner_id):
        server = self.get_by_id(server_id, owner_id)
        server.delete()


class DjangoMetricRepository:
    fields = {"cpu_percent", "memory_percent", "disk_percent"}

    def create(self, server_id, **values):
        try:
            with transaction.atomic():
                return ServerMetric.objects.create(server_id=server_id, **{k: v for k, v in values.items() if k in self.fields})
        except (DataError, IntegrityError) as error:
            raise map_integrity_error(error) from error

    def get_by_id(self, metric_id):
        return _find(ServerMetric.objects.filter(pk=metric_id))

    def list(self, server_id, limit=100, offset=0):
        return list(ServerMetric.objects.filter(server_id=server_id).order_by("-created_at", "id")[offset:offset + limit])

    def update(self, metric_id, **values):
        metric = self.get_by_id(metric_id)
        for field in self.fields:
            if field in values:
                setattr(metric, field, values[field])
        try:
            metric.save()
        except (DataError, IntegrityError) as error:
            raise map_integrity_error(error) from error
        return metric

    def delete(self, metric_id):
        metric = self.get_by_id(metric_id)
        metric.delete()
