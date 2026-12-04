from django.apps import AppConfig


class ClassificationConfig(AppConfig):
    name = 'classification'

    def ready(self):
        from django.db.models.signals import post_save, post_delete

        from classification.models import Rule
        from classification.signals import clear_rules_cache

        post_save.connect(clear_rules_cache, sender=Rule)
        post_delete.connect(clear_rules_cache, sender=Rule)