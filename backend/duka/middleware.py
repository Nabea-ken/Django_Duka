"""Activate the shop timezone so “today” matches the till, not UTC."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from .models import ShopSettings


class ShopTimezoneMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tz_name = "Africa/Nairobi"
        try:
            shop = ShopSettings.get_solo()
            tz_name = (shop.timezone or tz_name).strip() or tz_name
            timezone.activate(ZoneInfo(tz_name))
        except ZoneInfoNotFoundError:
            timezone.activate(ZoneInfo("Africa/Nairobi"))
        except (OperationalError, ProgrammingError):
            timezone.deactivate()
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()
