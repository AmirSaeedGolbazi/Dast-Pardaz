import hmac
import json
import logging
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from accounts.models import User, normalize_iran_phone
from .models import TelegramUser

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def telegram_connect(request):
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)

    expected_secret = getattr(settings, 'TELEGRAM_BOT_WEBHOOK_SECRET', '') or ''
    secret = data.get('secret')
    if not expected_secret or not isinstance(secret, str) or not hmac.compare_digest(secret, expected_secret):
        logger.warning('Telegram connect: invalid or unconfigured secret')
        return JsonResponse({'ok': False, 'error': 'Unauthorized'}, status=403)

    raw_phone = data.get('phone_number')
    chat_id = data.get('chat_id')
    if not raw_phone or not chat_id:
        return JsonResponse({'ok': False, 'error': 'phone_number and chat_id required'}, status=400)

    phone = normalize_iran_phone(str(raw_phone))
    if len(phone) != 11 or not phone.startswith('09'):
        return JsonResponse({'ok': False, 'error': 'Invalid phone number'}, status=400)

    user = User.objects.filter(phone=phone).first() or User.objects.filter(username=phone).first()
    if not user:
        return JsonResponse({'ok': False, 'error': 'User not found'}, status=404)

    if not (user.is_artisan or user.is_buyer):
        return JsonResponse({'ok': False, 'error': 'Invalid role'}, status=400)

    chat_id_str = str(chat_id).strip()
    if not chat_id_str:
        return JsonResponse({'ok': False, 'error': 'Invalid chat_id'}, status=400)

    existing = TelegramUser.objects.filter(chat_id=chat_id_str).exclude(user=user).first()
    if existing:
        return JsonResponse({'ok': False, 'error': 'Chat already linked to another user'}, status=409)

    TelegramUser.objects.filter(user=user, is_active=True).exclude(chat_id=chat_id_str).update(is_active=False)

    tg_user, created = TelegramUser.objects.update_or_create(
        chat_id=chat_id_str,
        defaults={
            'user': user,
            'telegram_username': str(data.get('username') or '')[:100],
            'telegram_first_name': str(data.get('first_name') or '')[:100],
            'phone_shared': phone,
            'is_active': True,
        },
    )

    return JsonResponse({'ok': True, 'user_id': user.id, 'created': created})
