from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from .models import User


class NewUser(AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = User


class EditUser(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User


@admin.register(User)
class AccountsAdmin(UserAdmin):
    add_form, form = NewUser, EditUser
    list_display = ("username", "email", "role_label", "is_active")
    list_filter = ("role", "is_superuser", "is_active")
    fieldsets = (
        (None, {"fields": ("username", "password", "is_active")}),
        ("Perfil", {"fields": ("first_name", "last_name", "email", "avatar")}),
        ("Acceso", {"fields": ("role", "is_superuser")}),
    )
    add_fieldsets = ((None, {"fields": ("username", "email", "role", "usable_password", "password1", "password2")}),)

    def get_readonly_fields(self, request, obj=None):
        return ("is_superuser", "role") if obj and obj.is_superuser else ("is_superuser",)
