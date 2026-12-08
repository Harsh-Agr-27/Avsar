"""Startup hook that keeps a serverless deployment usable.

Vercel Functions have no release phase, so there is nowhere to run
``manage.py migrate`` outside of a request. On the first invocation of each
function instance this module applies migrations (which also seeds the
opportunity catalogue) before the request is served.

Deployments with a real database can opt out with ``AUTO_MIGRATE=false`` and run
``python manage.py migrate`` from CI or from a developer machine instead.
"""

import logging
import os

from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger(__name__)

MISSING_SECRET_KEY_MESSAGE = (
    'DJANGO_SECRET_KEY is not set. Add it under Vercel > Project Settings > '
    'Environment Variables and redeploy. Generate a value with: '
    'python -c "import secrets; print(secrets.token_urlsafe(50))"'
)


def require_secret_key():
    """Fail fast when a running deployment has no secret key.

    ``Avsar.settings`` deliberately accepts an empty key because the Vercel
    build imports it (to locate the entrypoint and to run ``collectstatic``)
    without secrets. The WSGI and ASGI entrypoints call this instead, so a
    deployment that actually serves requests cannot start signing sessions and
    CSRF tokens with nothing.
    """
    import importlib

    from django.conf import settings

    # Read the settings module's attribute directly. Reading settings.SECRET_KEY
    # would trigger Django's own generic "must not be empty" error, and reading
    # the environment would miss the throwaway key the settings module
    # substitutes during local development.
    module = importlib.import_module(settings.SETTINGS_MODULE)

    if not getattr(module, 'SECRET_KEY', '') and not settings.DEBUG:
        raise ImproperlyConfigured(MISSING_SECRET_KEY_MESSAGE)


# Arbitrary constant used to serialise migrations across function instances.
# Postgres advisory locks are per-database; a session-level lock is released
# when the session ends, a transaction-level one when the transaction does.
_MIGRATION_LOCK_ID = 7_289_431_065_412

_state = {'checked': False}


def _auto_migrate_enabled():
    return os.environ.get('AUTO_MIGRATE', 'true').strip().lower() not in {
        '0',
        'false',
        'no',
        'off',
    }


def _migrate():
    from django.core.management import call_command

    verbosity = int(os.environ.get('AUTO_MIGRATE_VERBOSITY', '0'))
    call_command('migrate', interactive=False, verbosity=verbosity)


def _requires_transaction_scoped_lock(database_settings):
    """True when the connection goes through a transaction-mode pooler.

    Settings sets ``DISABLE_SERVER_SIDE_CURSORS`` for those URLs; the same
    pooler behaviour makes session-scoped advisory locks unsafe.
    """
    return bool(database_settings.get('DISABLE_SERVER_SIDE_CURSORS'))


def ensure_database_ready():
    """Apply migrations once per process, never raising into the request."""
    if _state['checked']:
        return
    _state['checked'] = True

    if not _auto_migrate_enabled():
        logger.info('AUTO_MIGRATE is disabled; skipping startup migrations.')
        return

    from django.db import connections

    connection = connections['default']
    is_postgres = connection.vendor == 'postgresql'

    try:
        if is_postgres:
            # Concurrent cold starts would otherwise race on DDL statements.
            if _requires_transaction_scoped_lock(connection.settings_dict):
                # Supavisor's transaction pooler (Supabase port 6543) hands each
                # transaction a different server connection, so a session-level
                # lock could be left behind on a connection we never see again.
                # Take the lock and migrate inside one transaction instead.
                from django.db import transaction

                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                            'SELECT pg_advisory_xact_lock(%s)', [_MIGRATION_LOCK_ID]
                        )
                    _migrate()
            else:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_advisory_lock(%s)', [_MIGRATION_LOCK_ID])
                try:
                    _migrate()
                finally:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            'SELECT pg_advisory_unlock(%s)', [_MIGRATION_LOCK_ID]
                        )
        else:
            _migrate()
    except Exception:
        logger.exception(
            'Automatic database migration failed. The application will keep '
            'running; run "python manage.py migrate" against this database and '
            'redeploy, or set AUTO_MIGRATE=false to skip this step.'
        )
    else:
        logger.info('Database migrations are up to date.')
