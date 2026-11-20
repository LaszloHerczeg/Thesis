from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, RequestFactory
from django.urls import reverse

from account.models import Language
from case.models import Case
from case.views import create_case
from classification.models import Classification

User = get_user_model()

FAKE_AMBIGUOUS = {
    "ambiguous_keyword": ["ambiguous keyword1", "ambiguous keyword2"],
}

# Create your tests here.
class CreateCaseViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='testuser', password='testpassword')
        cls.hungarian = Language.objects.create(name="Hungarian")
        cls.english = Language.objects.create(name="English")
        cls.german = Language.objects.create(name="German")

    def setUp(self):
        self.url = reverse("case:create_case")
        self.case_data = {
            "description": "test description longer than the minimum length, test description longer than the minimum length, test description longer than the minimum length, test description longer than the minimum length",
            "language": [self.hungarian.pk, self.english.pk, self.german.pk],
            "city": "Budapest",
            "format": "in_person",
            "hourly_rate": 60000,
            "mode": "rule"
        }


    @patch("case.views.process_case")
    def test_valid_case_rule(self, mock_process_case):
        """
        Tests that the create_case view creates exactly 1 Case object if the provided data is valid, and the user gets redirected to the correct url.
        Classification method is rule-based. status is DONE.
        """

        mock_process_case.return_value = (Case.Status.DONE, Classification(pk=1), [])
        self.client.force_login(self.user) # skips the authentication process

        response = self.client.post(self.url, {**self.case_data})

        case = Case.objects.get() #Raises either DoesNotExist or MultipleObjectsReturner error if it does not have exactly 1 Case objects

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("case:classification_result", kwargs={"case_pk": case.pk, "classification_pk": 1}), fetch_redirect_response=False)
        self.assertEqual(case.user, self.user)
        # clarify rule data is not stored in the session
        self.assertFalse("clarify_rule" in self.client.session)

    @patch("case.views.AMBIGUOUS", FAKE_AMBIGUOUS)
    @patch("case.views.process_case")
    def test_unresolved_case_rule(self, mock_process_case):
        """
        Tests that the create_case view exactly 1 Case object if classification needs more information and the user gets redirected to the correct url with data stored in the session.
        Classification method is rule-based. status is MORE_INFORMATION_NEEDED.
        """

        mock_process_case.return_value = (Case.Status.MORE_INFORMATION_NEEDED, None, ['ambiguous_keyword'])
        self.client.force_login(self.user) # skips the authentication process

        response = self.client.post(self.url, {**self.case_data})

        case = Case.objects.get() #Raises either DoesNotExist or MultipleObjectsReturner error if it does not have exactly 1 Case objects

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("case:clarify", kwargs={"case_pk": case.pk} ), fetch_redirect_response=False)
        self.assertEqual(case.user, self.user)
        self.assertEqual(self.client.session["clarify_rule"], {"case_pk": str(case.pk), "keywords": {"ambiguous_keyword": ["ambiguous keyword1", "ambiguous keyword2"]}})

    @patch("case.views.process_case")
    def test_not_supported_case_rule(self, mock_process_case):
        """
        Tests that the create_case view creates exactly 1 Case object if the category is not supported, and the user gets redirected to the correct url.
        Classification method is rule-based. status is NOT_SUPPORTED.
        """

        mock_process_case.return_value = (Case.Status.NOT_SUPPORTED, Classification(pk=1), [])
        self.client.force_login(self.user) # skips the authentication process

        response = self.client.post(self.url, {**self.case_data})

        case = Case.objects.get() #Raises either DoesNotExist or MultipleObjectsReturner error if it does not have exactly 1 Case objects

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("case:classification_not_supported", kwargs={"case_pk": case.pk}), fetch_redirect_response=False)
        self.assertEqual(case.user, self.user)
        # clarify rule data is not stored in the session
        self.assertFalse("clarify_rule" in self.client.session)

    @patch("case.views.process_case")
    def test_failed_case_rule(self, mock_process_case):
        """
        Tests that the create_case view creates exactly 1 Case object if the classification failed, and the user gets redirected to the correct url.
        Classification method is rule-based. status is FAILED.
        """

        mock_process_case.return_value = (Case.Status.FAILED, None, [])
        self.client.force_login(self.user) # skips the authentication process

        response = self.client.post(self.url, {**self.case_data})

        case = Case.objects.get() #Raises either DoesNotExist or MultipleObjectsReturner error if it does not have exactly 1 Case objects

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("case:classification_fail", kwargs={"case_pk": case.pk}), fetch_redirect_response=False)
        self.assertEqual(case.user, self.user)
        # clarify rule data is not stored in the session
        self.assertFalse("clarify_rule" in self.client.session)








