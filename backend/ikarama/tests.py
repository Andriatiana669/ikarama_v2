from django.test import TestCase



class CacheTolerantTests(TestCase):
    def test_redis_injoignable_sans_erreur(self):
        """Redis arrêté (port fermé) : le cache répond quand même, en mémoire, sans lever d'erreur."""
        from ikarama.cache_tolerant import CacheTolerant
        cache = CacheTolerant('redis://127.0.0.1:1', {})       # aucun Redis sur ce port
        with self.assertLogs('ikarama.cache', level='WARNING'):
            cache.set('cle', 'valeur', 60)
        self.assertEqual(cache.get('cle'), 'valeur')            # servi par le cache de secours
        self.assertIsNone(cache.get('absente'))

    def test_redis_qui_ne_repond_plus(self):
        """Le cas du journal (« Timeout reading from 127.0.0.1:6379 ») : Redis accepte mais ne répond pas."""
        import socket
        import threading
        import time

        from ikarama.cache_tolerant import CacheTolerant
        serveur = socket.socket()
        serveur.bind(('127.0.0.1', 0))
        serveur.listen(5)
        connexions = []
        threading.Thread(target=lambda: [connexions.append(serveur.accept()) for _ in range(5)], daemon=True).start()
        cache = CacheTolerant(f'redis://127.0.0.1:{serveur.getsockname()[1]}', {})
        debut = time.monotonic()
        with self.assertLogs('ikarama.cache', level='WARNING'):
            self.assertIsNone(cache.get('cle'))
        self.assertLess(time.monotonic() - debut, 3)                # pas d'attente sans fin, pas d'erreur 500
        debut = time.monotonic()
        cache.set('cle', 'valeur')
        self.assertEqual(cache.get('cle'), 'valeur')
        self.assertLess(time.monotonic() - debut, 0.5)              # pendant la pause, Redis n'est plus attendu
        serveur.close()



class CoucheRedisTests(TestCase):
    def test_delai_de_lecture_plus_long_que_l_attente(self):
        """Le délai de lecture doit dépasser l'attente bloquante de channels_redis (sinon « Timeout reading » toutes les 5 s)."""
        from channels_redis.core import RedisChannelLayer

        from ikarama.redis_config import couche_redis
        hote = couche_redis('redis://127.0.0.1:6379')['CONFIG']['hosts'][0]
        self.assertGreater(hote['socket_timeout'], RedisChannelLayer.brpop_timeout)
