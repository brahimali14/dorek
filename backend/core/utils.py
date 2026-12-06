from django.utils import timezone

LANGS = ("ar", "fr", "en")


def today():
    return timezone.localdate()


def age_on(birth_date, on=None):
    if not birth_date:
        return None
    on = on or today()
    return on.year - birth_date.year - ((on.month, on.day) < (birth_date.month, birth_date.day))


def pick_lang(obj, field, lang):
    """Renvoie obj.<field>_<lang> avec repli sur le français."""
    lang = lang if lang in LANGS else "fr"
    return getattr(obj, f"{field}_{lang}", "") or getattr(obj, f"{field}_fr", "")
