from django.urls import path

from case import views

app_name = "case"
# TODO: fix urls
urlpatterns = [
    # ex:/case
    path("", views.CaseListView.as_view(), name="case_list"),
    # ex:/case/1
    path("<uuid:pk>/", views.CaseDetailView.as_view(), name="case_detail"),
    # ex:case/new
    path("new/", views.create_case, name="create_case"),

    path("<uuid:case_pk>/edit/", views.edit_case, name="edit_case"),

    path("<uuid:case_pk>/retry/", views.retry_case, name="retry_case"),

    # ex:case/result/rule/1
    path("<uuid:case_pk>/results/<int:classification_pk>", views.classification_result, name="classification_result"),

    path("<uuid:case_pk>/fallback", views.classification_fallback, name="classification_fallback"),

    path("<uuid:case_pk>/clarify", views.clarify, name="clarify"),
]