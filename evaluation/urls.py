from django.urls import path
from . import views

app_name = "evaluation"

urlpatterns = [
    path("run/", views.EvalRunListView.as_view(), name="evalrun_list"),

    path("run/new", views.create_erun, name="create_evalrun"),

    path("run/<int:pk>", views.EvalRunDetailView.as_view(), name="evalrun_detail"),
]