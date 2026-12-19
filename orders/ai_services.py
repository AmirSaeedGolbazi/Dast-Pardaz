import logging
from django.conf import settings
from PIL import Image
from categories.models import CraftCategory

logger = logging.getLogger(__name__)


def detect_category_from_image(image_file):
    api_key = getattr(settings, 'GEMINI_API_KEY', '') or ''
    if not api_key:
        logger.warning('GEMINI_API_KEY is not configured.')
        return None

    try:
        import google.generativeai as genai
    except ImportError:
        logger.warning('google-generativeai package is not installed.')
        return None

    opened_here = False
    try:
        genai.configure(api_key=api_key)
        categories_qs = CraftCategory.objects.filter(is_active=True)
        categories = list(categories_qs.values_list('name', flat=True))
        if not categories:
            return None

        hints_text = '\n'.join(
            f"- {cat.name}: {cat.ai_hint}" if cat.ai_hint else f"- {cat.name}"
            for cat in categories_qs
        )

        if getattr(image_file, 'closed', False) and hasattr(image_file, 'open'):
            image_file.open('rb')
            opened_here = True
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
        image = Image.open(image_file)
        image.verify()
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
        image = Image.open(image_file)
        image.load()

        model_name = getattr(settings, 'GEMINI_MODEL', 'gemini-1.5-flash') or 'gemini-1.5-flash'
        model = genai.GenerativeModel(model_name)
        prompt = f"""
تو یک دستیار هوشمند برای تشخیص دسته‌بندی صنایع دستی هستی.
لیست دسته‌بندی‌های مجاز:
{hints_text}

تصویر را بررسی کن و فقط نام دقیق یکی از دسته‌بندی‌های بالا را برگردان.
اگر هیچ‌کدام مناسب نیست، دقیقاً بنویس: NONE
"""
        response = model.generate_content([prompt, image])
        result = (getattr(response, 'text', '') or '').strip().replace('"', '')

        if not result or result == 'NONE':
            return None

        for cat_name in categories:
            if cat_name == result or cat_name in result:
                return CraftCategory.objects.filter(name=cat_name, is_active=True).first()

        return None
    except Exception:
        logger.exception('Error during AI category detection')
        return None
    finally:
        if opened_here and hasattr(image_file, 'close'):
            image_file.close()
