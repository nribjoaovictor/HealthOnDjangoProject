"""Existing security regressions exercise protected features after the real consent POST."""
from django.conf import settings
from django.urls import reverse


def accept_terms(client, *, secure=False):
    if client.session.get('_auth_user_id') is not None:
        response = client.post(reverse('consent_accept'), {'agree':'on', 'version':settings.CONSENT_VERSION}, secure=secure)
        assert response.status_code == 302, 'Failed to complete session consent in test setup.'
