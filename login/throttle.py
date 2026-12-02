"""Persistent SQLite fixed-window reservations, serialized by atomic UPSERT writes."""
import time
import logging
from django.conf import settings
from django.db import connection, transaction, OperationalError
from django.utils.crypto import salted_hmac
from usuarios.models import AuthAttemptBucket

logger = logging.getLogger('healthon.authentication')


def token(kind, value):
    return salted_hmac('healthon.auth.' + kind, value, algorithm='sha256').hexdigest()


def reserve(document, address):
    if settings.READ_ONLY_DEMO:
        return []  # Distributed enforcement must be configured on the Vercel firewall.
    now = int(time.time())
    cutoff = now - settings.AUTH_ATTEMPT_WINDOW
    reservations = []
    # The first statement is a write. SQLite serializes concurrent reservations across processes.
    with transaction.atomic():
        for key, limit in [(token('origin', address), settings.AUTH_ORIGIN_LIMIT),
                           (token('identity', document), settings.AUTH_IDENTITY_LIMIT)]:
            with connection.cursor() as cursor:
                cursor.execute('''INSERT INTO usuarios_authattemptbucket (key, attempts, window_start)
                    VALUES (%s, 1, %s) ON CONFLICT(key) DO UPDATE SET
                    attempts = CASE WHEN window_start <= %s THEN 1 ELSE attempts + 1 END,
                    window_start = CASE WHEN window_start <= %s THEN %s ELSE window_start END
                    RETURNING attempts, window_start''', [key, now, cutoff, cutoff, now])
                attempts, started = cursor.fetchone()
            reservations.append((key, started))
            if attempts > limit:
                return None
    return reservations


def release_success(reservations):
    if settings.READ_ONLY_DEMO:
        return
    from django.db.models import F
    try:
        with transaction.atomic():
            for key, started in reservations:
                AuthAttemptBucket.objects.filter(key=key, window_start=started, attempts__gt=0).update(attempts=F('attempts') - 1)
    except OperationalError:
        logger.warning('authentication event=budget_release_unavailable')  # Retain the stricter budget.


def record(event, document, address):
    # Never log submitted values, secrets, cookies or identifiers in the clear.
    logger.info('authentication event=%s identity=%s origin=%s', event,
                token('identity', document), token('origin', address))
