from django.contrib.auth.base_user import BaseUserManager
from django.db import models, transaction


class HubUserManager(BaseUserManager):
    use_in_migrations = True

    @transaction.atomic
    def _create_user(self, first_name, last_name, email, password, **extra_fields):
        if not email:
            raise ValueError('The given email must be set')
        user = self.model(email=self.normalize_email(email), first_name=first_name, last_name=last_name,
                          **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        user.get_wallet()  # creates it
        return user

    def create_user(self, first_name, last_name, email, password=None, **extra_fields):
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(first_name, last_name, email, password, **extra_fields)

    def create_superuser(self, first_name, last_name, email, password, **extra_fields):
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_staff', True)
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        return self._create_user(first_name, last_name, email, password, **extra_fields)

    def get_by_natural_key(self, email):
        """
        Sign in regardless of the case typed. An exact match wins, because older
        accounts may differ only by case.
        """
        matches = list(self.filter(email__iexact=email)[:2])
        for user in matches:
            if user.email == email:
                return user
        if len(matches) == 1:
            return matches[0]
        raise self.model.DoesNotExist


class TransactionsQueryset(models.QuerySet):
    def expenses(self):
        return self.filter(type='EXPENSE')

    def earnings(self):
        return self.filter(type='EARNING')

    def between(self, start, end):
        return self.filter(date__gte=start, date__lte=end)

    def in_category(self, category):
        """Transactions in a category or any of its subcategories."""
        return self.filter(models.Q(label=category) | models.Q(label__parent=category))
