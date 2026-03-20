from django.apps import AppConfig


class DukaConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'duka'

    def ready(self):
        # Import signal handlers when app registry is ready.
        from . import signals  # noqa: F401
