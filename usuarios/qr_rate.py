"""Lookup budgets use a distinct namespace and never store the presented code."""
import threading
import time
from django.conf import settings
from django.db import connection, transaction
from django.utils.crypto import salted_hmac

_guard = threading.Lock()
_windows = {}


def reserve(user_id):
    now = int(time.time())
    key = salted_hmac('healthon.qr.lookup', str(user_id), algorithm='sha256').hexdigest()
    if settings.READ_ONLY_DEMO:
        # Best effort per worker. Distributed enforcement still requires the platform firewall.
        with _guard:
            for k in list(_windows):
                if _windows[k][0] <= now - 300:
                    del _windows[k]
            start, count = _windows.get(key, (now, 0))
            _windows[key] = (start, count + 1)
            return count < 20
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute('''INSERT INTO usuarios_authattemptbucket (key,attempts,window_start)
            VALUES (%s,1,%s) ON CONFLICT(key) DO UPDATE SET
            attempts=CASE WHEN window_start<=%s THEN 1 ELSE attempts+1 END,
            window_start=CASE WHEN window_start<=%s THEN %s ELSE window_start END
            RETURNING attempts''', [key, now, now-300, now-300, now])
        return cursor.fetchone()[0] <= 20
