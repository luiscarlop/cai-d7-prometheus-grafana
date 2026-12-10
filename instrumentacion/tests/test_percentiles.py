"""CAI2-16 · Comprobaciones de media, p50, p95 y p99 con tolerancia por buckets."""
import math
import unittest

from cai_metrics import BUCKETS
from percentiles import QUANTILES, SCENARIOS, analyse, bucket_of, histogram_quantile


class HistogramQuantileReplica(unittest.TestCase):
    def test_ejemplo_calculado_a_mano(self):
        b = [(0.1, 50), (0.2, 100), (math.inf, 100)]
        self.assertAlmostEqual(histogram_quantile(0.5, b), 0.1)    # rango 50, fin del 1.er bucket
        self.assertAlmostEqual(histogram_quantile(0.75, b), 0.15)  # mitad del 2.º bucket
        self.assertAlmostEqual(histogram_quantile(0.25, b), 0.05)  # interpola desde 0

    def test_sin_trafico_es_nan(self):
        empty = [(le, 0) for le in BUCKETS] + [(math.inf, 0)]
        self.assertTrue(math.isnan(histogram_quantile(0.95, empty)))

    def test_sin_bucket_inf_es_nan(self):
        self.assertTrue(math.isnan(histogram_quantile(0.5, [(0.1, 1), (0.2, 2)])))


class PercentilesConLatenciasConocidas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {name: analyse(durations) for name, (_, durations) in SCENARIOS.items()}

    def test_count_y_media_salen_exactos_de_sum_y_count(self):
        for name, (_, durations) in SCENARIOS.items():
            with self.subTest(name):
                r = self.results[name]
                self.assertEqual(r['count'], len(durations))
                self.assertAlmostEqual(r['media_metricas'], r['media_exacta'], places=9)

    def test_estimacion_dentro_del_bucket_del_valor_exacto(self):
        for name, r in self.results.items():
            for q in QUANTILES:
                exact, est = r['quantiles'][q]['exacto'], r['quantiles'][q]['prometheus']
                with self.subTest(name, q=q):
                    low, high = bucket_of(exact)
                    if math.isinf(high):
                        self.assertEqual(est, BUCKETS[-1])   # por encima de 5 s: tope en 5 s
                    else:
                        self.assertGreaterEqual(est, low)
                        self.assertLessEqual(est, high)
                        self.assertLessEqual(abs(est - exact), high - low)

    def test_percentiles_ordenados(self):
        for name, r in self.results.items():
            with self.subTest(name):
                p = [r['quantiles'][q]['prometheus'] for q in QUANTILES]
                self.assertLessEqual(p[0], p[1])
                self.assertLessEqual(p[1], p[2])

    def test_cola_del_2pct_solo_la_ve_p99_y_la_media_engana(self):
        r = self.results['cola_2pct']['quantiles']
        mean = self.results['cola_2pct']['media_metricas']
        self.assertLess(r[0.95]['prometheus'], 0.05)   # p95 sigue siendo rápido
        self.assertGreater(r[0.99]['prometheus'], 1.0)  # p99 ve la cola
        # La media no describe ni a la mayoría (≈22 ms) ni a la cola (≥1,2 s).
        self.assertGreater(mean, 2 * r[0.5]['exacto'])
        self.assertLess(mean, 1.2)

    def test_cola_del_8pct_ya_sube_p95(self):
        r = self.results['cola_8pct']['quantiles']
        self.assertLess(r[0.5]['prometheus'], 0.05)
        self.assertGreater(r[0.95]['prometheus'], 1.0)

    def test_observaciones_por_encima_de_5s_se_recortan(self):
        r = self.results['fuera_de_rango']
        self.assertEqual(r['quantiles'][0.99]['exacto'], 8.0)
        self.assertEqual(r['quantiles'][0.99]['prometheus'], 5.0)
        self.assertGreater(r['media_metricas'], 0.17)  # _sum sí conserva los 8 s reales


if __name__ == '__main__':
    unittest.main()
