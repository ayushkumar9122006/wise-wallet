import io
import re
from collections import Counter

from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from rest_framework.exceptions import ValidationError

from core.periods import user_today

from . import ocr
from .models import Receipt

MAX_PIXELS = 40_000_000
MAX_SIDE = 2400
FORMATS = ('JPEG', 'PNG', 'WEBP')

# Used only when the merchant is new. Values are tried against the user's own category names.
KEYWORDS = {
    r'market|grocer|supermarket|foods?\b|mart\b': ('groceries', 'food'),
    r'restaurant|cafe|coffee|pizza|burger|bistro|diner|kitchen|bakery|\bbar\b': ('eating out', 'restaurants', 'food'),
    r'pharmacy|chemist|clinic|hospital|dental': ('health',),
    r'fuel|petrol|gas station|taxi|uber|parking|railway|metro': ('transport',),
    r'cinema|theatre|theater|games?\b': ('entertainment',),
    r'book|stationer|school|university': ('education',),
}


def load_image(file) -> Image.Image:
    """
    Decodes the upload, whatever its name or declared type says. The result is
    re-encoded when saved, which discards location metadata and anything hidden in the file.
    """
    try:
        image = Image.open(file, formats=FORMATS)
        if image.width * image.height > MAX_PIXELS:
            raise ValidationError({'image': 'The image is too large. Use one under 40 megapixels.'})
        return ImageOps.exif_transpose(image).convert('RGB')
    except ValidationError:
        raise
    except Exception:  # Pillow raises many types on damaged files
        raise ValidationError({'image': 'Upload a JPEG, PNG or WebP image.'}) from None


def store(wallet, image: Image.Image, name: str, **fields) -> Receipt:
    image = image.copy()
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    buffer = io.BytesIO()
    image.save(buffer, 'JPEG', quality=85, optimize=True)
    receipt = Receipt(wallet=wallet, original_name=name[:120], **fields)
    receipt.image.save('receipt.jpg', ContentFile(buffer.getvalue()), save=False)
    receipt.save()
    return receipt


def scan(user, image: Image.Image, name: str) -> Receipt:
    """Stores the image with what could be read from it. Creates no transaction."""
    try:
        text = ocr.read_text(image)
        extracted = ocr.parse(text, user_today(user))
        readable = bool(extracted['total'] or extracted['merchant'])
    except ocr.OcrUnavailable:
        extracted = {'warnings': ['Text recognition is not installed on the server. Fill in the details yourself.']}
        readable = False
    wallet = user.get_wallet()
    if readable:
        category = suggest_category(wallet, extracted['merchant'])
        extracted['category_id'] = category.pk if category else None
    return store(wallet, image, name, extracted=extracted,
                 status=Receipt.Status.SCANNED if readable else Receipt.Status.UNREADABLE)


def suggest_category(wallet, merchant: str):
    """What the user chose for this merchant before, or else a guess from its name."""
    if not merchant:
        return None
    words = [w for w in re.findall(r'\w+', merchant) if len(w) > 2]
    if words:
        past = wallet.transactions.expenses().filter(title__icontains=words[0], label__isnull=False)
        used = Counter(past.values_list('label', flat=True)[:50])
        if used:
            return wallet.labels.get(pk=used.most_common(1)[0][0])
    for pattern, names in KEYWORDS.items():
        if re.search(pattern, merchant, re.I):
            for name in names:
                found = wallet.labels.filter(name__iexact=name, archived=False).exclude(kind='EARNING').first()
                if found:
                    return found
    return None
