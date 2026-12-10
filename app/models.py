from django.conf import settings
from django.db import models
from django.db.models import Q


class Server(models.Model):
    name = models.CharField(max_length=120)
    host = models.CharField(max_length=255)
    port = models.PositiveIntegerField(default=22)
    username = models.CharField(max_length=120)
    auth_type = models.CharField(max_length=20, choices=[("password", "Password"), ("private_key", "Private key")], default="password")
    password = models.CharField(max_length=255, blank=True)
    private_key = models.TextField(blank=True)
    passphrase = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="servers")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(port__gte=1) & Q(port__lte=65535), name="server_port_range"),
            models.UniqueConstraint(fields=["created_by", "name"], name="unique_server_name_per_owner"),
        ]
        indexes = [models.Index(fields=["created_by", "created_at"], name="server_owner_created_idx")]


class ServerMetric(models.Model):
    server = models.ForeignKey(Server, on_delete=models.CASCADE, related_name="metrics")
    cpu_percent = models.DecimalField(max_digits=5, decimal_places=2)
    memory_percent = models.DecimalField(max_digits=5, decimal_places=2)
    disk_percent = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(cpu_percent__gte=0) & Q(cpu_percent__lte=100), name="metric_cpu_range"),
            models.CheckConstraint(condition=Q(memory_percent__gte=0) & Q(memory_percent__lte=100), name="metric_memory_range"),
            models.CheckConstraint(condition=Q(disk_percent__gte=0) & Q(disk_percent__lte=100), name="metric_disk_range"),
        ]
        indexes = [models.Index(fields=["server", "-created_at"], name="metric_server_created_idx")]


class Transaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=30)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gte=0), name="transaction_amount_nonnegative")]
        indexes = [models.Index(fields=["user", "-created_at"], name="transaction_user_created_idx")]
