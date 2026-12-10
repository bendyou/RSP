from rest_framework import serializers

from app.models import Server, ServerMetric


class ServerWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    host = serializers.CharField(max_length=255)
    port = serializers.IntegerField(min_value=1, max_value=65535, default=22)
    username = serializers.CharField(max_length=120)
    auth_type = serializers.ChoiceField(choices=["password", "private_key"], default="password")
    password = serializers.CharField(max_length=255, required=False, allow_blank=True, write_only=True)
    private_key = serializers.CharField(required=False, allow_blank=True, write_only=True)
    passphrase = serializers.CharField(max_length=255, required=False, allow_blank=True, write_only=True)
    is_active = serializers.BooleanField(default=True)

    def validate(self, attrs):
        auth_type = attrs.get("auth_type", self.instance.auth_type if self.instance else "password")
        password = attrs.get("password", self.instance.password if self.instance else "")
        private_key = attrs.get("private_key", self.instance.private_key if self.instance else "")
        if auth_type == "password" and not password:
            raise serializers.ValidationError({"password": "Укажите пароль SSH"})
        if auth_type == "private_key" and not private_key:
            raise serializers.ValidationError({"private_key": "Укажите приватный ключ SSH"})
        return attrs


class ServerResponseSerializer(serializers.ModelSerializer):
    created_by = serializers.IntegerField(source="created_by_id", read_only=True)

    class Meta:
        model = Server
        fields = ["id", "name", "host", "port", "username", "auth_type", "is_active", "created_at", "updated_at", "created_by"]
        read_only_fields = fields


class MetricWriteSerializer(serializers.Serializer):
    cpu_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    memory_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    disk_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)


class MetricResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServerMetric
        fields = ["id", "server_id", "cpu_percent", "memory_percent", "disk_percent", "created_at"]
        read_only_fields = fields


class ServerListQuerySerializer(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=100, default=20)
    offset = serializers.IntegerField(min_value=0, default=0)
