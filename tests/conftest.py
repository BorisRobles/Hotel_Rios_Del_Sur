"""
Datos de prueba compartidos por todas las pruebas.

Cada prueba que usa la base de datos parte desde cero: pytest-django
deshace todos los cambios al terminar cada prueba.
"""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone

from habitaciones.models import Habitacion
from reservas.services import crear_reserva


@pytest.fixture(autouse=True)
def limpiar_cache():
    """Los contadores de intentos fallidos viven en la caché: se limpian."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def roles(db):
    """Crea los grupos, sus permisos y los estados de reserva."""
    call_command('configurar_roles', verbosity=0)


@pytest.fixture
def habitaciones(db):
    datos = [
        ('101', 'Individual', 1, 35000),
        ('102', 'Matrimonial', 2, 55000),
        ('201', 'Doble', 2, 50000),
        ('202', 'Familiar', 4, 85000),
        ('301', 'Suite', 6, 120000),
    ]
    return {
        numero: Habitacion.objects.create(
            numero=numero, tipo=tipo, capacidad=capacidad,
            precio_noche=precio, estado='disponible',
        )
        for numero, tipo, capacidad, precio in datos
    }


def _usuario(username, grupo=None, superusuario=False):
    usuario = User.objects.create_user(
        username=username, password='Clave.Segura.2026',
        first_name='Nombre', last_name='Apellido',
    )
    if superusuario:
        usuario.is_superuser = True
        usuario.is_staff = True
        usuario.save()
    if grupo:
        usuario.groups.add(Group.objects.get(name=grupo))
    return usuario


@pytest.fixture
def recepcionista(roles):
    return _usuario('recepcion1', 'Recepcionista')


@pytest.fixture
def administrador(roles):
    return _usuario('admin2', 'Administrador hotel')


@pytest.fixture
def otro_administrador(roles):
    return _usuario('admin3', 'Administrador hotel')


@pytest.fixture
def admin_principal(roles):
    return _usuario('admin', 'Administrador hotel', superusuario=True)


@pytest.fixture
def hoy():
    return timezone.localdate()


@pytest.fixture
def datos_cliente():
    """Datos tal como llegan del formulario de reserva ya validado."""
    return {
        'nombre': 'Natalia',
        'apellido': 'Mendez',
        'documento': '28.288.288-4',
        'telefono': '+56912345678',
        'correo': 'natalia@correo.cl',
        'cliente_es_huesped': True,
    }


@pytest.fixture
def reservar(roles, habitaciones, hoy, datos_cliente):
    """Atajo para crear reservas en las pruebas."""

    def _reservar(numero='102', dias_hasta_entrada=1, noches=1,
                  personas=1, datos=None, usuario=None):
        entrada = hoy + timedelta(days=dias_hasta_entrada)
        return crear_reserva(
            habitacion_id=habitaciones[numero].pk,
            fecha_entrada=entrada,
            fecha_salida=entrada + timedelta(days=noches),
            cantidad_personas=personas,
            datos_cliente=datos or datos_cliente,
            usuario=usuario,
        )

    return _reservar
