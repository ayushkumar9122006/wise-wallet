import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from openpyxl import load_workbook

from .base import ApiTest, CustomLabel, Decimal, Transaction


class TransactionApiTest(ApiTest):
    def data(self, **changes):
        return {'title': 'Lunch', 'type': 'EXPENSE', 'amount': '12.50', 'date': '2026-03-14', **changes}

    def test_create_edit_delete(self):
        category = self.category('Eating out')
        saved = self.post('/transactions/', self.data(category=category.pk, payment_method='CASH', notes='With Bo'))
        self.assertEqual((saved['amount'], saved['account'], saved['category_detail']['name']),
                         ('12.50', self.account.pk, 'Eating out'))
        self.assertEqual(self.get('/accounts/')[0]['balance'], '-12.50')
        self.patch(f'/transactions/{saved["id"]}/', {'amount': '10.00'})
        self.assertEqual(self.get('/accounts/')[0]['balance'], '-10.00')
        self.delete(f'/transactions/{saved["id"]}/')
        self.assertEqual(self.get('/accounts/')[0]['balance'], '0.00')

    def test_validation(self):
        income_only = self.category('Salary')
        for change, field in [
            ({'amount': '0'}, 'amount'), ({'amount': '-5'}, 'amount'), ({'amount': '1.999'}, 'amount'),
            ({'amount': 'NaN'}, 'amount'), ({'title': ''}, 'title'), ({'type': None}, 'type'), ({'type': 'GIFT'}, 'type'),
            ({'date': '14/03/2026'}, 'date'), ({'date': '9999-12-31'}, 'date'), ({'date': '0001-01-01'}, 'date'),
            ({'category': income_only.pk}, 'category'), ({'type': 'TRANSFER'}, 'transfer_account'),
            ({'type': 'TRANSFER', 'transfer_account': self.account.pk}, 'transfer_account'),
        ]:
            with self.subTest(change=change):
                self.assertIn(field, self.post('/transactions/', self.data(**change), 400)['errors'])

    def test_transfer(self):
        savings = self.make_account()
        self.post('/transactions/', self.data(type='TRANSFER', transfer_account=savings.pk, amount='40'))
        self.assertEqual({a['name']: a['balance'] for a in self.get('/accounts/')},
                         {'Main account': '-40.00', 'Savings': '40.00'})

    def test_changing_a_transfer_to_an_expense_clears_the_target(self):
        savings = self.make_account()
        saved = self.post('/transactions/', self.data(type='TRANSFER', transfer_account=savings.pk))
        self.assertIsNone(self.patch(f'/transactions/{saved["id"]}/', {'type': 'EXPENSE'})['transfer_account'])

    def test_database_enforces_the_rules_too(self):
        for fields in [{'value': -1}, {'value': 1, 'type': 'TRANSFER'},
                       {'value': 1, 'type': 'TRANSFER', 'transfer_account': self.account},
                       {'value': 1, 'transfer_account': self.make_account()}]:
            with self.subTest(fields=fields), self.assertRaises(IntegrityError), transaction.atomic():
                self.add(**fields)

    def test_probable_duplicates_are_questioned_not_refused(self):
        self.post('/transactions/', self.data())
        answer = self.post('/transactions/', self.data(title=' lunch '), 409)
        self.assertEqual((answer['code'], len(answer['duplicates'])), ('duplicate', 1))
        self.post('/transactions/?allow_duplicate=true', self.data())
        self.post('/transactions/', self.data(amount='12.51'))
        self.assertEqual(self.wallet.transactions.count(), 3)

    def test_filters(self):
        food = self.category('Food')
        lunch = self.category('Lunch', parent=food)
        savings = self.make_account()
        self.add(10, '2026-03-01', title='Rice', label=food)
        self.add(20, '2026-03-05', title='Sandwich', label=lunch, notes='airport')
        self.add(99, '2026-02-01', title='Shoes')
        self.add(5, '2026-03-06', type='TRANSFER', transfer_account=savings, title='Move')

        def titles(query):
            return [t['title'] for t in self.get(f'/transactions/?{query}')['results']]
        self.assertEqual(titles(''), ['Move', 'Sandwich', 'Rice', 'Shoes'])
        self.assertEqual(titles(f'category={food.pk}'), ['Sandwich', 'Rice'])
        self.assertEqual(titles('search=AIRPORT'), ['Sandwich'])
        self.assertEqual(titles('start=2026-03-01&end=2026-03-05'), ['Sandwich', 'Rice'])
        self.assertEqual(titles('min_amount=20&max_amount=98'), ['Sandwich'])
        self.assertEqual(titles(f'account={savings.pk}'), ['Move'])
        self.assertEqual(titles('type=EXPENSE&ordering=amount'), ['Rice', 'Sandwich', 'Shoes'])
        self.assertEqual(titles('uncategorised=true&type=EXPENSE'), ['Shoes'])
        self.get('/transactions/?start=yesterday', 400)

    def test_pages_do_not_repeat_or_lose_rows(self):
        for n in range(30):
            self.add(1, title=f't{n}')
        pages = [self.get(f'/transactions/?page={p}&page_size=10&ordering=amount')['results'] for p in (1, 2, 3)]
        self.assertEqual(len({t['id'] for page in pages for t in page}), 30)

    def test_list_does_not_query_per_row(self):
        for n in range(3):
            self.add(1, label=self.category(f'c{n}', parent=self.category('p')))
        with self.assertNumQueries(4):  # wallet (cached per user in production), count, rows
            self.get('/transactions/')
            before = len(self.get('/transactions/')['results'])
        self.assertEqual(before, 3)


