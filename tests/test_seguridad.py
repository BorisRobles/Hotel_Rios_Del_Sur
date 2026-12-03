"""
Pruebas de integración de los controles de seguridad (OWASP):
control de acceso, autenticación, CSRF, métodos HTTP e inyección.
"""

import pytest
from django.test import Client
from django.urls import reverse

pytestmark = [pytest.mark.seguridad, pytest.mark.integracion, pytest.mark.django_db]

CLAVE = 'Clave.Segura.2026'


# ---------- A01: Control de acceso ----------

def test_panel_exige_iniciar_sesion(client, roles):
    respuesta = client.get(reverse('inicio_panel'))

    assert respuesta.status_code == 302
    assert reverse('login') in respuesta.url


def test_recepcionista_no_puede_agregar_habitaciones(client, recepcionista):
    client.force_login(recepcionista)

    respuesta = client.get(reverse('agregar_habitacion'))
    assert respuesta.status_code == 403


def test_recepcionista_no_puede_entrar_a_gestion_de_personal(client, recepcionista):
    client.force_login(recepcionista)

    respuesta = client.get(reverse('lista_personal'))
    assert respuesta.status_code == 403


def test_administrador_no_crea_reservas_desde_el_panel(client, administrador):
    client.force_login(administrador)

    respuesta = client.get(reverse('panel_disponibilidad'))
    assert respuesta.status_code == 403


def test_administrador_no_puede_desactivar_a_otro_administrador(
        client, administrador, otro_administrador):
    client.force_login(administrador)

    respuesta = client.post(
        reverse('cambiar_estado_recepcionista', args=[otro_administrador.pk])
    )

    otro_administrador.refresh_from_db()
    assert respuesta.status_code == 403
    assert otro_administrador.is_active


def test_administrador_principal_si_puede_desactivar_administradores(
        client, admin_principal, otro_administrador):
    client.force_login(admin_principal)

    client.post(reverse('cambiar_estado_recepcionista', args=[otro_administrador.pk]))

    otro_administrador.refresh_from_db()
    assert not otro_administrador.is_active


def test_nueva_cuenta_no_puede_recibir_rol_de_superusuario(client, administrador):
    from django.contrib.auth.models import User
    client.force_login(administrador)

    client.post(reverse('lista_personal'), {
        'username': 'intruso', 'first_name': 'Ana', 'last_name': 'Soto',
        'rol': 'superusuario',            # valor manipulado
        'password1': 'Otra.Clave.2026', 'password2': 'Otra.Clave.2026',
    })

    assert not User.objects.filter(username='intruso').exists()


# ---------- A07: Autenticación ----------

def test_login_se_bloquea_tras_3_intentos_fallidos(client, recepcionista):
    for _ in range(3):
        client.post(reverse('login'), {'username': 'recepcion1', 'password': 'mala'})

    # Incluso con la contraseña correcta, queda bloqueado
    respuesta = client.post(reverse('login'), {'username': 'recepcion1', 'password': CLAVE})

    assert respuesta.status_code == 200
    assert 'Demasiados intentos fallidos' in respuesta.content.decode()
    assert '_auth_user_id' not in client.session


def test_login_correcto_entra_al_panel(client, recepcionista):
    respuesta = client.post(reverse('login'), {'username': 'recepcion1', 'password': CLAVE})

    assert respuesta.status_code == 302
    assert respuesta.url == reverse('inicio_panel')


# ---------- A03: Inyección ----------

def test_inyeccion_sql_en_login_no_permite_entrar(client, recepcionista):
    respuesta = client.post(reverse('login'), {
        'username': "' OR '1'='1", 'password': "' OR '1'='1",
    })

    assert respuesta.status_code == 200
    assert '_auth_user_id' not in client.session


# ---------- CSRF y métodos HTTP ----------

def test_formulario_sin_token_csrf_es_rechazado(recepcionista):
    cliente_estricto = Client(enforce_csrf_checks=True)

    respuesta = cliente_estricto.post(
        reverse('login'), {'username': 'recepcion1', 'password': CLAVE}
    )
    assert respuesta.status_code == 403


def test_acciones_de_recepcion_no_aceptan_get(client, recepcionista, reservar):
    reserva = reservar(dias_hasta_entrada=0)
    client.force_login(recepcionista)

    respuesta = client.get(reverse('checkin_reserva', args=[reserva.pk]))
    assert respuesta.status_code == 405


# ---------- Mi reserva (consulta del cliente) ----------

def test_mi_reserva_exige_codigo_y_rut_correctos(client, reservar):
    reserva = reservar()

    respuesta = client.post(reverse('mi_reserva'), {
        'codigo': reserva.codigo_reserva, 'documento': '11.111.111-1',  # RUT ajeno
    })

    assert 'No encontramos una reserva' in respuesta.content.decode()
    assert 'mi_reserva_id' not in client.session


def test_mi_reserva_con_datos_correctos_muestra_la_reserva(client, reservar):
    reserva = reservar()

    client.post(reverse('mi_reserva'), {
        'codigo': reserva.codigo_reserva, 'documento': '28.288.288-4',
    })
    respuesta = client.get(reverse('mi_reserva'))

    assert reserva.codigo_reserva in respuesta.content.decode()
