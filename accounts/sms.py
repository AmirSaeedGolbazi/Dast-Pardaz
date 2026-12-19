import logging
from django.conf import settings

logger = logging.getLogger(__name__)


def send_otp_sms(phone, code, purpose):
    messages_map = {
        'signup': f'کد ثبت‌نام شما: {code}',
        'login': f'کد ورود شما: {code}',
        'reset_password': f'کد بازیابی رمز عبور شما: {code}',
    }
    text = messages_map.get(purpose, f'کد شما: {code}')

    # تا زمانی که پنل پیامکی وصل نیست، کد را در ترمینال چاپ کن
    print("\n" + "=" * 50)
    print(f"📱 شماره: {phone}")
    print(f"📝 هدف: {purpose}")
    print(f"🔑 کد OTP: {code}")
    print("=" * 50 + "\n")
    logger.info("[DEV-OTP] phone=%s purpose=%s code=%s", phone, purpose, code)
    return True

    # Connect production SMS gateway here using environment configuration
    logger.warning('SMS gateway not configured in production for %s', phone)
    return False
