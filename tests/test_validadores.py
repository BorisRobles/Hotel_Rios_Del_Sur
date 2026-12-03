"""
Pruebas unitarias de las validaciones de datos personales
(reservas/validadores.py). No usan base de datos.
"""

import pytest
from django.core.exceptions import ValidationError

from reservas.validadores import (
    validar_documento,
    validar_nombre,
    validar_telefono,
)

pytestmark = pytest.mark.unitaria


@pytest.mark.parametrize('rut', ['12.345.678-9', '1.234.567-K', '12.345.678-k'])
def test_rut_con_formato_correcto_se_acepta(rut):
    assert validar_documento(rut) == rut.upper()


@pytest.mark.parametrize('rut', [
    '12345678-9',      # sin puntos
    '12.345.678',      # sin guion
    '123456789',       # sin puntos ni guion
    '12,345,678-9',    # con comas
    "' OR '1'='1",     # intento de inyección
])
def test_rut_con_formato_incorrecto_se_rechaza(rut):
    with pytest.raises(ValidationError):
        validar_documento(rut)


def test_telefono_de_9_digitos_se_guarda_con_prefijo_chileno():
    assert validar_telefono('912345678') == '+56912345678'


@pytest.mark.parametrize('telefono', ['91234567', '9123456789', '9 1234 5678', 'abcdefghi'])
def test_telefono_invalido_se_rechaza(telefono):
    with pytest.raises(ValidationError):
        validar_telefono(telefono)


def test_nombre_se_normaliza():
    assert validar_nombre('  maría   josé ') == 'María José'


@pytest.mark.parametrize('nombre', ['Juan123', '<script>', 'A'])
def test_nombre_invalido_se_rechaza(nombre):
    with pytest.raises(ValidationError):
        validar_nombre(nombre)
