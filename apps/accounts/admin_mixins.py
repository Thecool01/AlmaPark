from django.contrib import admin


class AdminRoleModelAdmin(admin.ModelAdmin):
    """Full CRUD for users with the ADMIN role; nobody else."""

    def _is_admin(self, request):
        return request.user.is_active and getattr(request.user, "role", None) == "ADMIN"

    def has_module_permission(self, request):
        return self._is_admin(request)

    def has_view_permission(self, request, obj=None):
        return self._is_admin(request)

    def has_add_permission(self, request):
        return self._is_admin(request)

    def has_change_permission(self, request, obj=None):
        return self._is_admin(request)

    def has_delete_permission(self, request, obj=None):
        return self._is_admin(request)
