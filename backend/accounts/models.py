"""Custom User model with role-based access and agent online status."""
import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Manager for custom User model using email as the unique identifier."""

    def _generate_unique_username(self, email: str, preferred: str | None = None) -> str:
        base = (preferred or email.split("@")[0]).strip().lower()[:120] or "user"
        candidate = base
        while self.model.objects.filter(username=candidate).exists():
            candidate = f"{base}_{uuid.uuid4().hex[:6]}"
        return candidate

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        username = extra_fields.pop("username", None)
        extra_fields["username"] = self._generate_unique_username(email, username)
        extra_fields.setdefault("role", User.Role.USER)

        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email=email, password=password, **extra_fields)


class User(AbstractUser):
    """Platform user supporting both customer ('user') and support agent ('admin') roles."""

    class Role(models.TextChoices):
        USER = "user", "User"
        ADMIN = "admin", "Admin"

    email = models.EmailField(unique=True, db_index=True)
    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
        db_index=True,
    )
    is_online = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_staff or self.is_superuser

    @property
    def display_name(self) -> str:
        full_name = self.get_full_name().strip()
        return full_name or self.username or self.email.split("@")[0]

    def __str__(self) -> str:
        return f"{self.email} ({self.role})"
