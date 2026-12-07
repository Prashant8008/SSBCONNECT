"""Read-only, checksummed snapshot of the legacy feed. Freeze writers first."""
import hashlib
import json
from pathlib import Path

from bson import json_util
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


def get_db():
    """Read-only handle on the legacy feed database named by MONGO_URI."""
    from pymongo import MongoClient
    if not settings.MONGO_URI:
        raise CommandError('Set MONGO_URI to the legacy MongoDB connection string.')
    return MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=10000)[settings.MONGO_DB_NAME]


class Command(BaseCommand):
    help = 'Export Mongo posts/comments to a new directory; stop all source writes first.'

    def add_arguments(self, parser):
        parser.add_argument('directory')

    def handle(self, *args, **options):
        path = Path(options['directory'])
        try:
            path.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise CommandError('Output directory already exists; choose a new backup directory.') from exc
        manifest = {'version': 1, 'collections': {}}
        db = get_db()
        for name in ('posts', 'comments'):
            digest = hashlib.sha256()
            count = 0
            with (path / f'{name}.jsonl').open('xb') as output:
                for document in db[name].find({}).sort('_id', 1):
                    line = (json_util.dumps(document) + '\n').encode('utf-8')
                    output.write(line)
                    digest.update(line)
                    count += 1
            manifest['collections'][name] = {'count': count, 'sha256': digest.hexdigest()}
        # Written last: an interrupted export cannot be mistaken for complete.
        (path / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        self.stdout.write(self.style.SUCCESS(
            f"Export complete: {manifest['collections']['posts']['count']} posts, "
            f"{manifest['collections']['comments']['count']} comments. Keep this backup private."
        ))
