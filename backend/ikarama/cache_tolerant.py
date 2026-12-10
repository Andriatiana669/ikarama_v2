# backend/ikarama/cache_tolerant.py
"""
Cache « tolérant » : Redis quand il répond, sinon un cache en mémoire, SANS jamais faire échouer la requête.

Le cache sert à chaque requête (accès au site, validation du jeton de connexion, présence dans les feuilles) : si Redis
est lent ou arrêté, une erreur Redis ferait tomber n'importe quelle page en erreur 500. Ici, chaque appel à Redis est
limité à une seconde ; en cas d'échec, le cache en mémoire prend le relais (et Redis est réessayé 30 s plus tard).
Un avertissement est écrit dans le journal à chaque passage en secours.
"""
import logging
import time

from django.core.cache.backends.base import BaseCache
from django.core.cache.backends.locmem import LocMemCache
from django.core.cache.backends.redis import RedisCache

journal = logging.getLogger('ikarama.cache')
METHODES = ('get', 'set', 'add', 'delete', 'touch', 'get_many', 'set_many', 'delete_many', 'has_key', 'incr', 'decr',
            'clear', 'get_or_set')
PAUSE = 30   # secondes sans essayer Redis après un échec


class CacheTolerant(BaseCache):
    def __init__(self, location, params):
        super().__init__(params)
        options = {'socket_connect_timeout': 1, 'socket_timeout': 1, **(params.get('OPTIONS') or {})}
        self._redis = RedisCache(location, {**params, 'OPTIONS': options})
        self._secours = LocMemCache(f'ikarama-secours-{location}', {'TIMEOUT': params.get('TIMEOUT', 300)})
        self._en_pause_jusqua = 0.0

    def _appel(self, methode, *args, **kwargs):
        if time.monotonic() >= self._en_pause_jusqua:
            try:
                return getattr(self._redis, methode)(*args, **kwargs)
            except Exception as erreur:   # Redis lent, arrêté, saturé… : on continue sans lui
                self._en_pause_jusqua = time.monotonic() + PAUSE
                journal.warning('Redis ne répond pas (%s) : cache en mémoire pendant %s s.', erreur.__class__.__name__, PAUSE)
        return getattr(self._secours, methode)(*args, **kwargs)


def _relais(nom):
    def methode(self, *args, **kwargs):
        return self._appel(nom, *args, **kwargs)
    methode.__name__ = nom
    return methode


for _nom in METHODES:
    setattr(CacheTolerant, _nom, _relais(_nom))
