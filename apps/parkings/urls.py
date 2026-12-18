from django.urls import path
from . import views

app_name = "parkings"
urlpatterns = [
    path("", views.parking_list, name="list"),
    path("<int:pk>/", views.parking_detail, name="detail"),
]
