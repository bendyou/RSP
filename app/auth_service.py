from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import AccessToken

from app.errors import AlreadyExists, NotFound
from app.repository.django import DjangoUserRepository

User = get_user_model()


class AuthService:
    def __init__(self, users=None):
        self.users = users or DjangoUserRepository()

    def register(self, email, password):
        email = email.strip().lower()
        try:
            self.users.get_by_email(email)
        except NotFound:
            pass
        else:
            raise AlreadyExists("email is already registered")
        return self.users.create(email, password)

    def login(self, email, password):
        try:
            user = self.users.get_by_email(email.strip().lower())
        except NotFound as error:
            raise AuthenticationFailed("invalid email or password") from error
        if not user.is_active or not user.check_password(password):
            raise AuthenticationFailed("invalid email or password")
        token = AccessToken.for_user(user)
        token["role"] = "admin" if user.is_staff else "user"
        return {"accessToken": str(token), "tokenType": "Bearer", "expiresIn": settings.JWT_TTL}
