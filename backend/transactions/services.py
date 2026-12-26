from hubModels.models import CustomLabel, Transaction


def find_duplicates(wallet, *, date, value, type, title, exclude_pk=None):
    """Same day, amount, type and title. Two real purchases can match, so callers ask rather than refuse."""
    matches = Transaction.objects.filter(wallet=wallet, date=date, value=value, type=type, title__iexact=title.strip())
    return matches.exclude(pk=exclude_pk) if exclude_pk else matches


CATEGORY_PALETTE = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']


def get_or_create_category(wallet, path: str, type_: str) -> CustomLabel:
    """Find "Food" or "Food > Lunch", creating what is missing."""
    parent = None
    for name in [part.strip()[:30] for part in path.split('>', 1)]:
        found = wallet.labels.filter(name__iexact=name, parent=parent).first()
        if found is None and parent is None:
            # "Lunch" on its own may already exist as a subcategory
            found = wallet.labels.filter(name__iexact=name).first() if '>' not in path else None
        if found is None:
            color = parent.color if parent else CATEGORY_PALETTE[wallet.labels.count() % len(CATEGORY_PALETTE)]
            found = CustomLabel.objects.create(wallet=wallet, name=name, parent=parent, kind=type_, color=color)
        parent = found
    return parent
