from django.urls import path

from tools import views

urlpatterns = [
    path("", views.index, name="index"),
    path("tools/<slug:slug>/", views.tool_detail, name="tool_detail"),
]
