"""Serve the built React app's index.html for client-side routes."""
from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe


@require_safe
def spa_index(request):
    index = settings.SPA_DIST_DIR / 'index.html'
    if not index.is_file():
        raise Http404('Frontend build not found.')
    response = FileResponse(index.open('rb'), content_type='text/html; charset=utf-8')
    # index.html names the hashed bundles, so it must never be cached for long.
    response['Cache-Control'] = 'no-cache'
    return response
