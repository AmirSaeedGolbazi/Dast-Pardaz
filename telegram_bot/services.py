import html
import logging
import threading
import requests
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone
from .models import TelegramNotification, TelegramUser

logger = logging.getLogger(__name__)


def get_user_telegram_chat_id(user):
    account = getattr(user, 'telegram_account', None)
    if account and getattr(account, 'is_active', True):
        return getattr(account, 'chat_id', None)
    return None


def run_in_background(func, *args, **kwargs):
    """اجرای غیرمسدودکننده اعلان‌ها در یک thread پس‌زمینه پس از commit دیتابیس."""
    def _runner():
        close_old_connections()
        try:
            func(*args, **kwargs)
        except Exception as exc:
            logger.exception('Background task %s failed: %s', getattr(func, '__name__', func), exc)
        finally:
            close_old_connections()

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    return thread


def _post_telegram(method: str, payload: dict, timeout: int = 10, notification_type: str = 'generic', log_text: str = ''):
    bot_token = getattr(settings, 'TELEGRAM_BOT_TOKEN', '') or ''
    if not bot_token:
        logger.warning('TELEGRAM_BOT_TOKEN is not configured; skipping Telegram notification (%s).', notification_type)
        return False

    chat_id = str(payload.get('chat_id', ''))
    tg_user = TelegramUser.objects.filter(chat_id=chat_id, is_active=True).first()
    notif = TelegramNotification.objects.create(
        telegram_user=tg_user,
        chat_id=chat_id,
        message_type=notification_type,
        text=(log_text or '')[:500],
    )

    try:
        response = requests.post(
            f'https://api.telegram.org/bot{bot_token}/{method}',
            json=payload,
            timeout=timeout,
        )
        data = response.json()
        if response.ok and data.get('ok'):
            notif.status = TelegramNotification.Status.SENT
            notif.sent_at = timezone.now()
            notif.save(update_fields=['status', 'sent_at'])
            return True

        notif.status = TelegramNotification.Status.FAILED
        notif.error = str(data)[:1000]
        notif.save(update_fields=['status', 'error'])
        logger.error('Telegram %s failed: %s', method, data)
        return False
    except requests.RequestException as exc:
        notif.status = TelegramNotification.Status.FAILED
        notif.error = str(exc)[:1000]
        notif.save(update_fields=['status', 'error'])
        logger.exception('Telegram %s request error: %s', method, exc)
        return False


def send_telegram_message(chat_id, text, reply_markup=None, notification_type='generic'):
    payload = {
        'chat_id': chat_id,
        'text': text,
        'parse_mode': 'HTML',
    }
    if reply_markup:
        payload['reply_markup'] = reply_markup
    return _post_telegram('sendMessage', payload, timeout=10, notification_type=notification_type, log_text=text)


def send_telegram_photo(chat_id, photo_url, caption, reply_markup=None, notification_type='generic'):
    payload = {
        'chat_id': chat_id,
        'photo': photo_url,
        'caption': caption,
        'parse_mode': 'HTML',
    }
    if reply_markup:
        payload['reply_markup'] = reply_markup
    return _post_telegram('sendPhoto', payload, timeout=15, notification_type=notification_type, log_text=caption)


def notify_artisans_new_order(order):
    from categories.models import ArtisanSpecialty

    category_ids = list(order.categories.values_list('id', flat=True))
    if not category_ids:
        return

    artisan_user_ids = list(
        ArtisanSpecialty.objects.filter(category_id__in=category_ids)
        .values_list('artisan__user_id', flat=True)
        .distinct()
    )
    if not artisan_user_ids:
        return

    telegram_users = list(
        TelegramUser.objects.filter(user_id__in=artisan_user_ids, is_active=True).select_related('user')
    )
    if not telegram_users:
        return

    site_url = (getattr(settings, 'SITE_URL', '') or '').rstrip('/')
    order_url = f"{site_url}/orders/available/{order.pk}/"
    safe_title = html.escape(order.title or '')

    caption = f"🔔 <b>سفارش جدید</b>\n\n📌 {safe_title}\n"
    if order.buyer_budget_max:
        caption += f"💰 بودجه خریدار: تا {int(order.buyer_budget_max):,} تومان\n"
    if order.deadline:
        caption += f"⏰ مهلت: {order.deadline}\n"

    reply_markup = None
    if site_url.startswith(('http://', 'https://')):
        reply_markup = {'inline_keyboard': [[{'text': '🔗 مشاهده و ثبت پیشنهاد', 'url': order_url}]]}

    for tg_user in telegram_users:
        if order.reference_image and site_url.startswith(('http://', 'https://')):
            image_url = f"{site_url}{order.reference_image.url}"
            send_telegram_photo(
                tg_user.chat_id,
                image_url,
                caption,
                reply_markup=reply_markup,
                notification_type='new_order',
            )
        else:
            send_telegram_message(
                tg_user.chat_id,
                caption,
                reply_markup=reply_markup,
                notification_type='new_order',
            )


def notify_artisan_bid_accepted(bid):
    user = bid.artisan.user
    chat_id = get_user_telegram_chat_id(user)
    if not chat_id:
        return False

    safe_title = html.escape(bid.order.title or '')
    text = (
        f"🎉 <b>پیشنهاد شما تأیید شد!</b>\n\n"
        f"📌 {safe_title}\n"
        f"💰 قیمت: {int(bid.cost_price):,} تومان\n"
        f"⏱ تحویل: {bid.delivery_days} روز\n\n"
        f"⏳ منتظر پرداخت بیعانه توسط خریدار هستیم. "
        f"به‌محض واریز، پیام «شروع ساخت» را دریافت می‌کنید."
    )

    site_url = (getattr(settings, 'SITE_URL', '') or '').rstrip('/')
    prod = getattr(bid, 'bid_production', None)
    reply_markup = None
    if prod and site_url.startswith(('http://', 'https://')):
        reply_markup = {
            'inline_keyboard': [[{'text': '📦 پنل تولید', 'url': f"{site_url}/production/{prod.pk}/"}]]
        }

    return send_telegram_message(chat_id, text, reply_markup=reply_markup, notification_type='bid_accepted')
