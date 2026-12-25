from recurring.services import next_on_or_after, occurrences_between, post_due, upcoming

from .base import ApiTest, at, date


class RecurringTest(ApiTest):
    def schedule(self, **changes):
        data = {'title': 'Rent', 'type': 'EXPENSE', 'amount': '500', 'frequency': 'MONTHLY',
                'start_date': '2026-03-20', **changes}
        pk = self.post('/recurring/', data)['id']
        return self.wallet.recurring.get(pk=pk)

    def test_the_31st_survives_short_months(self):
        schedule = self.schedule(start_date='2026-01-31')
        self.assertEqual(occurrences_between(schedule, date(2026, 1, 1), date(2026, 5, 31)), [
            date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30), date(2026, 5, 31)])

    def test_leap_day(self):
        schedule = self.schedule(start_date='2024-02-29', frequency='YEARLY')
        self.assertEqual(next_on_or_after(schedule, date(2026, 1, 1)), date(2026, 2, 28))
        self.assertEqual(next_on_or_after(schedule, date(2028, 1, 1)), date(2028, 2, 29))

    def test_every_frequency_agrees_with_counting_one_by_one(self):
        for frequency in ('DAILY', 'WEEKLY', 'MONTHLY', 'QUARTERLY', 'YEARLY'):
            for interval in (1, 3):
                schedule = self.schedule(start_date='2020-01-31', frequency=frequency, interval=interval, title=frequency)
                dates = occurrences_between(schedule, date(2020, 1, 1), date(2026, 12, 31))
                day = date(2024, 2, 1)
                with self.subTest(frequency=frequency, interval=interval):
                    self.assertEqual(next_on_or_after(schedule, day), next(d for d in dates if d >= day))

    def test_posting_is_idempotent_and_catches_up(self):
        schedule = self.schedule(frequency='WEEKLY', start_date='2026-03-16')
        with at('2026-03-31 12:00'):
            self.assertEqual(self.post('/sync/', status=200)['posted'], 3)
            self.assertEqual(self.post('/sync/', status=200)['posted'], 0)
        self.assertEqual(self.wallet.transactions.count(), 3)
        # Even if the bookkeeping is lost, the same date is not created twice
        schedule.refresh_from_db()
        self.assertEqual(schedule.next_date, date(2026, 4, 6))
        schedule.next_date = date(2026, 3, 16)
        schedule.save()
        self.assertEqual(post_due(self.wallet, date(2026, 3, 31)), 0)
        self.assertEqual(self.wallet.transactions.count(), 3)

    def test_starting_in_the_past_does_not_flood_the_ledger(self):
        self.schedule(start_date='2020-01-15')
        self.assertEqual(post_due(self.wallet, date(2026, 3, 15)), 1)

    def test_end_date(self):
        schedule = self.schedule(end_date='2026-04-30')
        post_due(self.wallet, date(2026, 12, 1))
        schedule.refresh_from_db()
        self.assertEqual((schedule.occurrences.count(), schedule.next_date), (2, None))

    def test_pause_skips_and_resume_continues_from_today(self):
        schedule = self.schedule(frequency='DAILY', start_date='2026-03-15')
        self.post(f'/recurring/{schedule.pk}/pause/', status=200)
        self.assertEqual(post_due(self.wallet, date(2026, 3, 20)), 0)
        with at('2026-03-20 12:00'):
            self.assertEqual(self.post(f'/recurring/{schedule.pk}/resume/', status=200)['next_date'], '2026-03-20')
        self.assertEqual(post_due(self.wallet, date(2026, 3, 20)), 1)

    def test_editing_after_posting_does_not_offer_today_again(self):
        schedule = self.schedule(start_date='2026-03-15')
        post_due(self.wallet, date(2026, 3, 15))
        self.assertEqual(self.patch(f'/recurring/{schedule.pk}/', {'title': 'Flat'})['next_date'], '2026-04-15')

    def test_deleting_keeps_history(self):
        schedule = self.schedule(start_date='2026-03-15')
        post_due(self.wallet, date(2026, 3, 15))
        self.delete(f'/recurring/{schedule.pk}/')
        self.assertIsNone(self.wallet.transactions.get().recurring)

    def test_days_follow_the_users_timezone(self):
        self.user.timezone = 'Asia/Tokyo'
        self.user.save()
        self.schedule(start_date='2026-03-21', frequency='DAILY')
        with at('2026-03-20 14:00'):
            self.assertEqual(self.post('/sync/', status=200)['posted'], 0)
        with at('2026-03-20 16:00'):  # Already the 21st in Tokyo
            self.assertEqual(self.post('/sync/', status=200)['posted'], 1)

    def test_upcoming_and_commitments(self):
        self.schedule(frequency='WEEKLY', amount='12')
        self.schedule(frequency='YEARLY', amount='120', title='Insurance', start_date='2026-12-01')
        data = self.get('/recurring/upcoming/?days=10')
        self.assertEqual([i['days_left'] for i in data['items']], [5])
        self.assertEqual(data['monthly_expense'], '62.00')
        self.assertEqual(len(upcoming(self.wallet, date(2026, 3, 15), 30)), 4)

    def test_validation(self):
        for change in [{'end_date': '2026-01-01'}, {'amount': '0'}, {'interval': 0}, {'frequency': 'HOURLY'},
                       {'type': 'TRANSFER'}, {'start_date': '9999-12-31'}]:
            with self.subTest(change=change):
                self.post('/recurring/', {'title': 'x', 'type': 'EXPENSE', 'amount': '5', 'frequency': 'MONTHLY',
                                          'start_date': '2026-03-20', **change}, 400)

    def test_far_past_daily_schedule_is_fast(self):
        schedule = self.schedule(frequency='DAILY', start_date='1970-01-01')
        self.assertEqual(next_on_or_after(schedule, date(2026, 3, 15)), date(2026, 3, 15))
