from django.urls import path

from . import views

app_name = "reservations"
urlpatterns = [
    path("", views.my_reservations, name="list"),
    path("parking/<int:parking_id>/", views.reserve, name="reserve"),
    path("<int:pk>/cancel/", views.cancel, name="cancel"),
    path("<int:pk>/arrive/", views.arrive, name="arrive"),
]
