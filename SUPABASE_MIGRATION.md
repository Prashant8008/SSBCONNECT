# MongoDB and Django database migration to Supabase

The application now stores feed posts, comments, likes, and bookmarks in Django SQL
tables. Production uses Supabase as PostgreSQL through the server-side database URI;
the browser never receives database credentials.

## Credentials

In `backend/.env`, set the **Session pooler** connection string from Supabase
Dashboard → Connect:

```env
SUPABASE_DATABASE_URL=postgresql://postgres.PROJECT_REF:PASSWORD@REGION.pooler.supabase.com:5432/postgres
```

Keep `MONGO_URI` and `MONGO_DB_NAME` until the migration and rollback window finish.
Do not commit `.env`, database exports, passwords, anon keys, or service-role keys.

## Migration sequence

Run commands from `backend/` with the virtual-environment Python executable.

1. Back up the current Django SQL database using the provider's native snapshot or
   `pg_dump`. Back up media separately.
2. Put the API in maintenance mode so no SQL or Mongo writes occur during the final
   snapshots.
3. Export MongoDB into a new private directory:

   ```powershell
   python manage.py export_mongo_feed ..\private-backups\feed-YYYYMMDD
   ```

4. Export the current Django relational data from the current `DATABASE_URL`:

   ```powershell
   python manage.py dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --indent 2 --output ..\private-backups\django-YYYYMMDD.json
   ```

5. Prepare and migrate the empty Supabase target:

   ```powershell
   $env:DJANGO_SETTINGS_MODULE='config.settings.supabase'
   python manage.py prepare_supabase_schema
   python manage.py migrate --noinput
   ```

6. Import relational rows first so account and group IDs remain available:

   ```powershell
   python manage.py loaddata ..\private-backups\django-YYYYMMDD.json
   ```

7. Validate the Mongo snapshot and mappings without retaining any writes:

   ```powershell
   python manage.py import_mongo_feed ..\private-backups\feed-YYYYMMDD
   ```

8. Apply it, then run a separate verification pass:

   ```powershell
   python manage.py import_mongo_feed ..\private-backups\feed-YYYYMMDD --apply
   python manage.py import_mongo_feed ..\private-backups\feed-YYYYMMDD --verify-only
   python manage.py check --deploy
   ```

9. Point the backend deployment at `config.settings.supabase` and set
   `SUPABASE_DATABASE_URL`. Keep the old databases read-only during the rollback
   window. Verify registration/login, feed pagination, private groups, comments,
   likes, bookmarks, reports, chat, events, and fitness before ending maintenance.

## Rollback

If validation fails, stop the new backend and restore the prior deployment settings.
Re-enable the old SQL and Mongo sources before accepting writes. Never merge writes
from both systems manually; take a new maintenance snapshot and repeat the migration.

## Free-tier operations

Keep media outside PostgreSQL, monitor database size, and export backups regularly.
Supabase Free has no automatic backups and becomes read-only at its database quota.
