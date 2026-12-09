import unittest

from flask import Flask
from prometheus_client.parser import text_string_to_metric_families
from cai_metrics import init_metrics


def collect(client):
    return [s for f in text_string_to_metric_families(client.get('/metrics').get_data(as_text=True)) for s in f.samples]


class MetricsTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__, static_folder=None)
        app.add_url_rule('/api/articulos/<int:article_id>', 'article', lambda article_id: '')
        app.add_url_rule('/error', 'error', lambda: ('', 503))
        self.assertIs(init_metrics(app), init_metrics(app))
        self.client = app.test_client()

    def test_normalized_route_and_no_query(self):
        for path in ('/api/articulos/12345?a=private', '/api/articulos/67890'):
            self.assertEqual(self.client.get(path).status_code, 200)
        s = collect(self.client)
        c = [x for x in s if x.name == 'cai_http_requests_total']
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0].value, 2)
        self.assertEqual(c[0].labels, {'method': 'GET', 'route': '/api/articulos/<int:article_id>', 'status_class': '2xx'})
        self.assertNotIn('private', repr(s))
        self.assertEqual([x.value for x in s if x.name.endswith('_seconds_count')], [2])
        self.assertEqual([x.value for x in s if x.labels.get('le') == '+Inf'], [2])

    def test_failures_have_bounded_labels(self):
        for path in ('/unknown-a', '/unknown-b'):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get('/error').status_code, 503)
        self.client.open('/somewhere', method='CUSTOM')
        pairs = {(s.labels['route'], s.labels['status_class'], s.labels['method']): s.value
                 for s in collect(self.client) if s.name == 'cai_http_requests_total'}
        self.assertEqual(pairs, {('__unmatched__', '4xx', 'GET'): 2,
                                 ('__unmatched__', '4xx', 'OTHER'): 1,
                                 ('/error', '5xx', 'GET'): 1})

    def test_scrape_not_counted(self):
        r = self.client.get('/metrics')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content_type.startswith('text/plain'))
        self.client.head('/metrics')
        self.client.get('/metrics/')
        self.assertEqual(collect(self.client), [])
