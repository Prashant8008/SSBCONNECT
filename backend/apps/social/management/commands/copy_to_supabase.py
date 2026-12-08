"""One-time copy of every app table from the current database into Supabase.

Runs with config.settings.supabase, where `default` is Supabase and `source` is the
database named by DATABASE_URL (the one the live app used before the move). The
copy is a single transaction on Supabase and records a marker row when it commits,
so later container starts skip it. Nothing is ever written to the source.
"""
import json
import tempfile
from pathlib import Path

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections, router, transaction
from django.utils import timezone

SOURCE = 'source'
MARKER_TABLE = 'supabase_copy_record'
# Rebuilt by `migrate` on the target; referenced by natural key. Primary keys are
# kept as they are, because feed rows store user and group ids as plain integers.
EXCLUDE = ['contenttypes', 'auth.permission', 'sessions', 'admin.logentry']


def copied_models():
    skip_apps = {'contenttypes', 'sessions'}
    skip_models = {'auth.permission', 'admin.logentry'}
    for model in apps.get_models():
        if model._meta.app_label in skip_apps or model._meta.label_lower in skip_models:
            continue
        if model._meta.proxy or not model._meta.managed:
            continue
        if not router.allow_migrate_model(DEFAULT_DB_ALIAS, model):
            continue
        yield model


def counts(alias):
    return {m._meta.label: m._default_manager.using(alias).count() for m in copied_models()}


class Command(BaseCommand):
    help = 'Copy all app data from DATABASE_URL (source) into Supabase (default), once.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--replace', action='store_true',
            help='Empty the Supabase tables first. Use when Supabase holds an old test copy.',
        )
        parser.add_argument('--dry-run', action='store_true', help='Copy, verify, then roll back.')

    def handle(self, *args, **options):
        if SOURCE not in connections.databases:
            raise CommandError('No source database: set SUPABASE_COPY_SOURCE_URL (or DATABASE_URL) to the old database.')
        target = connections[DEFAULT_DB_ALIAS]
        if connections[SOURCE].settings_dict['NAME'] == target.settings_dict['NAME'] and \
                connections[SOURCE].settings_dict.get('HOST') == target.settings_dict.get('HOST'):
            raise CommandError('The source and SUPABASE_DATABASE_URL point to the same database.')

        self.ensure_marker_table()
        done = self.marker()
        if done:
            self.stdout.write(f'Supabase copy already done at {done}; skipping.')
            return

        source_counts = counts(SOURCE)
        existing = {k: v for k, v in counts(DEFAULT_DB_ALIAS).items() if v}
        if existing and not options['replace']:
            raise CommandError(
                'Supabase already has app data, so nothing was copied: '
                f'{json.dumps(existing)}. Use an empty Supabase project, or set '
                'SUPABASE_COPY_REPLACE=true to empty these tables and copy again.'
            )
        if existing:
            self.stdout.write(f'Emptying Supabase app tables first: {json.dumps(existing)}')
            # flush re-creates content types and permissions through post_migrate.
            call_command('flush', database=DEFAULT_DB_ALIAS, interactive=False, verbosity=0)
            self.ensure_marker_table()

        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / 'source.xml'
            call_command(
                'dumpdata', database=SOURCE, natural_foreign=True, format='xml',
                exclude=EXCLUDE, output=str(dump), verbosity=0,
            )
            with transaction.atomic(using=DEFAULT_DB_ALIAS):
                # XML keeps microsecond timestamps (JSON would round them).
                # loaddata also resets PostgreSQL id sequences past the copied rows.
                call_command('loaddata', str(dump), database=DEFAULT_DB_ALIAS, verbosity=0)
                target_counts = counts(DEFAULT_DB_ALIAS)
                mismatched = {
                    label: {'source': n, 'supabase': target_counts.get(label)}
                    for label, n in source_counts.items() if target_counts.get(label) != n
                }
                if mismatched:
                    raise CommandError(f'Row counts differ, copy rolled back: {json.dumps(mismatched)}')
                if options['dry_run']:
                    transaction.set_rollback(True, using=DEFAULT_DB_ALIAS)
                else:
                    self.record(source_counts)

        total = sum(source_counts.values())
        verb = 'Verified (dry run, rolled back)' if options['dry_run'] else 'Copied'
        self.stdout.write(self.style.SUCCESS(f'{verb} {total} rows across {len(source_counts)} tables.'))
        for label in ('social.FeedPost', 'social.FeedComment', 'events.Event', 'accounts.User'):
            if label in source_counts:
                self.stdout.write(f'  {label}: {source_counts[label]}')

    def ensure_marker_table(self):
        with connections[DEFAULT_DB_ALIAS].cursor() as cursor:
            cursor.execute(
                f'CREATE TABLE IF NOT EXISTS {MARKER_TABLE} '
                '(copied_at varchar(40) NOT NULL, row_counts text NOT NULL)'
            )

    def marker(self):
        with connections[DEFAULT_DB_ALIAS].cursor() as cursor:
            cursor.execute(f'SELECT copied_at FROM {MARKER_TABLE} LIMIT 1')
            row = cursor.fetchone()
        return row[0] if row else None

    def record(self, source_counts):
        with connections[DEFAULT_DB_ALIAS].cursor() as cursor:
            cursor.execute(
                f'INSERT INTO {MARKER_TABLE} (copied_at, row_counts) VALUES (%s, %s)',
                [timezone.now().isoformat(), json.dumps(source_counts)],
            )
