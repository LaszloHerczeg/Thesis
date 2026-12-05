from django.contrib import admin

from evaluation.models import EvalRun, EvalCase, EvalClassification

# Register your models here.
@admin.register(EvalRun)
class EvalRunAdmin(admin.ModelAdmin):
    list_display = ("id", "mode", "created_at", "accuracy_display", "duration", 'pair')
    readonly_fields = ("created_at", "duration", 'pair')

    @admin.display(description="Accuracy", ordering="accuracy")
    def accuracy_display(self, obj):
        """
        Displays the accuracy of the run as a percentage rounded to three decimal places
        """
        if obj.accuracy is None:
            return "-"
        return f"{obj.accuracy:.3%}%"


@admin.register(EvalCase)
class EvalCaseAdmin(admin.ModelAdmin):
    list_display = ("pk", "key", "status", "error", "failure_reason","expected_category",  "predicted_category","is_follow_up_expected", "mode", "is_active", "created_at")
    ordering = ("key", "pk")





@admin.register(EvalClassification)
class EvalClassificationAdmin(admin.ModelAdmin):
    list_display = ("pk", "case__key", "run__id","passed", "case__expected_category", "predicted_category", "case__is_follow_up_expected", "is_follow_up_asked", "case__failure_reason", "case__status", "mode", "is_matching_made", "created_at")
    ordering = ("-created_at",)
    list_select_related = ("case", "predicted_category")

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("rules_applied")
