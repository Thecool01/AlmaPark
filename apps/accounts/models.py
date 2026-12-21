from django.conf import settings
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class AlmaParkUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        if extra_fields["role"] != User.Role.ADMIN:
            raise ValueError("A superuser must have the ADMIN role.")
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """System user. The role decides what the user may do (ER: User)."""

    class Role(models.TextChoices):
        DRIVER = "DRIVER", _("Driver")
        OPERATOR = "OPERATOR", _("Operator")
        ADMIN = "ADMIN", _("Administrator")

    role = models.CharField(_("role"), max_length=12, choices=Role.choices, default=Role.DRIVER)
    preferred_language = models.CharField(
        _("preferred language"), max_length=5, choices=settings.LANGUAGES, default="en"
    )
    points = models.PositiveIntegerField(_("points"), default=0)

    objects = AlmaParkUserManager()

    @property
    def is_driver(self):
        return self.role == self.Role.DRIVER

    @property
    def is_operator(self):
        return self.role == self.Role.OPERATOR

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    def save(self, *args, **kwargs):
        # Only the ADMIN role may use the admin panel; other roles never keep staff rights.
        self.is_staff = self.role == self.Role.ADMIN
        if self.role != self.Role.ADMIN:
            self.is_superuser = False
        super().save(*args, **kwargs)
