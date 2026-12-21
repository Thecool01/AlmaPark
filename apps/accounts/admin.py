from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .admin_mixins import AdminRoleModelAdmin
from .models import User


@admin.register(User)
class AlmaParkUserAdmin(AdminRoleModelAdmin, UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("AlmaPark", {"fields": ("role", "preferred_language", "points")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("AlmaPark", {"fields": ("role", "preferred_language")}),)
    list_display = ("username", "email", "role", "points", "is_active", "date_joined")
    list_filter = ("role", "is_active", "preferred_language")
    search_fields = ("username", "email", "first_name", "last_name")
    readonly_fields = ("is_staff", "is_superuser", "last_login", "date_joined")
