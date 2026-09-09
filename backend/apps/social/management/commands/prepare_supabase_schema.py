from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = 'Create the private PostgreSQL schema used by SSB Connect on Supabase.'

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError('This command requires PostgreSQL/Supabase settings.')
        with connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA IF NOT EXISTS ssb_connect')
            cursor.execute('REVOKE ALL ON SCHEMA ssb_connect FROM anon, authenticated')
        self.stdout.write(self.style.SUCCESS('Private ssb_connect schema is ready.'))
