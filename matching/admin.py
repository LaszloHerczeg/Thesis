from django.contrib import admin

from matching.models import Recommendation

@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ("pk", "case__id", "lawyer__user__first_name", "lawyer__user__last_name", "classification__id","rank", "created_at")
    ordering = ("-created_at",)
    list_select_related = ("case", "classification", "lawyer")
