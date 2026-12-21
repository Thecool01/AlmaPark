from django.urls import path

from . import views

app_name = "engagement"
urlpatterns = [
    path("reviews/parking/<int:parking_id>/", views.add_review, name="review"),
    path("favorites/", views.favorites, name="favorites"),
    path("favorites/parking/<int:parking_id>/", views.favorite, name="favorite"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read/", views.mark_all_read, name="mark_read"),
]
