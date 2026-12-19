from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        EMPLOYEE = "employee", "Empleado"
        CLIENT = "client", "Cliente"

    role = models.CharField("Rol operativo", max_length=12, choices=Role, default=Role.CLIENT)
    avatar = models.PositiveSmallIntegerField(default=1, choices=[(n, str(n)) for n in range(1, 5)])

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=["admin", "employee", "client"]), name="valid_role"),
            models.CheckConstraint(condition=models.Q(is_staff=models.F("is_superuser")), name="technical_admin_only"),
        ]

    @property
    def role_label(self):
        return "Superadministrador" if self.is_superuser else self.get_role_display()

    @property
    def internal(self):
        return self.is_superuser or self.role in (self.Role.ADMIN, self.Role.EMPLOYEE)

    @property
    def manager(self):
        return self.is_superuser or self.role == self.Role.ADMIN
