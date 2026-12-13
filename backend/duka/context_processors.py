from django.db.utils import OperationalError, ProgrammingError

from .models import ShopSettings


def shop_settings(request):
    try:
        return {"shop_settings": ShopSettings.get_solo()}
    except (OperationalError, ProgrammingError):
        return {"shop_settings": None}
