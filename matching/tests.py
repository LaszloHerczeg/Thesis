from django.contrib.auth import get_user_model
from django.test import TestCase

from account.models import Language, Lawyer
from case.models import Case, Category
from classification.models import Classification
from matching.models import Recommendation
from matching.services import matching

# Create your tests here.

User = get_user_model()

class ClassifyMatchingTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='testuser', password='testpassword')
        cls.case1 = Case.objects.create(user=cls.user, description='test case1')
        cls.case2 = Case.objects.create(user=cls.user, description='test case2')
        cls.category1 = Category.objects.create(pk=1, name='category1')
        cls.category2 = Category.objects.create(pk=2, name='category2')

        cls.hungarian = Language.objects.create(pk=1, name='hungarian')
        cls.english = Language.objects.create(pk=2, name='english')

        cls.classification1 = Classification.objects.create(case=cls.case1, predicted_category=cls.category1)
        cls.classification2 = Classification.objects.create(case=cls.case2, predicted_category=cls.category2, is_matching_made=True)

        cls.user1 = User.objects.create_user(username='lawyer1', password='', last_name='A')
        cls.lawyer1 = Lawyer.objects.create(user=cls.user1, city="Budapest", price=60000, is_in_person=True)
        cls.lawyer1.language.set([cls.hungarian])
        cls.lawyer1.specialty.set([cls.category1])

        cls.user2 = User.objects.create_user(username='lawyer2', password='',last_name='B')
        cls.lawyer2 = Lawyer.objects.create(user=cls.user2, city="Szeged", price=1000000, is_in_person=True)
        cls.lawyer2.language.set([cls.english])
        cls.lawyer2.specialty.set([cls.category1])

        cls.user3 = User.objects.create_user(username='lawyer3', password='')
        cls.lawyer3 = Lawyer.objects.create(user=cls.user3, city='Budapest', price=10, is_in_person=True)
        cls.lawyer3.language.set([cls.hungarian, cls.english])
        cls.lawyer3.specialty.set([cls.category2])


        cls.recommendation = Recommendation.objects.create(case=cls.case2, classification=cls.classification2, lawyer=cls.lawyer3, rank=1)

    def test_matching_no_filter(self):
        """
        The order is based on (price, pk) with no filter.
        :return:
        """
        recommendation_pk_list = matching(self.case1, self.classification1)

        recommendation1 = Recommendation.objects.get(pk=recommendation_pk_list[0])
        recommendation2 = Recommendation.objects.get(pk=recommendation_pk_list[1])

        self.assertEqual(len(recommendation_pk_list), 2)
        # first one is cheaper than the second

        self.assertTrue(recommendation1.lawyer.price < recommendation2.lawyer.price)
        self.assertEqual(Recommendation.objects.count(), 3)


    def test_matching_no_filter_same_price(self):
        """
        Recommendations are ordered based on pk when the only filter is price and the prices of the lawyers are equal.
        :return:
        """
        self.lawyer2.price = 60000
        self.lawyer2.save(update_fields=['price'])

        recommendation_pk_list = matching(self.case1, self.classification1)

        recommendation1 = Recommendation.objects.get(pk=recommendation_pk_list[0])
        recommendation2 = Recommendation.objects.get(pk=recommendation_pk_list[1])

        self.assertEqual(len(recommendation_pk_list), 2)
        # same price
        self.assertEqual(recommendation1.lawyer.price, recommendation2.lawyer.price)
        # secondary order is by last name
        self.assertEqual(recommendation1.lawyer, self.lawyer1)
        self.assertEqual(Recommendation.objects.count(), 3)

    def test_matching_no_match_city(self):
        self.case1.city = 'Kecskemét'
        self.case1.save(update_fields=['city'])
        recommendation_pk_list = matching(self.case1, self.classification1)

        self.assertEqual(len(recommendation_pk_list), 0)
        self.assertEqual(Recommendation.objects.count(), 1)

    def test_matching_matching_made(self):
        recommendation_pk_list = matching(self.case2, self.classification2)

        recommendation = Recommendation.objects.get(pk=recommendation_pk_list[0])

        self.assertEqual(len(recommendation_pk_list), 1)
        self.assertEqual(recommendation.lawyer, self.lawyer3)
        self.assertEqual(Recommendation.objects.count(), 1)

    def test_matching_filtered_by_price(self):
        self.case1.hourly_rate = 60000
        self.case1.save(update_fields=['hourly_rate'])

        recommendation_pk_list = matching(self.case1, self.classification1)

        recommendation = Recommendation.objects.get(pk=recommendation_pk_list[0])

        self.assertEqual(len(recommendation_pk_list), 2)
        self.assertEqual(recommendation.lawyer, self.lawyer1)
        self.assertEqual(Recommendation.objects.count(), 3)

    def test_matching_filtered_by_language(self):
        self.case1.language.set([self.hungarian])

        recommendation_pk_list = matching(self.case1, self.classification1)

        recommendation = Recommendation.objects.get(pk=recommendation_pk_list[0])


        self.assertEqual(len(recommendation_pk_list), 2)
        self.assertEqual(Recommendation.objects.count(), 3)
        self.assertEqual(recommendation.lawyer, self.lawyer1)


