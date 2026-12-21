from django.contrib import admin

from apps.accounts.admin_mixins import AdminRoleModelAdmin

from .models import Favorite, Notification, Review


@admin.register(Review)
class ReviewAdmin(AdminRoleModelAdmin):
    """Moderation: administrators can search, filter and delete reviews."""
    list_display = ("parking", "user", "rating", "comment", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("parking__name", "user__username", "comment")


@admin.register(Favorite)
class FavoriteAdmin(AdminRoleModelAdmin):
    list_display = ("user", "parking", "created_at")
    search_fields = ("user__username", "parking__name")


@admin.register(Notification)
class NotificationAdmin(AdminRoleModelAdmin):
    list_display = ("user", "message", "is_read", "created_at")
    list_filter = ("is_read",)
    search_fields = ("user__username", "message")
