import io
import os
from unittest import mock, skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFont

from receipts import ocr
from receipts.models import Receipt

from .base import ApiTest, date

TEXT = '''GREEN VALLEY MARKET
12 High Street  Tel 555-0199
Date: 12/03/2026  14:22
Whole milk 1L          2.49
2 x Bread              5.00
Coffee beans          11.90
SUBTOTAL              19.39
TAX 5%                 0.97
TOTAL                $20.36
CASH                  30.00
CHANGE                 9.64
'''


def picture(text='', kind='JPEG', size=(900, 700)):
    image = Image.new('RGB', size, 'white')
    font = ImageFont.load_default(size=30)
    ImageDraw.Draw(image).multiline_text((40, 30), text, fill='black', font=font, spacing=16)
    buffer = io.BytesIO()
    image.save(buffer, kind)
    return SimpleUploadedFile(f'r.{kind.lower()}', buffer.getvalue())


class ParseTest(ApiTest):
    TODAY = date(2026, 3, 15)

    def test_typical_receipt(self):
        data = ocr.parse(TEXT, self.TODAY)
        self.assertEqual((data['merchant'], data['date'], data['total']), ('GREEN VALLEY MARKET', '2026-03-12', '20.36'))
        self.assertEqual([i['amount'] for i in data['items']], ['2.49', '5.00', '11.90'])

    def test_dates(self):
        for text, expected, ambiguous in [
            ('25/02/2026', '2026-02-25', False), ('02/25/2026', '2026-02-25', False), ('2026-02-25', '2026-02-25', False),
            ('25.02.26', '2026-02-25', False), ('25 Feb 2026', '2026-02-25', False), ('Feb 25, 2026', '2026-02-25', False),
            ('03/02/2026', '2026-03-02', True), ('25/12/2030', None, False), ('99/99/2026', None, False)]:
            with self.subTest(text=text):
                found, unclear = ocr._date(text, self.TODAY)
                self.assertEqual((found.isoformat() if found else None, unclear), (expected, ambiguous))

    def test_amount_formats(self):
        for text, expected in [('TOTAL 1,234.50', '1234.50'), ('TOTAL 1.234,50', '1234.50'), ('TOTAL 12,00', '12.00')]:
            self.assertEqual(ocr.parse(text, self.TODAY)['total'], expected)

    def test_doubts_are_reported(self):
        data = ocr.parse('Corner shop\nThing 5.00\n', self.TODAY)
        self.assertEqual((data['total'], len(data['warnings'])), ('5.00', 2))
        self.assertIsNone(ocr.parse('', self.TODAY)['total'])


class ReceiptApiTest(ApiTest):
    def scan(self, upload, status=201):
        return self.post('/receipts/scan/', {'image': upload}, status, format='multipart')

    def entry(self, **changes):
        return {'title': 'Market', 'type': 'EXPENSE', 'amount': '20.36', 'date': '2026-03-12', **changes}

    @skipUnless(ocr.available(), 'Tesseract is not installed')
    def test_real_scan_creates_no_transaction_until_confirmed(self):
        receipt = self.scan(picture(TEXT))
        self.assertEqual((receipt['status'], receipt['extracted']['total'], receipt['extracted']['date']),
                         ('SCANNED', '20.36', '2026-03-12'))
        self.assertEqual(receipt['extracted']['category_id'], self.category('Groceries').pk)
        self.assertEqual(self.wallet.transactions.count(), 0)

        saved = self.post(f'/receipts/{receipt["id"]}/confirm/', self.entry(amount='20.00'))
        self.assertEqual((saved['amount'], self.wallet.transactions.count()), ('20.00', 1))
        self.post(f'/receipts/{receipt["id"]}/confirm/', self.entry(), 400)
        self.assertEqual(self.wallet.transactions.count(), 1)
        self.assertEqual(self.get('/transactions/')['results'][0]['receipt_count'], 1)

    def test_without_tesseract_details_are_typed_in(self):
        with mock.patch('receipts.ocr.available', return_value=False):
            receipt = self.scan(picture())
            self.assertFalse(self.get('/receipts/capabilities/')['ocr'])
        self.assertEqual(receipt['status'], 'UNREADABLE')
        self.assertIn('not installed', receipt['extracted']['warnings'][0])

    def test_uploads_are_checked_by_content(self):
        for upload in [SimpleUploadedFile('x.jpg', b'<script>alert(1)</script>', 'image/jpeg'),
                       SimpleUploadedFile('x.png', b'\x89PNG\r\n\x1a\nbroken'), picture(kind='GIF'),
                       SimpleUploadedFile('big.jpg', b'0' * (5 * 1024 * 1024 + 1))]:
            with self.subTest(name=upload.name):
                self.scan(upload, 400)
        self.assertEqual(Receipt.objects.count(), 0)

    def test_attach_view_and_delete(self):
        saved = self.add(5)
        receipt = self.post('/receipts/', {'image': picture(kind='PNG'), 'transaction': saved.pk}, format='multipart')
        response = self.get(f'/receipts/{receipt["id"]}/image/')
        self.assertEqual(response['Content-Type'], 'image/jpeg')
        self.assertEqual(Image.open(io.BytesIO(b''.join(response.streaming_content))).format, 'JPEG')
        path = Receipt.objects.get().image.path
        self.assertNotIn('r.png', path)
        with self.captureOnCommitCallbacks(execute=True):
            self.delete(f'/receipts/{receipt["id"]}/')
        self.assertFalse(os.path.exists(path))

    def test_category_is_learned_from_past_choices(self):
        from receipts.services import suggest_category
        self.assertEqual(suggest_category(self.wallet, 'City Pharmacy').name, 'Health')
        self.add(5, title='City pharmacy', label='Shopping')
        self.assertEqual(suggest_category(self.wallet, 'City Pharmacy').name, 'Shopping')
        self.assertIsNone(suggest_category(self.wallet, 'Zxqv'))
