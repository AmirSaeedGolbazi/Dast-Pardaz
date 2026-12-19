import html
import logging
from django.conf import settings
from telegram_bot.services import get_user_telegram_chat_id, send_telegram_message

logger = logging.getLogger(__name__)


def _send(user, text, notification_type):
    chat_id = get_user_telegram_chat_id(user)
    if not chat_id:
        logger.warning('User %s has no active telegram chat_id.', user.pk)
        return False
    try:
        return send_telegram_message(chat_id, text, notification_type=notification_type)
    except Exception as exc:
        logger.exception('Telegram notify failed: %s', exc)
        return False


def _link_suffix(prod):
    site_url = (getattr(settings, 'SITE_URL', '') or '').strip().rstrip('/')
    if site_url.startswith(('http://', 'https://')):
        return f"\n\n🔗 {site_url}/production/{prod.pk}/"
    return ''


def notify_artisan_deposit_paid(prod):
    safe_title = html.escape(prod.order.title or '')
    text = (
        f"💰 <b>بیعانه واریز شد — ساخت را شروع کن</b>\n\n"
        f"📌 {safe_title}\n"
        f"💵 بیعانه (۳۲٪): {prod.deposit_amount:,} تومان\n"
        f"⏱ مهلت ساخت: {prod.accepted_bid.delivery_days} روز\n\n"
        f"پس از پایان ساخت، در صفحه زیر دکمه «ارسال شد» را بزن."
    )
    return _send(prod.accepted_bid.artisan.user, text + _link_suffix(prod), 'deposit_paid')


def notify_buyer_shipped(prod):
    safe_title = html.escape(prod.order.title or '')
    text = (
        f"🚚 <b>سفارش شما ارسال شد</b>\n\n"
        f"📌 {safe_title}\n"
        f"💵 باقی‌مانده (۶۸٪): {prod.remaining_amount:,} تومان\n\n"
        f"لطفاً پس از بررسی، تسویه نهایی را انجام بده."
    )
    return _send(prod.order.buyer, text + _link_suffix(prod), 'shipped')


def notify_artisan_completed(prod):
    safe_title = html.escape(prod.order.title or '')
    text = (
        f"✅ <b>تسویه نهایی انجام شد</b>\n\n"
        f"📌 {safe_title}\n"
        f"💵 مبلغ باقی‌مانده: {prod.remaining_amount:,} تومان\n\n"
        f"سفارش تکمیل شد. مبلغ به حساب شما تسویه خواهد شد."
    )
    return _send(prod.accepted_bid.artisan.user, text + _link_suffix(prod), 'completed')


def notify_cancelled(prod, cancelled_by_user):
    buyer = prod.order.buyer
    artisan = prod.accepted_bid.artisan.user
    other = artisan if cancelled_by_user == buyer else buyer
    safe_title = html.escape(prod.order.title or '')

    if prod.deposit_paid and not prod.final_paid:
        money = f"💵 بیعانه ({prod.deposit_amount:,} تومان) به حساب طرف مقابل بازگردانده می‌شود."
    else:
        money = "💵 مبلغی پرداخت نشده بود."

    text = f"❌ <b>سفارش لغو شد</b>\n\n📌 {safe_title}\n{money}"
    return _send(other, text + _link_suffix(prod), 'cancelled')
