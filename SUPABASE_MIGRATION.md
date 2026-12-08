# Moving SSB Connect's data to Supabase

SSB Connect stores everything (accounts, groups, events, feed posts, comments, likes,
bookmarks, chat) in Django SQL tables. MongoDB is no longer used by the app.

In production the database is Supabase PostgreSQL, reached server-side through the
Session pooler. The browser never receives database credentials, and the tables live
in a private `ssb_connect` schema that the Supabase Data API does not expose.

## One-time move from the current database

Before the move the live app uses the Postgres database in `DATABASE_URL`. The
container copies it into Supabase on its first start with the Supabase settings,
then serves from Supabase. The old database is only read, never changed.

1. **Supabase project.** In Supabase, open your project, then **Connect → Session
   pooler**, and copy the connection string (port 5432) with your database password
   filled in.
2. **Antideploy Secrets.** Keep `DATABASE_URL` as it is (that is the copy source) and add:

   | Secret | Value |
   |--------|-------|
   | `SUPABASE_COPY_SOURCE_URL` | only if `DATABASE_URL` already points at the new Supabase: the old database's URL. Tables are read from its `ssb_connect` schema if present, else `public` |
   | `SUPABASE_DATABASE_URL` | the Session pooler string from step 1 |
   | `DJANGO_SETTINGS_MODULE` | `config.settings.supabase` |
   | `SUPABASE_COPY_FROM_DATABASE_URL` | `true` |
   | `SUPABASE_COPY_REPLACE` | `true` **only** if the Supabase project already holds an old test copy you want thrown away |

3. **Deploy** at a quiet time. On start the container:
   - creates the private `ssb_connect` schema and runs migrations on Supabase;
   - runs `python manage.py copy_to_supabase`: copies every app table in one
     transaction, keeps all ids and timestamps, resets id sequences, checks that
     every table has the same row count as the source, and records that the copy
     is done. A failed check rolls everything back and stops the start, so the
     previous version keeps serving.
   - If Supabase already has app data and `SUPABASE_COPY_REPLACE` is not `true`,
     nothing is copied and the start stops with a message listing what is there.
4. **Check** the live app: `/api/health/` returns ok, and the feed and events show
   the same counts as before (for example `/api/posts/` `count`).
5. **Clean up** Antideploy Secrets: remove `SUPABASE_COPY_FROM_DATABASE_URL` and
   `SUPABASE_COPY_REPLACE`. Later starts skip the copy anyway, because it is recorded
   in Supabase. Keep the old database for a rollback window, then remove
   `DATABASE_URL` and any `MONGO_URI` / `MONGO_DB_NAME` secrets.

Writes made on the old version between the copy and the switch-over are not carried
over, which is why step 3 should be done at a quiet time.

### Running the copy by hand

From `backend/` with both URLs set:

```bash
export DJANGO_SETTINGS_MODULE=config.settings.supabase
python manage.py prepare_supabase_schema
python manage.py migrate --noinput
python manage.py copy_to_supabase --dry-run   # copy, verify, roll back
python manage.py copy_to_supabase             # add --replace to empty Supabase first
```

## Rollback

Set `DJANGO_SETTINGS_MODULE` back to `config.settings.production` and redeploy: the
app returns to `DATABASE_URL`. Anything written on Supabase after the move stays only
in Supabase, so roll back early or copy those rows back by hand.

## Old MongoDB feed archive (optional)

Feed posts and comments that only ever existed in the old MongoDB Atlas database can
be added on top of the copied data. The simplest way is in the container, which can
reach both databases: set these Antideploy Secrets for one deploy (it can be the same
deploy as the copy above, which runs first):

| Secret | Value |
|--------|-------|
| `MONGO_URI` | the Atlas connection string |
| `MONGO_DB_NAME` | `ssb_connect_feed` |
| `SUPABASE_IMPORT_MONGO` | `true` |

On start the container takes a read-only snapshot of MongoDB, adds its posts,
comments, likes and bookmarks to Supabase in one transaction, and checks every row.
It never overwrites a row; if anything conflicts, nothing is imported and the start
stops. Running it again adds nothing. Afterwards remove all three secrets.

By hand, with `MONGO_URI` set:

```bash
python manage.py export_mongo_feed ../private-backups/feed-YYYYMMDD    # read-only snapshot
python manage.py import_mongo_feed ../private-backups/feed-YYYYMMDD --merge            # dry run
python manage.py import_mongo_feed ../private-backups/feed-YYYYMMDD --merge --apply
python manage.py import_mongo_feed ../private-backups/feed-YYYYMMDD --merge --verify-only
```

`--merge` allows feed rows that are not in the snapshot, such as posts made after the move.

## Free-tier notes

Keep media outside PostgreSQL (Cloudinary), watch the database size, and export
backups regularly. Supabase Free has no automatic backups and becomes read-only when
the database reaches its quota.
