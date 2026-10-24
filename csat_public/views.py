from pathlib import Path

from django.http import HttpResponse
from django.views.decorators.http import require_safe


ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = {
    'robots': (ROOT / 'robots.txt', 'text/plain; charset=utf-8'),
    'sitemap': (ROOT / 'resources/csat-public/sitemap.xml', 'application/xml; charset=utf-8'),
}


@require_safe
def public_document(request, document):
    # Only fixed URL kwargs select a file. No database or user data is read.
    path, content_type = DOCUMENTS[document]
    return HttpResponse(path.read_bytes(), content_type=content_type)
