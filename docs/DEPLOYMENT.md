# Deployment

`docker-compose.yml` runs everything on one machine: PostgreSQL, Redis (rate-limit counters), the API,
a scheduler, and nginx, which serves the frontend and passes `/api/`, `/admin/` and `/static/` to Django.

## First start

1. Create the settings file and fill in `SECRET_KEY` and `POSTGRES_PASSWORD`:

   ```bash
   cp .env.example .env
   ```

2. Build and start. Migrations run first, in their own container:

   ```bash
   docker compose up -d --build
   ```

3. Open <http://localhost:8080>. The port is only reachable from the machine itself.

`curl localhost:8080/api/health/` answers `{"status": "ok"}` while the API and its database work.
An administrator for `/admin/` is optional: `docker compose exec backend python manage.py createsuperuser`.

## Publishing it

Put a proxy that handles HTTPS in front of port 8080. With Caddy, that is the whole configuration:

```
money.example.com {
    reverse_proxy localhost:8080
}
```

Then set in `.env` and run `docker compose up -d` again:

```
ALLOWED_HOSTS=money.example.com
CSRF_TRUSTED_ORIGINS=https://money.example.com
BEHIND_TLS_PROXY=True
NUM_PROXIES=2
```

Raise `HSTS_SECONDS` (for example to 31536000) once HTTPS has worked for a while; browsers
refuse plain HTTP for that long. The proxy must overwrite `X-Forwarded-Proto` rather than pass on what the visitor sent;
Caddy does by default. `NUM_PROXIES` must match the number of proxies, or rate limits count the wrong address.

The session cookie is `Secure`, so signing in needs HTTPS. Browsers make an exception for
`localhost`, except Safari: set `COOKIE_SECURE=False` to try it there.

## Settings

Every variable is explained in [.env.example](../.env.example). Keep `.env` out of version control
and readable only by its owner.

## Scheduled work

The `scheduler` container runs `manage.py process_scheduled --every 30`: it posts due recurring
payments, creates notifications and sends email. Without Docker, call it from cron:

```
*/30 * * * *  cd /srv/wisewallet/backend && /srv/wisewallet/venv/bin/python manage.py process_scheduled
```

It is safe to run twice, and to miss: the next run catches up. Opening the app does the same for that user.

## Backup and recovery

Two things hold data: the database and the uploaded receipts. Take both together.

```bash
docker compose exec -T db pg_dump -U wisewallet --format=custom wisewallet > wisewallet.dump
```

```bash
docker compose exec -T backend tar -C /data -cz media > wisewallet-media.tar.gz
```

Store the copies on another machine, encrypted: they hold financial records. Also keep `.env` somewhere safe.

To restore, stop what writes to the database, load both files, and start again:

```bash
docker compose stop web backend scheduler
```

```bash
docker compose exec -T db pg_restore -U wisewallet --clean --if-exists --single-transaction -d wisewallet < wisewallet.dump
```

```bash
docker compose run --rm -T --no-deps backend tar -C /data -xz < wisewallet-media.tar.gz
```

```bash
docker compose up -d
```

`--single-transaction` means a failed restore changes nothing. Practise once before you need it.

## Updating

Back up, then:

```bash
git pull && docker compose up -d --build
```

To go back past a migration, first reverse it with the **new** code
(`docker compose run --rm backend python manage.py migrate <app> <previous migration>`), then deploy the old one.

### From the version before accounts and budgets

An existing `backend/db.sqlite3` upgrades in place with `python manage.py migrate`. Copy the file first.
[DATABASE_DESIGN.md](DATABASE_DESIGN.md) lists what is converted. What people will notice:

- Everyone signs in again once.
- Recurring transactions arrive **paused**, because they never ran before. Check the amounts, then resume them.
- The currency is set to BRL, which the old interface always showed. Change it in Settings.

To move from SQLite to PostgreSQL, migrate both to the newest version and then use `dumpdata --natural-foreign
--natural-primary -e contenttypes -e auth.permission` and `loaddata`.

## Logs

All containers log to standard output (`docker compose logs`). Request logs leave out query strings, and the
application never logs amounts, titles or questions. Security events such as sign-ins and
password changes are kept in the database, in the audit log visible at `/admin/`. Set up log rotation in Docker's
`daemon.json` on a long-running server.

## Growing

- More API processes: `docker compose up -d --scale backend=2`. nginx spreads requests over them.
- Several machines: receipts need shared storage, because they are files in the `media` volume.
- One scheduler is enough. A second does no harm.
