from io import BytesIO
from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from accounts.models import ArtisanProfile, User
from categories.models import ArtisanSpecialty, CraftCategory
from .forms import validate_image_file
from .models import Bid, Order


def _make_png(name='test.png'):
    buf = BytesIO()
    Image.new('RGB', (12, 12), color='blue').save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class OrdersLogicTests(TestCase):
    def setUp(self):
        self.cat_pottery = CraftCategory.objects.create(name='سفالگری', is_active=True)
        self.cat_carpet = CraftCategory.objects.create(name='فرش‌بافی', is_active=True)
        self.buyer = User.objects.create_user(username='09120000001', phone='09120000001', role=User.Role.BUYER)
        self.artisan_user = User.objects.create_user(username='09120000002', phone='09120000002', role=User.Role.ARTISAN)
        self.artisan = ArtisanProfile.objects.create(user=self.artisan_user)
        ArtisanSpecialty.objects.create(artisan=self.artisan, category=self.cat_pottery)

    def test_validate_image_rejects_spoofed_bytes_and_accepts_real_png(self):
        fake = SimpleUploadedFile('evil.jpg', b'not an image at all', content_type='image/jpeg')
        with self.assertRaises(ValidationError):
            validate_image_file(fake)
        real = _make_png()
        self.assertIs(validate_image_file(real), real)

    @patch('orders.views.run_in_background')
    @patch('orders.views.detect_category_from_image')
    def test_order_create_auto_detects_category_when_empty(self, mock_detect, mock_bg):
        mock_detect.return_value = self.cat_pottery
        self.client.force_login(self.buyer)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(reverse('orders:create'), {
                'title': 'کوزه سفالی',
                'description': 'دست‌ساز',
                'reference_image': _make_png('vase.png'),
            })
        self.assertEqual(resp.status_code, 302)
        order = Order.objects.get(title='کوزه سفالی')
        self.assertIn(self.cat_pottery, order.categories.all())
        mock_detect.assert_called_once()
        mock_bg.assert_called_once()

    def test_artisan_cannot_bid_on_closed_order(self):
        order = Order.objects.create(
            buyer=self.buyer,
            title='فرش قدیمی',
            reference_image=_make_png('o.png'),
            status=Order.Status.CANCELLED,
        )
        order.categories.add(self.cat_pottery)
        self.client.force_login(self.artisan_user)
        resp = self.client.post(reverse('orders:bid_create', args=[order.pk]), {
            'cost_price': 500000,
            'delivery_days': 7,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Bid.objects.filter(order=order, artisan=self.artisan).exists())

    def test_artisan_order_detail_restricted_by_specialty_and_status(self):
        other_order = Order.objects.create(
            buyer=self.buyer,
            title='فرش دستباف',
            reference_image=_make_png('carpet.png'),
            status=Order.Status.SUBMITTED,
        )
        other_order.categories.add(self.cat_carpet)
        closed_order = Order.objects.create(
            buyer=self.buyer,
            title='کوزه تمام‌شده',
            reference_image=_make_png('done.png'),
            status=Order.Status.COMPLETED,
        )
        closed_order.categories.add(self.cat_pottery)

        self.client.force_login(self.artisan_user)
        self.assertEqual(self.client.get(reverse('orders:artisan_order_detail', args=[other_order.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('orders:artisan_order_detail', args=[closed_order.pk])).status_code, 404)

        # After placing a bid, the artisan can still view their order even if closed.
        Bid.objects.create(order=closed_order, artisan=self.artisan, cost_price=300000, delivery_days=5)
        self.assertEqual(self.client.get(reverse('orders:artisan_order_detail', args=[closed_order.pk])).status_code, 200)
