from collections import Counter
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from case.models import Category, Case
from classification.models import Classification, Rule, BaseClassification
from classification.services import classify_rule, MIN_WINNING_SCORE

# Create your tests here.

FAKE_RULES = {
    "kw1": {"1": (1000, 1),},
    "kw2": {"2": (400, 2)},
    "kw3": {"2": (500, 3),},
    "kw0": {"1": (10, 4)},
}


FAKE_AMBIGUOUS = {
    "kw0": ["kw1", "kw2"],
}

# Classified as category 1
FAKE_NGRAMS_1 = Counter({
    "kw1": 5,
    "kw2": 1,
})

# Follow-up question needed
FAKE_NGRAMS_2 = Counter({
    "kw0": 5,
    "kw3": 10,
})

# Not supported - not enough points
FAKE_NGRAMS_3 = Counter({
    "kw1": (MIN_WINNING_SCORE / 2) / FAKE_RULES["kw1"]["1"][0]
})

# Not supported - too small diff
FAKE_NGRAMS_4 = Counter({
    "kw1": MIN_WINNING_SCORE / FAKE_RULES["kw1"]["1"][0],
    "kw2": MIN_WINNING_SCORE / FAKE_RULES["kw2"]["2"][0]
})

User = get_user_model()

class ClassifyRuleTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='testuser', password='testpassword')
        cls.case = Case.objects.create(user=cls.user, description='test case')
        cls.category1 = Category.objects.create(pk=1, name='category1')
        cls.category2 = Category.objects.create(pk=2, name='category2')
        cls.rule1 = Rule.objects.create(pk=1, category=cls.category1, expression='kw1', weight=1000)
        cls.rule2 = Rule.objects.create(pk=2, category=cls.category2, expression='kw2', weight=400)
        cls.rule3 = Rule.objects.create(pk=3, category=cls.category2, expression='kw3', weight=500)
        # Rule for ambiguous word
        cls.rule0 = Rule.objects.create(pk=4, category=cls.category1, expression='kw0', weight=10)

    @patch("classification.services.get_rules", return_value=FAKE_RULES)
    @patch("classification.services.AMBIGUOUS", FAKE_AMBIGUOUS)
    @patch("classification.services.extract_ngrams")
    def test_rule_category1(self, mock_extract_ngrams, mock_get_rules):

        mock_extract_ngrams.return_value = FAKE_NGRAMS_1

        status, classification, unresolved, _ = classify_rule(self.case)

        self.assertEqual(_, None)
        self.assertEqual(Case.Status.DONE, status)
        self.assertEqual(Classification.objects.count(), 1)
        self.assertCountEqual(classification.rules_applied.values_list("pk", flat=True), [self.rule1.pk, self.rule2.pk])
        self.assertEqual(classification.pk, 1)
        self.assertEqual(classification.predicted_category.pk, self.category1.pk)
        self.assertEqual(unresolved, [])

    @patch("classification.services.get_rules", return_value=FAKE_RULES)
    @patch("classification.services.AMBIGUOUS", FAKE_AMBIGUOUS)
    @patch("classification.services.extract_ngrams")
    def test_rule_more_information_needed(self, mock_extract_ngrams, mock_get_rules):

        mock_extract_ngrams.return_value = FAKE_NGRAMS_2

        status, classification, unresolved, _ = classify_rule(self.case)

        self.assertEqual(_, None)
        self.assertEqual(Case.Status.MORE_INFORMATION_NEEDED, status)
        self.assertEqual(Classification.objects.count(), 0)
        self.assertEqual(classification, None)
        self.assertEqual(unresolved, ["kw0"])

    @patch("classification.services.get_rules", return_value=FAKE_RULES)
    @patch("classification.services.AMBIGUOUS", FAKE_AMBIGUOUS)
    @patch("classification.services.extract_ngrams")
    def test_rule_not_supported_min_score(self, mock_extract_ngrams, mock_get_rules):

        mock_extract_ngrams.return_value = FAKE_NGRAMS_3

        status, classification, unresolved, failure_reason = classify_rule(self.case)

        self.assertEqual(failure_reason, Case.FailureReason.LOW_SCORE)
        self.assertEqual(Case.Status.NOT_SUPPORTED, status)
        self.assertEqual(Classification.objects.count(), 1)
        self.assertEqual(classification.predicted_category, None)
        self.assertEqual(unresolved, [])

    @patch("classification.services.get_rules", return_value=FAKE_RULES)
    @patch("classification.services.AMBIGUOUS", FAKE_AMBIGUOUS)
    @patch("classification.services.extract_ngrams")
    def test_rule_not_supported_small_diff(self, mock_extract_ngrams, mock_get_rules):

        mock_extract_ngrams.return_value = FAKE_NGRAMS_4

        status, classification, unresolved, failure_reason = classify_rule(self.case)

        self.assertEqual(failure_reason, Case.FailureReason.NO_CLEAR_WINNER)
        self.assertEqual(Case.Status.NOT_SUPPORTED, status)
        self.assertCountEqual(classification.rules_applied.values_list("pk", flat=True), [self.rule1.pk, self.rule2.pk])
        self.assertEqual(Classification.objects.count(), 1)
        self.assertEqual(classification.predicted_category, None)
        self.assertEqual(unresolved, [])
