"""Constantes de MiPrevisiónSolar."""

from datetime import timedelta

DOMAIN = "miprevisionsolar"
DEFAULT_URL = "https://miprevisionsolar.es"

CONF_URL = "url"
CONF_INSTALLATION = "installation"
CONF_PRODUCTION_SENSOR = "production_sensor"
CONF_SEND_TIME = "send_time"
DEFAULT_SEND_TIME = "23:55:00"

# El servidor recalcula cada 30 minutos y admite 120 peticiones por hora y clave.
UPDATE_INTERVAL = timedelta(minutes=30)
