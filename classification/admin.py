from django.contrib import admin

from classification.models import Classification, Rule, CaseForFollowUp, FollowUp


@admin.register(CaseForFollowUp)
class CaseForFollowUpAdmin(admin.ModelAdmin):
    list_display = ("pk", "description", "created_at")
    ordering = ("pk",)

@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = ("pk", "question", "options", "useful_when", "category__name", "created_at", "updated_at")
    ordering = ("-updated_at", "-created_at", "pk")

@admin.register(Rule)
class RuleAdmin(admin.ModelAdmin):
    list_display = ("pk", "category", "expression", "weight", "is_positive", "is_active", "created_at", "updated_at")
    ordering = ("-updated_at", "-created_at",)

@admin.register(Classification)
class ClassificationAdmin(admin.ModelAdmin):
    list_display = ("pk", "case", "predicted_category", "case__failure_reason", "case__status", "mode", "is_matching_made", "created_at")
    ordering = ("-created_at",)
    list_select_related = ("case", "predicted_category")

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("rules_applied")
