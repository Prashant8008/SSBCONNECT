from django.core.management.base import BaseCommand
from django.conf import settings
from apps.social.mongo_db import ensure_indexes


class Command(BaseCommand):
    help = 'Provision MongoDB feed indexes during deployment.'

    def handle(self, *args, **options):
        if settings.SOCIAL_STORAGE_BACKEND == 'sql':
            self.stdout.write('SQL feed indexes are managed by Django migrations.')
            return
        ensure_indexes()
        self.stdout.write(self.style.SUCCESS('Feed indexes are ready.'))
