import logging
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from hubModels.models import HubUser
from notifications.services import process_user, send_email_digest

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Posts due recurring transactions, creates notifications and sends email digests. Safe to repeat.'

    def add_arguments(self, parser):
        parser.add_argument('--every', type=int, metavar='MINUTES', help='Keep running at this interval')

    def handle(self, *args, every=None, **options):
        while True:
            self.run_once()
            if not every:
                return
            time.sleep(every * 60)
            close_old_connections()

    def run_once(self):
        posted = notified = emailed = failed = 0
        for user in HubUser.objects.filter(is_active=True).iterator():
            # One user's problem must not stop everyone else's payments
            try:
                result = process_user(user)
                posted += result['posted']
                notified += result['notified']
                emailed += send_email_digest(user)
            except Exception:
                failed += 1
                logger.exception('Scheduled processing failed for user %s', user.pk)
        logger.info('Scheduled run: %s posted, %s notified, %s emailed, %s failed', posted, notified, emailed, failed)
