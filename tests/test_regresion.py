"""
Pruebas de regresión: una por cada hallazgo corregido (sección 9 del informe).
Si alguien vuelve a introducir el error, la prueba correspondiente falla.
"""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse

from reservas import services
from reservas.models import Reserva

pytestmark = [pytest.mark.regresion, pytest.mark.django_db]


def _formulario_reserva(entrada, salida, personas, **extra):
    datos = {
        'entrada': entrada.isoformat(), 'salida': salida.isoformat(),
        'personas': personas,
        'nombre': 'Ana', 'apellido': 'Soto', 'documento': '15.234.876-K',
        'telefono': '987654321', 'correo': 'ana@correo.cl',
    }
    datos.update(extra)
    return datos


# H-01: la confirmación mostraba la reserva a cualquiera que tuviera el código
def test_h01_confirmacion_no_visible_desde_otro_navegador(client, roles, habitaciones, hoy):
    entrada = hoy + timedelta(days=1)
    respuesta = client.post(
        reverse('reservar_habitacion', args=[habitaciones['102'].pk]),
        _formulario_reserva(entrada, entrada + timedelta(days=1), 1,
                            cliente_es_huesped='on'),
    )
    reserva = Reserva.objects.get()
    url_confirmacion = reverse('reserva_confirmada', args=[reserva.codigo_reserva])
    assert respuesta.url == url_confirmacion

    # Quien hizo la reserva sí la ve
    assert client.get(url_confirmacion).status_code == 200

    # Otra persona que solo conoce el código NO la ve: se le pide código + RUT
    otro_navegador = Client()
    respuesta_ajena = otro_navegador.get(url_confirmacion)
    assert respuesta_ajena.status_code == 302
    assert respuesta_ajena.url == reverse('mi_reserva')


# H-02: un cliente que ya había reservado no podía volver a reservar
def test_h02_cliente_frecuente_puede_volver_a_reservar(reservar, recepcionista, datos_cliente):
    primera = reservar(numero='102', dias_hasta_entrada=1)
    services.cancelar_reserva(primera.pk, recepcionista)

    # Mismo RUT, mismo nombre (aunque escrito distinto)
    datos = {**datos_cliente, 'nombre': 'natalia', 'apellido': 'Méndez'}
    segunda = reservar(numero='102', dias_hasta_entrada=1, datos=datos)

    assert segunda.cliente == primera.cliente


def test_h02_rut_registrado_con_otro_nombre_se_rechaza(reservar, datos_cliente):
    reservar(numero='102', dias_hasta_entrada=1)
    suplantacion = {**datos_cliente, 'nombre': 'Pedro', 'apellido': 'Soto'}

    with pytest.raises(ValidationError, match='otro nombre'):
        reservar(numero='201', dias_hasta_entrada=1, datos=suplantacion)


# H-03: la ocupación mostraba "Libre - llegada hoy" en una habitación reservada
def test_h03_habitacion_con_llegada_hoy_aparece_reservada(client, reservar, recepcionista):
    reservar(numero='101', dias_hasta_entrada=0)
    client.force_login(recepcionista)

    contenido = client.get(reverse('estado_habitaciones')).content.decode().lower()

    assert 'reservada - llega hoy' in contenido
    assert 'libre - llegada hoy' not in contenido


# H-04: reservar con la casilla "también se alojará" desmarcada daba error 500
def test_h04_reserva_sin_que_el_cliente_se_aloje_guarda_los_huespedes(
        client, roles, habitaciones, hoy):
    entrada = hoy + timedelta(days=1)
    respuesta = client.post(
        reverse('reservar_habitacion', args=[habitaciones['102'].pk]),
        _formulario_reserva(
            entrada, entrada + timedelta(days=1), 2,
            # sin 'cliente_es_huesped' => casilla desmarcada
            huesped_1_nombre='Pedro', huesped_1_apellido='Rojas',
            huesped_1_documento='7.654.321-6',
            huesped_2_nombre='Laura', huesped_2_apellido='Diaz',
            huesped_2_documento='22.222.222-2',
        ),
    )

    assert respuesta.status_code == 302           # antes: 500
    reserva = Reserva.objects.get()
    assert reserva.huespedes.count() == 2


# H-05: una reserva cancelada mostraba el pago como "Pendiente"
def test_h05_pago_de_reserva_cancelada_no_aparece_pendiente(reservar, recepcionista):
    reserva = reservar()
    services.cancelar_reserva(reserva.pk, recepcionista)

    reserva.refresh_from_db()
    assert reserva.estado_pago_mostrar() == 'No aplica'


# H-06: el menú público aparecía dentro del panel del personal
def test_h06_panel_no_muestra_el_menu_publico(client, recepcionista):
    client.force_login(recepcionista)

    contenido = client.get(reverse('inicio_panel')).content.decode()

    assert reverse('mi_reserva') not in contenido
    assert 'Cerrar sesión' in contenido
