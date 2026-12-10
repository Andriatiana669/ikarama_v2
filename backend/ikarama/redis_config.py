# backend/ikarama/redis_config.py
"""
Couche de messages du temps réel (channels_redis).

channels_redis attend les messages par des lectures BLOQUANTES de 5 s (BZPOPMIN … 5). La bibliothèque redis 8 lit
par défaut avec un délai de 5 s (socket_timeout = 5) : sans message, elle abandonne juste avant la réponse de Redis
(« Timeout reading from 127.0.0.1:6379 » toutes les 5 s pour chaque page ouverte). Le délai de lecture doit donc être
nettement PLUS LONG que l'attente bloquante.
"""
ATTENTE_BLOQUANTE = 5          # channels_redis : brpop_timeout
DELAI_LECTURE = 15             # > ATTENTE_BLOQUANTE


def couche_redis(url):
    return {'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {'hosts': [{'address': url, 'socket_timeout': DELAI_LECTURE, 'socket_connect_timeout': 5}]}}
