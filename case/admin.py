from django.contrib import admin


from case.models import Case, Category

# Register your models here.


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ("pk", "user", "status", "error", "failure_reason", "predicted_category", "mode", "created_at")
    ordering = ("-created_at",)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
