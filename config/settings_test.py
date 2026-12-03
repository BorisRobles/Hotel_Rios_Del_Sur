"""
Configuración usada SOLO al ejecutar las pruebas con pytest.

Hereda toda la configuración normal y cambia la base de datos por SQLite
en memoria: las pruebas no tocan la base MySQL real del hotel y se ejecutan
en segundos, sin necesidad de tener XAMPP encendido.
"""

from .settings import *  # noqa: F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Contraseñas con hash rápido: solo para acelerar las pruebas
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
