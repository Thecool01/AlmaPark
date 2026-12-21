from django.urls import path

from . import api

app_name = "api"
urlpatterns = [
    path("parkings/", api.parkings, name="parkings"),
    path("parkings/<int:pk>/", api.parking_detail, name="parking"),
]
