from django.test import TestCase
from categories.forms import NewCategoryForm


class CategoryFormTests(TestCase):
    def test_new_category_created_inactive_for_moderation(self):
        form = NewCategoryForm(data={'name': 'قلم‌زنی مس', 'description': 'توضیح آزمایشی'})
        self.assertTrue(form.is_valid(), form.errors)
        cat = form.save()
        self.assertFalse(cat.is_active)
