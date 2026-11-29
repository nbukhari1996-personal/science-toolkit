from django.urls import path

from tools import views

urlpatterns = [
    path("", views.index, name="index"),
    path("ask/", views.ask, name="ask"),
    path("tools/<slug:slug>/", views.tool_detail, name="tool_detail"),
    path("constants/", views.constants_table, name="constants"),
    path("constants/<slug:slug>/", views.constants_table, name="constant_detail"),
]
