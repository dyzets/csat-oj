"""Check CSAT metadata/documents without a database or production access."""
import hashlib
import importlib.util
import json
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

import django
from django.conf import settings
from django.test import Client

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
settings.configure(SECRET_KEY='seo-contract-test', ROOT_URLCONF='csat_public.urls',
                   ALLOWED_HOSTS=['testserver'], INSTALLED_APPS=[])
django.setup()
spec = importlib.util.spec_from_file_location('preview', ROOT / 'scripts/preview-public.py')
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


class HeadParser(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def match(self, tag, **attrs):
        return [value for name, value in self.elements
                if name == tag and all(value.get(key) == item for key, item in attrs.items())]


class PublicSEOTests(unittest.TestCase):
    def test_marketing_metadata_and_assets(self):
        titles = set()
        for path in ('/', '/about/', '/khoa-hoc/', '/roadmap/'):
            with self.subTest(path=path):
                html = preview.render(path).decode()
                parsed = HeadParser(html)
                self.assertEqual(len(parsed.match('title')), 1)
                title = html.split('<title>')[1].split('</title>')[0]
                self.assertNotIn(title, titles)
                titles.add(title)
                descriptions = parsed.match('meta', name='description')
                self.assertEqual(len(descriptions), 1)
                self.assertTrue(descriptions[0]['content'])
                self.assertEqual(parsed.match('link', rel='canonical')[0]['href'], 'http://csatoj.vn' + path)
                self.assertNotIn('noindex', html.lower())
                image = parsed.match('meta', property='og:image')[0]['content']
                self.assertEqual(image, 'http://localhost:8767/static/csat-brand/og-logo.png')
                self.assertTrue(parsed.match('link', rel='icon', type='image/svg+xml'))
                for tag, attrs in parsed.elements:
                    if tag == 'img':
                        self.assertIn('alt', attrs)

    def test_problem_metadata_not_replaced(self):
        parsed = HeadParser(preview.render('/problem/preview').decode())
        self.assertFalse(parsed.match('meta', name='description'))
        self.assertEqual(len(parsed.match('link', rel='canonical')), 1)

    def test_home_schema_is_still_valid(self):
        html = preview.render('/').decode()
        schema = html.split('<script type="application/ld+json">')[1].split('</script>')[0]
        self.assertEqual(json.loads(schema)['@type'], 'WebSite')

    def test_public_documents(self):
        client = Client()
        robots = client.get('/robots.txt')
        self.assertEqual(robots.status_code, 200)
        self.assertIn('text/plain', robots['Content-Type'])
        self.assertIn(b'Disallow: /csat/welcome/', robots.content)
        self.assertIn(b'Sitemap: https://csatoj.vn/sitemap.xml', robots.content)
        self.assertIn(b'Sitemap: https://csatoj.vn/sitemap-csat.xml', robots.content)
        response = client.get('/sitemap-csat.xml')
        self.assertEqual(response.status_code, 200)
        xml = ElementTree.fromstring(response.content)
        locations = [item.text for item in xml.iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertEqual(locations, ['https://csatoj.vn/khoa-hoc/', 'https://csatoj.vn/roadmap/'])
        self.assertEqual(client.head('/robots.txt').status_code, 200)
        self.assertEqual(client.post('/robots.txt').status_code, 405)
        self.assertEqual(client.get('/not-a-document.txt').status_code, 404)

    def test_brand_source_checksums(self):
        root = ROOT / 'resources/csat-brand'
        data = json.loads((root / 'source.json').read_text(encoding='utf-8'))
        for asset in data['files']:
            self.assertEqual(hashlib.sha256((root / asset['file']).read_bytes()).hexdigest(), asset['sha256'])
        icon = ElementTree.fromstring((root / 'favicon.svg').read_bytes())
        self.assertIsNotNone(icon.find('.//{http://www.w3.org/2000/svg}clipPath'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
