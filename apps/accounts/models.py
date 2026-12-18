from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils.translation import gettext_lazy as _

class AlmaParkUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", "ADMIN")
        if extra_fields["role"] != "ADMIN":
            raise ValueError("A superuser must have the ADMIN role.")
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    objects = AlmaParkUserManager()

    class Role(models.TextChoices):
        DRIVER = "DRIVER", _("Driver")
        OPERATOR = "OPERATOR", _("Operator")
        ADMIN = "ADMIN", _("Administrator")

    role = models.CharField(max_length=12, choices=Role.choices, default=Role.DRIVER)
    language = models.CharField(max_length=2, choices=[("en", "English"), ("ru", "Русский"), ("kk", "Қазақша")], default="en")
    points = models.PositiveIntegerField(default=0)
