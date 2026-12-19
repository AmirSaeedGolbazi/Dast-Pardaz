from io import BytesIO
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from accounts.models import ArtisanProfile, User
from orders.models import Bid, Order


def _make_png(name='b.png'):
    buf = BytesIO()
    Image.new('RGB', (10, 10), color='green').save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class BrokerPanelTests(TestCase):
    def setUp(self):
        self.broker = User.objects.create_user(username='broker1', phone='09120000010', role=User.Role.BROKER)
        self.buyer = User.objects.create_user(username='09120000011', phone='09120000011', role=User.Role.BUYER)
        self.a1_user = User.objects.create_user(username='09120000012', phone='09120000012', role=User.Role.ARTISAN)
        self.a2_user = User.objects.create_user(username='09120000013', phone='09120000013', role=User.Role.ARTISAN)
        self.a1 = ArtisanProfile.objects.create(user=self.a1_user)
        self.a2 = ArtisanProfile.objects.create(user=self.a2_user)
        self.order = Order.objects.create(buyer=self.buyer, title='سفارش تست', reference_image=_make_png())

    def test_value_score_prefers_faster_bid_at_same_price(self):
        fast = Bid.objects.create(order=self.order, artisan=self.a1, cost_price=1_000_000, delivery_days=2)
        slow = Bid.objects.create(order=self.order, artisan=self.a2, cost_price=1_000_000, delivery_days=10)
        self.client.force_login(self.broker)
        resp = self.client.get(reverse('broker_panel:order_detail', args=[self.order.pk]) + '?sort=value')
        self.assertEqual(resp.status_code, 200)
        bids = list(resp.context['bids'])
        self.assertEqual(bids[0], fast)
        self.assertEqual(bids[1], slow)
        self.assertEqual(resp.context['best_value_bid'], fast)

    def test_accept_bid_rejects_rejected_bid_and_cancelled_order(self):
        rejected = Bid.objects.create(
            order=self.order, artisan=self.a1, cost_price=500000, delivery_days=3, status=Bid.Status.REJECTED
        )
        self.client.force_login(self.broker)
        self.client.post(reverse('broker_panel:accept_bid', args=[rejected.pk]))
        rejected.refresh_from_db()
        self.assertEqual(rejected.status, Bid.Status.REJECTED)

        pending = Bid.objects.create(
            order=self.order, artisan=self.a2, cost_price=600000, delivery_days=4, status=Bid.Status.PENDING
        )
        self.order.status = Order.Status.CANCELLED
        self.order.save(update_fields=['status'])
        self.client.post(reverse('broker_panel:accept_bid', args=[pending.pk]))
        pending.refresh_from_db()
        self.assertEqual(pending.status, Bid.Status.PENDING)
