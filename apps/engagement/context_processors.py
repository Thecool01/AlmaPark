def notifications(request):
    """Unread notification count for the bell in the navigation bar."""
    if request.user.is_authenticated:
        return {"unread_count": request.user.notifications.filter(is_read=False).count()}
    return {"unread_count": 0}