class CategoryTest(ApiTest):
    def test_subcategories(self):
        food = self.post('/categories/', {'name': 'Food', 'color': '#ff0000', 'kind': 'EXPENSE'})
        lunch = self.post('/categories/', {'name': 'Lunch', 'color': '#ff0000', 'kind': 'EXPENSE', 'parent': food['id']})
        self.post('/categories/', {'name': 'Deep', 'color': '#ff0000', 'parent': lunch['id']}, 400)
        self.patch(f'/categories/{food["id"]}/', {'parent': lunch['id']}, 400)
        self.post('/categories/', {'name': 'food', 'color': '#ff0000'}, 400)
        self.post('/categories/', {'name': 'Bad', 'color': 'red;'}, 400)

    def test_deleting_keeps_transactions(self):
        saved = self.add(5, label='Food')
        self.delete(f'/categories/{saved.label_id}/')
        saved.refresh_from_db()
        self.assertIsNone(saved.label)


class AccountTest(ApiTest):
    def test_default_account_rules(self):
        self.delete(f'/accounts/{self.account.pk}/', 400)
        self.patch(f'/accounts/{self.account.pk}/', {'archived': True}, 400)
        cash = self.post('/accounts/', {'name': 'Cash', 'kind': 'CASH', 'opening_balance': '25', 'is_default': True})
        self.assertEqual(cash['balance'], '25.00')
        self.assertEqual(self.wallet.accounts.filter(is_default=True).get().name, 'Cash')

    def test_used_accounts_cannot_be_deleted(self):
        savings = self.make_account()
        self.add(5, account=savings)
        self.delete(f'/accounts/{savings.pk}/', 409)

    def test_correcting_a_balance(self):
        self.add(5)
        self.assertEqual(self.post(f'/accounts/{self.account.pk}/set-balance/', {'balance': '100'}, 200)['balance'], '100.00')


