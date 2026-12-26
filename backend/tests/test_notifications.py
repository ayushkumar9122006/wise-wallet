from django.core import mail
from django.core.management import call_command

from notifications.models import Notification

from .base import ApiTest, at


class NotificationTest(ApiTest):
    def sync(self):
        self.post('/sync/', status=200)
        return list(self.user.notifications.order_by('id').values_list('title', flat=True))

    def test_budget_alerts_come_once_per_level(self):
        self.post('/budgets/', {'name': 'Food', 'amount': '100', 'period': 'MONTHLY', 'start_date': '2026-03-01'})
        self.add(60)
        self.assertEqual(self.sync(), [])
        self.add(12)
        self.assertEqual(self.sync(), ['Food: 72% used'])
        self.assertEqual(len(self.sync()), 1)
        big = self.add(40)
        self.assertEqual(self.sync(), ['Food: 72% used', 'Food is over budget'])
        big.delete()
        self.add(20)  # Back to 92%: less serious than what was already announced
        self.assertEqual(len(self.sync()), 2)

    def test_goal_milestones(self):
        goal = self.post('/goals/', {'name': 'Trip', 'target_amount': '100'})['id']
        for amount in ('30', '69.96', '0.04'):
            self.post(f'/goals/{goal}/contributions/', {'amount': amount, 'date': '2026-03-01'})
            self.sync()
        self.assertEqual(self.sync(), ['Trip is 25% funded', 'Trip is 75% funded', 'Goal reached: Trip'])

    def test_reminder_and_summary(self):
        self.post('/recurring/', {'title': 'Rent', 'type': 'EXPENSE', 'amount': '500', 'frequency': 'MONTHLY',
                                  'start_date': '2026-03-17'})
        self.add(10, '2026-02-02')
        self.assertEqual(self.sync(), ['Rent is due in 2 days', 'Your February summary'])
        with at('2026-03-16 12:00'):
            self.assertEqual(len(self.sync()), 2)

    def test_read_and_unread(self):
        self.add(10, '2026-02-02')
        self.sync()
        pk = self.get('/notifications/')['results'][0]['id']
        self.assertTrue(self.post(f'/notifications/{pk}/read/', status=200)['is_read'])
        self.assertEqual(self.get('/notifications/unread-count/')['count'], 0)
        self.assertEqual(self.get('/notifications/?read_at__isnull=true')['count'], 0)
        self.post(f'/notifications/{pk}/unread/', status=200)
        self.assertEqual(self.post('/notifications/read-all/', status=200)['updated'], 1)

    def test_scheduled_command_emails_only_those_who_asked(self):
        other = self.make_user('bo@example.com', email_notifications=True)
        for wallet in (self.wallet, other.get_wallet()):
            self.add(10, '2026-02-02', wallet=wallet)
        call_command('process_scheduled')
        call_command('process_scheduled')
        self.assertEqual([m.to for m in mail.outbox], [['bo@example.com']])
        self.assertEqual(Notification.objects.count(), 2)

    def test_one_failing_user_does_not_stop_the_rest(self):
        self.user.timezone = 'Not/AZone'
        self.user.save()
        other = self.make_user('bo@example.com')
        self.add(10, '2026-02-02', wallet=other.get_wallet())
        with self.assertLogs('notifications.management.commands.process_scheduled', level='ERROR'):
            call_command('process_scheduled')
        self.assertEqual(other.notifications.count(), 1)
