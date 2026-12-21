from django.urls import path

from . import views

app_name = "operator"
urlpatterns = [
    path("", views.operator_dashboard, name="dashboard"),
    path("parkings/<int:pk>/", views.operator_parking, name="parking"),
    path("parkings/<int:pk>/free/", views.operator_set_free, name="set_free"),
    path("parkings/<int:pk>/capacity/", views.operator_capacity, name="capacity"),
]