class CsvTest(ApiTest):
    def upload(self, text, status=200, **options):
        raw = text.encode() if isinstance(text, str) else text
        return self.post('/transactions/import/', {'file': SimpleUploadedFile('t.csv', raw), **options}, status,
                         format='multipart')

    def test_preview_saves_nothing(self):
        result = self.upload('date,description,amount\n2026-03-01,Rice,-10.00\nbad,Beans,-1\n2026-03-02,Pay,500\n')
        self.assertEqual((result['valid'], result['invalid'], result['created']), (2, 1, 0))
        self.assertEqual([r['type'] for r in result['rows']], ['EXPENSE', None, 'EARNING'])
        self.assertIn('not a date', result['rows'][1]['error'])
        self.assertEqual(Transaction.objects.count(), 0)

    def test_import_creates_categories_and_skips_duplicates(self):
        text = 'date,title,amount,category\n2026-03-01,Coffee,-3,Food > Drinks\n2026-03-01,Coffee,-3,Food > Drinks\n'
        self.add(3, '2026-03-01', title='Coffee')
        # Two in the file and one already saved: exactly one is a duplicate
        self.assertEqual(self.upload(text, dry_run=False)['created'], 1)
        self.assertEqual(self.upload(text, dry_run=False)['created'], 0)
        self.assertEqual(CustomLabel.objects.get(name='Drinks').parent.name, 'Food')

    def test_european_file(self):
        result = self.upload('Data;Description;Valor\n31/01/2026;"Café; bar";-1.234,56\n'.encode('cp1252'),
                             date_format='DMY', decimal_separator=',')
        self.assertEqual((result['rows'][0]['title'], result['rows'][0]['amount']), ('Café; bar', '1234.56'))

    def test_debit_and_credit_columns(self):
        rows = self.upload('date,payee,debit,credit\n2026-03-01,Shop,"1,200.50",\n2026-03-01,Work,,99\n')['rows']
        self.assertEqual([(r['type'], r['amount']) for r in rows], [('EXPENSE', '1200.50'), ('EARNING', '99')])

    def test_unusable_files(self):
        for text in ['', 'date,title\n2026-01-01,x', 'a,b,c\n1,2,3\n', b'\x00\x01\x02\n\x00']:
            with self.subTest(text=text):
                self.upload(text, 400)

    def test_odd_values_are_reported_per_row(self):
        for value in ['1' * 60, 'abc', '0', '1.234', '', '--']:
            with self.subTest(value=value):
                self.assertEqual(self.upload(f'date,title,amount\n2026-03-01,x,{value}\n')['invalid'], 1)

    def test_export_can_be_imported_again(self):
        other = self.make_user('bo@example.com')
        savings = self.make_account()
        self.add('1234.50', label='Food', title='=HYPERLINK("x")', notes='a "quoted", note', payment_method='CASH')
        self.add(20, type='EARNING', title='Gift', update_wallet=False)
        self.add(5, is_refund=True, title='Back')
        self.add(7, type='TRANSFER', transfer_account=savings, title='Move')
        content = self.get('/transactions/export/').content
        self.assertIn(b"'=HYPERLINK", content)  # Not a live formula in a spreadsheet

        self.make_account(wallet=other.get_wallet())
        self.client.force_authenticate(other)
        self.assertEqual(self.upload(content, dry_run=False)['created'], 4)

        def rows(wallet):
            return list(wallet.transactions.order_by('title').values_list(
                'title', 'value', 'type', 'date', 'is_refund', 'label__name', 'notes', 'payment_method', 'update_wallet',
                'transfer_account__name'))
        self.assertEqual(rows(other.wallet), rows(self.wallet))

    def test_excel_export_respects_filters(self):
        self.add(10, title='Rice')
        self.add(20, title='Shoes')
        book = load_workbook(io.BytesIO(self.get('/transactions/export/?file_format=xlsx&search=shoes').content))
        rows = list(book['Transactions'].values)
        self.assertEqual((len(rows), rows[1][1], rows[1][3]), (2, 'Shoes', 20))


class InvoiceParsingTest(ApiTest):
    def test_amounts(self):
        from transactions.invoices import parse_banco_do_brasil, parse_santander
        santander = parse_santander('Valor pago\nR$ 1.234,56\nData e hora da transação\n05/02/2026 - 10:00')
        self.assertEqual((santander['value'], santander['date'].isoformat()), (Decimal('1234.56'), '2026-02-05'))
        brasil = parse_banco_do_brasil('DATA: 05/02/2026\nVALOR: 89,90\n')
        self.assertEqual(brasil['value'], Decimal('89.90'))

    def test_unreadable_document(self):
        self.post('/transactions/import-invoices/', {'files': [SimpleUploadedFile('a.pdf', b'nope')],
                                                     'institution': 'Santander'}, 400, format='multipart')
