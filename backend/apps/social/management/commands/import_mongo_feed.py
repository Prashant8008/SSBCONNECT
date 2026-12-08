import hashlib
import json
from pathlib import Path

from bson import json_util
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.social.feed_import import import_comment, import_post
from apps.social.models import FeedComment, FeedPost


class Command(BaseCommand):
    help = 'Validate/import a checksummed feed snapshot. Defaults to a rolled-back dry run.'

    def add_arguments(self, parser):
        parser.add_argument('directory')
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--apply', action='store_true')
        mode.add_argument('--verify-only', action='store_true')
        parser.add_argument(
            '--merge', action='store_true',
            help='Allow feed rows that are not in the snapshot (posts made after the move).',
        )

    def handle(self, *args, **options):
        try:
            self.run_import(Path(options['directory']), options)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise CommandError('Invalid/incomplete snapshot; import rolled back. Check manifest and BSON fields.') from exc

    def run_import(self, path, options):
        manifest = json.loads((path / 'manifest.json').read_text(encoding='utf-8'))
        if manifest['version'] != 1:
            raise CommandError('Unsupported snapshot version.')
        # Validate both files before any database writes.
        for name in ('posts', 'comments'):
            digest = hashlib.sha256()
            count = 0
            with (path / f'{name}.jsonl').open('rb') as source:
                for line in source:
                    digest.update(line)
                    count += 1
            expected = manifest['collections'][name]
            if digest.hexdigest() != expected['sha256'] or count != expected['count']:
                raise CommandError(f'{name} checksum/count mismatch; no data imported.')

        with transaction.atomic():
            for name, handler, model in (
                ('posts', import_post, FeedPost), ('comments', import_comment, FeedComment),
            ):
                seen = set()
                with (path / f'{name}.jsonl').open('rb') as source:
                    for line in source:
                        doc = json_util.loads(line)
                        pk = str(doc['_id']).lower()
                        if pk in seen:
                            raise CommandError(f'Duplicate {name} ID in source snapshot.')
                        seen.add(pk)
                        handler(doc, options['verify_only'])
                if not options['merge'] and model.objects.count() != len(seen):
                    raise CommandError(f'Target has extra {name}; use an empty target or the same unmodified import.')

            # Missing parents are historical deletions and retain their IDs.
            # Existing parents in another post indicate corrupt source data.
            for comment in FeedComment.objects.exclude(parent_id=None).iterator():
                parent = FeedComment.objects.filter(pk=comment.parent_id).first()
                if parent and parent.post_id != comment.post_id:
                    raise CommandError(f'Comment {comment.pk} has a parent in another post.')

            if not options['apply']:
                transaction.set_rollback(True)
        mode = 'Applied' if options['apply'] else 'Verified' if options['verify_only'] else 'Dry run passed (rolled back)'
        self.stdout.write(self.style.SUCCESS(
            f"{mode}: {manifest['collections']['posts']['count']} posts, "
            f"{manifest['collections']['comments']['count']} comments; reactions and content match."
        ))
