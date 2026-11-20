import time

from django.db import transaction

from classification.models import ClassificationMode
from classification.services import process_case
from evaluation.models import EvalCase, EvalRun


def evaluate_cases():
    ecases = EvalCase.objects.all()
    num_ecases = len(ecases)

    for ecase in ecases:
        if ecase.mode != ClassificationMode.RULE:
            ecase.mode = ClassificationMode.RULE
            ecase.save(update_fields=["mode"])

    num_right = 0
    results_rule = []

    erun_rule = EvalRun.objects.create(mode=ClassificationMode.RULE)

    erun_start_rule = time.perf_counter()

    for ecase in ecases:

        # classification
        ecase_start = time.perf_counter()
        _, eclassification, _ = process_case(ecase, allow_questions=True, is_test=True, run = erun_rule)
        duration = time.perf_counter() - ecase_start

        if eclassification is None:
            results_rule.append({
                "key": ecase.key,
                "expected": ecase.expected_category,
                "predicted": "Error",
                "score": None,
                "followup_expected": ecase.is_follow_up_expected,
                "followup_asked": False,
                "duration": duration,
                "passed": False,
            })
            continue

        # save passed
        same = ecase.expected_category == eclassification.predicted_category
        fe, fa = ecase.is_follow_up_expected, eclassification.is_follow_up_asked
        eclassification.passed = (same and fe is False and fa is False) or (not same and fe is True and fa is True)

        # save classification duration
        eclassification.duration = duration
        eclassification.save(update_fields=["duration", "passed"])

        # save results
        results_rule.append({"key": ecase.key,
                          "expected": ecase.expected_category.name,
                          "predicted": eclassification.predicted_category.name if eclassification.predicted_category else ecase.failure_reason,
                          "score": max(eclassification.points.values()),
                          "followup_expected": ecase.is_follow_up_expected,
                          "followup_asked": eclassification.is_follow_up_asked,
                        "duration": duration,
                        "passed": eclassification.passed,})

        if eclassification.passed:
            num_right += 1

    # save run duration
    erun_rule.duration = time.perf_counter() - erun_start_rule
    erun_rule.accuracy = num_right / num_ecases
    erun_rule.results = results_rule
    erun_rule.save(update_fields=["duration", "accuracy", "results"])

    for ecase in ecases:
        if ecase.mode != ClassificationMode.LLM:
            ecase.mode = ClassificationMode.LLM
            ecase.save(update_fields=["mode"])

    results_llm = []
    num_right = 0

    erun_llm = EvalRun.objects.create(mode=ClassificationMode.LLM)

    erun_start_llm = time.perf_counter()

    for ecase in ecases:

        # classification
        ecase_start = time.perf_counter()
        _, eclassification, _ = process_case(ecase, is_test=True, run = erun_llm)
        duration = time.perf_counter() - ecase_start

        if eclassification is None:
            results_llm.append({
                "key": ecase.key,
                "expected": ecase.expected_category,
                "predicted": "Error",
                "duration": duration,
                "reasoning": f"Hiba: {ecase.error}",
                "passed": False,
            })
            continue

        # save passed
        eclassification.passed = ecase.expected_category == eclassification.predicted_category

        # save classification duration
        eclassification.duration = duration
        eclassification.save(update_fields=["duration", "passed"])

        # save results
        results_llm.append({"key": ecase.key,
                          "expected": ecase.expected_category.name,
                          "predicted": eclassification.predicted_category.name if eclassification.predicted_category else None,
                        "duration": duration,
                        "reasoning":eclassification.reasoning,
                        "passed": eclassification.passed,})

        if eclassification.passed:
            num_right += 1

    # save run duration
    erun_llm.duration = time.perf_counter() - erun_start_llm
    erun_llm.accuracy = num_right / num_ecases
    erun_llm.results = results_llm
    erun_llm.save(update_fields=["duration", "accuracy", "results"])

    # pair eruns
    # if a test breaks, the pairs are not set so the next test run deletes both unfinished runs
    with transaction.atomic():
        erun_rule.pair = erun_llm
        erun_llm.pair = erun_rule
        erun_rule.save(update_fields=["pair"])
        erun_llm.save(update_fields=["pair"])

    return erun_rule, results_rule, erun_llm, results_llm

