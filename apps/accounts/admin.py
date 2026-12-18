from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class AlmaParkUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("AlmaPark", {"fields": ("role", "language", "points")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("AlmaPark", {"fields": ("role", "language")}),)
    list_display = ("username", "email", "role", "is_staff", "is_active")
    list_filter = UserAdmin.list_filter + ("role",)
