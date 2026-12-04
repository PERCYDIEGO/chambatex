from django.urls import path

from . import views

app_name = "opiniones"
urlpatterns = [
    path("opinion/", views.responder, name="responder"),
    path("opinion/<int:pk>/", views.comentar, name="comentar"),
]
