import uuid

from django.db import models
from django.urls import reverse

from classification.models import ClassificationMode

MAX_DESCRIPTION_LENGTH = 5000
MIN_DESCRIPTION_LENGTH = 30


class FormatChoices(models.TextChoices):
    EITHER = 'either', 'Személyes/Online'
    IN_PERSON = 'in_person', 'Személyes'
    ONLINE = 'online', 'Online'

class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(max_length=500)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name

class BaseCase(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = 'in_progress', 'Folyamatban'
        DONE = 'done', 'Besorolva'
        MORE_INFORMATION_NEEDED = 'more_information_needed', 'Több információ szükséges'
        NOT_SUPPORTED = 'not_supported', 'Nem támogatott'
        FAILED = 'failed', 'Sikertelen'
    class FailureReason(models.TextChoices):
        LOW_SCORE = 'low_score'
        NO_CLEAR_WINNER = 'no_clear_winner'
        DONT_KNOW = "dont_know"
        LLM_NOT_SUPPORTED = "llm_other"
        TEMPORARY = "temporary"
        INTERNAL = "internal"

    description = models.TextField(max_length=MAX_DESCRIPTION_LENGTH)
    status = models.CharField(choices=Status.choices, max_length=50, default='in_progress')
    error = models.TextField(blank=True, null=True)
    failure_reason = models.TextField(max_length=20, choices=FailureReason.choices, blank=True, null=True)
    predicted_category = models.ForeignKey(Category, on_delete=models.CASCADE, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    mode = models.CharField(max_length=10, choices=ClassificationMode.choices, default=ClassificationMode.RULE)

    class Meta:
        abstract = True

class Case(BaseCase):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey('account.User', on_delete=models.CASCADE)
    city = models.CharField(max_length=100)
    language = models.ManyToManyField('account.Language', blank=True)
    format = models.CharField(choices=FormatChoices.choices, max_length=50, default=FormatChoices.EITHER)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)


    def __str__(self):
        return f"{self.user.username}'s case created at {self.created_at}"

    def list_language(self):
        return ", ".join(str(language) for language in self.language.all())

    class Meta:
        permissions = [
            ("view_all_cases", "Can view all cases"),
        ]

    def get_absolute_url(self):
        return reverse('case:case_detail', args=[self.pk])