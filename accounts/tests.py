from django.test import TestCase
from django.urls import reverse
from .models import User, OTPCode, normalize_iran_phone


class AccountsSecurityTests(TestCase):
    def test_normalize_iran_phone(self):
        self.assertEqual(normalize_iran_phone('+989123456789'), '09123456789')
        self.assertEqual(normalize_iran_phone('989123456789'), '09123456789')
        self.assertEqual(normalize_iran_phone('09123456789'), '09123456789')

    def test_otp_rate_limit_and_max_attempts(self):
        phone = '09120001122'
        otp = OTPCode.generate(phone, OTPCode.Purpose.LOGIN)
        allowed, wait = OTPCode.can_request_new(phone, OTPCode.Purpose.LOGIN)
        self.assertFalse(allowed)
        self.assertGreater(wait, 0)

        for _ in range(OTPCode.MAX_ATTEMPTS):
            self.assertFalse(OTPCode.verify(phone, '000000', OTPCode.Purpose.LOGIN))
        # After max failed attempts, even the real code should be rejected
        self.assertFalse(OTPCode.verify(phone, otp.code, OTPCode.Purpose.LOGIN))

    def test_logout_requires_post(self):
        user = User.objects.create_user(username='09123334455', phone='09123334455', password='StrongPassword123!')
        self.client.force_login(user)
        resp = self.client.get(reverse('accounts:logout'))
        self.assertEqual(resp.status_code, 405)

    def test_otp_str_does_not_expose_code(self):
        otp = OTPCode.generate('09129998877', OTPCode.Purpose.LOGIN)
        self.assertNotIn(otp.code, str(otp))

    def test_profile_is_required_checks_any_buyer_order(self):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        from .models import ArtisanProfile
        from orders.models import Bid, Order

        def _make_img(name):
            buf = BytesIO()
            Image.new('RGB', (10, 10), color='red').save(buf, format='PNG')
            return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')

        buyer = User.objects.create_user(username='09121112233', phone='09121112233', role=User.Role.BUYER)
        artisan_user = User.objects.create_user(username='09124445566', phone='09124445566', role=User.Role.ARTISAN)
        artisan = ArtisanProfile.objects.create(user=artisan_user)

        Order.objects.create(buyer=buyer, title='First', reference_image=_make_img('1.png'))
        second = Order.objects.create(buyer=buyer, title='Second', reference_image=_make_img('2.png'))
        self.assertFalse(buyer.profile_is_required)

        Bid.objects.create(order=second, artisan=artisan, cost_price=100000, delivery_days=5, status=Bid.Status.ACCEPTED)
        self.assertTrue(buyer.profile_is_required)
