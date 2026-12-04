from django.db import models, transaction

from account.models import Lawyer
from case.models import FormatChoices
from matching.models import Recommendation

WEIGHTS= {
    "language": 3,
    "format": 1,
    "price": 2,
    "default": 0
}


def matching(case, classification):
    recommendation_pk_list = []
    if classification.is_matching_made:
        recommendation_pk_list = list(
            Recommendation.objects
            .filter(case=case, classification=classification)
            .order_by("rank")
            .values_list("pk", flat=True)
        )

    else:
        score = models.Value(0, output_field=models.IntegerField())

        # Hard filters: exclude non-matching lawyers
        lawyer_list = Lawyer.objects.filter(specialty=classification.predicted_category).filter(models.Q(is_online=True) | models.Q(is_in_person=True)).distinct()
        if case.city:
            lawyer_list = lawyer_list.filter(city=case.city)

        # Soft filters: score lawyers based on matching
        if case.language.exists():
            speaks_language = Lawyer.objects.filter(
                pk=models.OuterRef("pk"),
                language__in = case.language.all()
            )
            score += models.Case(
                models.When(models.Exists(speaks_language), then=models.Value(WEIGHTS["language"])),
                default=models.Value(WEIGHTS["default"]),
                output_field=models.IntegerField()
            )

        if case.format == FormatChoices.IN_PERSON:
            score += models.Case(
                models.When(is_in_person=True, then=models.Value(WEIGHTS["format"])),
                default=models.Value(WEIGHTS["default"]),
                output_field=models.IntegerField()
            )
        elif case.format == FormatChoices.ONLINE:
            score += models.Case(
                models.When(is_online=True, then=models.Value(WEIGHTS["format"])),
                default=models.Value(WEIGHTS["default"]),
                output_field=models.IntegerField()
            )

        if case.hourly_rate:
            score += models.Case(
                models.When(price__lte=case.hourly_rate, then=models.Value(WEIGHTS["price"])),
                default=models.Value(WEIGHTS["default"]),
                output_field=models.IntegerField()
            )

        best = lawyer_list.annotate(match_score=score).order_by("-match_score", "price", "pk")[:3]

        with transaction.atomic():
            for i, lawyer in enumerate(best):
                recommendation = Recommendation(case=case, classification=classification, lawyer=lawyer, rank=i+1)
                recommendation.save()
                recommendation_pk_list.append(recommendation.pk)
            classification.is_matching_made = True
            classification.save(update_fields=["is_matching_made"])

    return recommendation_pk_list

