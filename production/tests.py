from io import BytesIO
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from accounts.models import ArtisanProfile, User
from orders.models import Bid, Order
from telegram_bot.models import TelegramUser
from .models import ProductionOrder
from . import services


def _make_png(name='p.png'):
    buf = BytesIO()
    Image.new('RGB', (10, 10), color='black').save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class ProductionServicesTests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(username='09120000021', phone='09120000021', role=User.Role.BUYER)
        self.artisan_user = User.objects.create_user(username='09120000022', phone='09120000022', role=User.Role.ARTISAN)
        self.artisan = ArtisanProfile.objects.create(user=self.artisan_user)
        TelegramUser.objects.create(user=self.artisan_user, chat_id='12345', is_active=True)
        order = Order.objects.create(
            buyer=self.buyer,
            title='سفارش <b>خطرناک</b> & تست',
            reference_image=_make_png(),
        )
        bid = Bid.objects.create(order=order, artisan=self.artisan, cost_price=1_000_000, delivery_days=5, status=Bid.Status.ACCEPTED)
        self.prod = ProductionOrder.objects.create(order=order, accepted_bid=bid)

    @override_settings(SITE_URL='')
    @patch('production.services.send_telegram_message')
    def test_telegram_notification_escapes_html_and_skips_empty_site_url(self, mock_send):
        mock_send.return_value = True
        self.assertTrue(services.notify_artisan_deposit_paid(self.prod))
        sent_text = mock_send.call_args.args[1]
        self.assertIn('&lt;b&gt;خطرناک&lt;/b&gt; &amp; تست', sent_text)
        self.assertNotIn('<b>خطرناک</b>', sent_text)
        self.assertNotIn('🔗', sent_text)
