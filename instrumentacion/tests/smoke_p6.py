"""Ejecutar en app_completa tras aplicar el parche, con PYTHONPATH=$PWD."""
import os
import pickle
from pathlib import Path
from tempfile import TemporaryDirectory

from nltk.stem import WordNetLemmatizer
from prometheus_client.parser import text_string_to_metric_families
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import TfidfVectorizer


def main():
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        tfidf = path / 'tfidf_artifacts'
        tfidf.mkdir()
        vectorizer = TfidfVectorizer()
        save_npz(tfidf / 'tfidf_matrix.npz', vectorizer.fit_transform(['artículo de prueba sintético']))
        for file, value in {
            'tfidf_vectorizer.pkl': vectorizer,
            'article_ids.pkl': [1],
            'nltk_resources.pkl': {'stop_words': set(), 'lemmatizer': WordNetLemmatizer()},
        }.items():
            (tfidf / file).write_bytes(pickle.dumps(value))

        os.environ.update(DATABASE_URL='sqlite:///' + str(path / 'smoke.sqlite'),
                          TFIDF_ARTIFACT_DIR=str(tfidf), DATA_DIR=tmp, INSTANCE_DIR=tmp,
                          DEBUG='0', SECRET_KEY=os.urandom(32).hex(), JWT_SECRET_KEY=os.urandom(32).hex())
        from wsgi import app

        client = app.test_client()
        cases = [
            ('/api/articulos?tag=not-a-label', 200),
            ('/api/users', 200),
            ('/api/articulos/12345', 404),
            ('/api/articulos/67890', 404),
        ]
        for url, expected in cases:
            response = client.get(url)
            assert response.status_code == expected, (url, response.status_code, response.text)
        response = client.get('/metrics')
        assert response.status_code == 200 and 'not-a-label' not in response.text
        assert '12345' not in response.text and '67890' not in response.text
        samples = [s for f in text_string_to_metric_families(response.text) for s in f.samples]
        for metric in ('cai_http_requests_total', 'cai_http_request_duration_seconds_count'):
            actual = {(s.labels['route'], s.labels['status_class']): s.value for s in samples if s.name == metric}
            assert actual == {('/api/articulos', '2xx'): 1, ('/api/users', '2xx'): 1,
                              ('/api/articulos/<int:article_id>', '4xx'): 2}, actual
        assert response.text == client.get('/metrics').text
        # Cerrar las conexiones SQLite: en Windows no se puede borrar un fichero abierto.
        from app.models import db
        with app.app_context():
            db.engine.dispose()
        print('P6: factoría WSGI real; 2 respuestas 200, 2 respuestas 404, /metrics excluido.')


if __name__ == '__main__':
    main()
