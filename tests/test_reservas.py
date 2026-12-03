"""
Pruebas de la lógica de negocio de reservas (reservas/services.py):
creación, disponibilidad, cancelación, check-in, pago y check-out.
"""

import pytest
from django.core.exceptions import ValidationError

from reservas import services
from reservas.constantes import MAX_NOCHES
from reservas.models import Reserva

pytestmark = [pytest.mark.unitaria, pytest.mark.django_db]


def test_crear_reserva_calcula_total_y_genera_codigo(reservar, habitaciones):
    reserva = reservar(numero='102', noches=3)

    assert reserva.precio_total == habitaciones['102'].precio_noche * 3
    assert reserva.codigo_reserva.startswith('HRS-')
    assert reserva.estado.nombre == 'Confirmada'


def test_no_permite_dos_reservas_superpuestas_en_la_misma_habitacion(reservar, datos_cliente):
    reservar(numero='102', dias_hasta_entrada=1, noches=2)

    otro_cliente = {**datos_cliente, 'documento': '11.111.111-1',
                    'nombre': 'Pedro', 'apellido': 'Rojas'}

    with pytest.raises(ValidationError):
        reservar(numero='102', dias_hasta_entrada=2, noches=1, datos=otro_cliente)


def test_salida_de_uno_y_entrada_de_otro_el_mismo_dia_esta_permitida(reservar, datos_cliente):
    reservar(numero='102', dias_hasta_entrada=1, noches=1)
    otro_cliente = {**datos_cliente, 'documento': '11.111.111-1',
                    'nombre': 'Pedro', 'apellido': 'Rojas'}

    reserva = reservar(numero='102', dias_hasta_entrada=2, noches=1, datos=otro_cliente)
    assert reserva.pk


def test_rechaza_estadias_mas_largas_que_el_maximo(reservar):
    with pytest.raises(ValidationError):
        reservar(noches=MAX_NOCHES + 1)


def test_rechaza_mas_personas_que_la_capacidad(reservar):
    with pytest.raises(ValidationError):
        reservar(numero='101', personas=2)   # la 101 es para 1 persona


def test_cancelar_libera_la_habitacion(reservar, datos_cliente, recepcionista):
    reserva = reservar(numero='102', dias_hasta_entrada=1, noches=1)
    services.cancelar_reserva(reserva.pk, recepcionista)

    otro_cliente = {**datos_cliente, 'documento': '11.111.111-1',
                    'nombre': 'Pedro', 'apellido': 'Rojas'}
    nueva = reservar(numero='102', dias_hasta_entrada=1, noches=1, datos=otro_cliente)

    assert nueva.pk


def test_checkin_deja_la_reserva_en_curso(reservar, recepcionista):
    reserva = reservar(dias_hasta_entrada=0)          # llega hoy
    services.hacer_checkin(reserva.pk, recepcionista)

    reserva.refresh_from_db()
    assert reserva.estado.nombre == 'En curso'


def test_no_permite_checkin_antes_de_la_fecha_de_entrada(reservar, recepcionista):
    reserva = reservar(dias_hasta_entrada=2)

    with pytest.raises(ValidationError):
        services.hacer_checkin(reserva.pk, recepcionista)


def test_no_permite_checkout_sin_pago(reservar, recepcionista):
    reserva = reservar(dias_hasta_entrada=0)
    services.hacer_checkin(reserva.pk, recepcionista)

    with pytest.raises(ValidationError, match='pago'):
        services.hacer_checkout(reserva.pk, recepcionista)


def test_flujo_completo_checkin_pago_checkout(reservar, recepcionista):
    reserva = reservar(dias_hasta_entrada=0)

    services.hacer_checkin(reserva.pk, recepcionista)
    services.registrar_pago(reserva.pk, recepcionista)
    services.hacer_checkout(reserva.pk, recepcionista)

    reserva.refresh_from_db()
    assert reserva.estado.nombre == 'Finalizada'
    assert reserva.estado_pago == 'pagado'

    acciones = list(reserva.historial.values_list('accion', flat=True))
    assert 'Check-in realizado' in acciones
    assert 'Pago registrado' in acciones
    assert 'Check-out realizado' in acciones


def test_sugiere_combinacion_de_habitaciones_para_8_personas(roles, habitaciones, hoy):
    from datetime import timedelta
    entrada = hoy + timedelta(days=1)

    opciones = services.sugerir_combinaciones(entrada, entrada + timedelta(days=1), 8)

    mejor = {item['habitacion'].numero for item in opciones[0]['habitaciones']}
    assert mejor == {'301', '201'}
    assert sum(item['personas'] for item in opciones[0]['habitaciones']) == 8
