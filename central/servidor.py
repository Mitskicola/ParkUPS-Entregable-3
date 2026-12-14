
import argparse
import json
import os
import random
import socket
import threading
import time

import psycopg

from comun.protocolo import enviar_tcp, recibir_tcp, enviar_udp


ocupacion = {"A": 0, "B": 0, "C": 0}
capacidad = {"A": 10, "B": 20, "C": 10}

bloqueadas = set()
vehiculos = {}
clientes_panel = set()
garitas = {}

secuencia = 0
lock = threading.Lock()
udp_servidor = None
PERDIDA = 0.0
INTERVALO_INACTIVIDAD = 6


def conectar_db():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "db"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "parkups"),
        user=os.getenv("DB_USER", "parkups"),
        password=os.getenv("DB_PASSWORD", "parkups123")
    )


def registrar_evento(mensaje, resultado, motivo=None):
    for intento in range(10):
        try:
            with conectar_db() as conexion:
                with conexion.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO eventos
                        (placa, evento, zona, garita, resultado, motivo)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            mensaje.get("placa") or "DESCONOCIDA",
                            mensaje.get("evento") or "DESCONOCIDO",
                            mensaje.get("zona") or "DESCONOCIDA",
                            mensaje.get("garita"),
                            resultado,
                            motivo
                        )
                    )
            return
        except psycopg.Error as error:
            print("Error guardando evento en PostgreSQL:", error)
            time.sleep(2)

    print("No se pudo guardar el evento en la base de datos.")


def procesar_evento(mensaje):
    placa = mensaje.get("placa")
    tipo = mensaje.get("evento")
    zona = mensaje.get("zona")
    respuesta = None

    with lock:
        if not placa or zona not in ocupacion:
            respuesta = {"tipo": "NACK", "motivo": "Datos inválidos"}

        elif tipo == "ENTRADA":
            if zona in bloqueadas:
                respuesta = {"tipo": "NACK", "motivo": "Zona bloqueada"}

            elif ocupacion[zona] >= capacidad[zona]:
                respuesta = {"tipo": "NACK", "motivo": "Zona llena"}

            elif placa in vehiculos:
                respuesta = {"tipo": "NACK", "motivo": "Vehículo ya registrado"}

            else:
                vehiculos[placa] = zona
                ocupacion[zona] += 1
                respuesta = {"tipo": "ACK", "mensaje": "Evento aceptado"}

        elif tipo == "SALIDA":
            if placa not in vehiculos:
                respuesta = {
                    "tipo": "NACK",
                    "motivo": "No existe entrada previa"
                }

            elif vehiculos[placa] != zona:
                respuesta = {
                    "tipo": "NACK",
                    "motivo": "Zona incorrecta para la salida"
                }

            else:
                ocupacion[zona] -= 1
                del vehiculos[placa]
                respuesta = {"tipo": "ACK", "mensaje": "Evento aceptado"}

        else:
            respuesta = {
                "tipo": "NACK",
                "motivo": "Evento desconocido"
            }

    resultado = "ACEPTADO" if respuesta["tipo"] == "ACK" else "RECHAZADO"
    registrar_evento(mensaje, resultado, respuesta.get("motivo"))

    if respuesta["tipo"] == "ACK":
        publicar_estado()

    return respuesta


def obtener_estado():
    with lock:
        return {
            "tipo": "ESTADO",
            "ocupacion": ocupacion.copy(),
            "capacidad": capacidad.copy(),
            "bloqueadas": list(bloqueadas),
            "garitas": {
                nombre: datos["estado"]
                for nombre, datos in garitas.items()
            }
        }


def publicar_estado():
    global secuencia

    estado = obtener_estado()

    with lock:
        secuencia += 1
        estado["secuencia"] = secuencia
        destinatarios = list(clientes_panel)

    datos = json.dumps(estado).encode("utf-8")

    for destino in destinatarios:
        if random.random() >= PERDIDA:
            try:
                udp_servidor.sendto(datos, destino)
            except OSError:
                pass


def procesar_administracion(mensaje):
    tipo = mensaje.get("tipo")

    if tipo == "CONSULTAR":
        estado = obtener_estado()
        zona = mensaje.get("zona")

        if zona:
            if zona not in ocupacion:
                return {"tipo": "ERROR", "motivo": "Zona inválida"}

            return {
                "tipo": "ESTADO",
                "zona": zona,
                "ocupacion": estado["ocupacion"][zona],
                "capacidad": estado["capacidad"][zona]
            }

        return estado

    elif tipo == "CAPACIDAD":
        zona = mensaje.get("zona")
        nueva = mensaje.get("capacidad")

        with lock:
            if (
                zona not in capacidad
                or not isinstance(nueva, int)
                or isinstance(nueva, bool)
                or nueva < ocupacion.get(zona, 0)
            ):
                return {"tipo": "ERROR", "motivo": "Capacidad inválida"}

            capacidad[zona] = nueva

        publicar_estado()
        return {"tipo": "ACK", "mensaje": "Capacidad actualizada"}

    elif tipo in ("BLOQUEAR", "DESBLOQUEAR"):
        zona = mensaje.get("zona")

        with lock:
            if zona not in ocupacion:
                return {"tipo": "ERROR", "motivo": "Zona inválida"}

            if tipo == "BLOQUEAR":
                bloqueadas.add(zona)
            else:
                bloqueadas.discard(zona)

        publicar_estado()
        return {"tipo": "ACK", "mensaje": "Operación realizada"}

    elif tipo == "HISTORIAL":
        cantidad = mensaje.get("cantidad", 10)

        if (
            not isinstance(cantidad, int)
            or isinstance(cantidad, bool)
            or cantidad < 0
        ):
            return {"tipo": "ERROR", "motivo": "Cantidad inválida"}

        try:
            with conectar_db() as conexion:
                with conexion.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT placa, evento, zona, garita,
                               resultado, motivo, fecha
                        FROM eventos
                        ORDER BY id DESC
                        LIMIT %s
                        """,
                        (cantidad,)
                    )

                    registros = cursor.fetchall()

            return {
                "tipo": "HISTORIAL",
                "registros": [
                    {
                        "placa": fila[0],
                        "tipo": fila[1],
                        "zona": fila[2],
                        "garita": fila[3],
                        "resultado": fila[4],
                        "motivo": fila[5],
                        "fecha": fila[6].isoformat()
                    }
                    for fila in registros
                ]
            }

        except psycopg.Error as error:
            print("Error consultando historial:", error)
            return {"tipo": "ERROR", "motivo": "Error de base de datos"}

    return {"tipo": "ERROR", "motivo": "Comando desconocido"}


def atender_cliente(conn, direccion, servicio):
    print("Cliente conectado:", direccion, servicio)

    try:
        while True:
            mensaje = recibir_tcp(conn)

            if mensaje is None:
                break

            if servicio == "EVENTOS":
                if mensaje.get("tipo") == "EVENTO":
                    respuesta = procesar_evento(mensaje)
                else:
                    respuesta = {
                        "tipo": "ERROR",
                        "motivo": "Solo se permiten eventos en este puerto"
                    }
            else:
                respuesta = procesar_administracion(mensaje)

            enviar_tcp(conn, respuesta)

    except (ConnectionError, OSError, ValueError, json.JSONDecodeError) as error:
        print("Conexión finalizada:", error)

    finally:
        conn.close()
        print("Cliente desconectado:", direccion)


def iniciar_tcp(host, puerto, servicio):
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind((host, puerto))
    servidor.listen()

    print("TCP", servicio, "escuchando en", puerto)

    while True:
        conn, direccion = servidor.accept()

        threading.Thread(
            target=atender_cliente,
            args=(conn, direccion, servicio),
            daemon=True
        ).start()


def atender_udp():
    while True:
        try:
            datos, direccion = udp_servidor.recvfrom(65535)
            mensaje = json.loads(datos.decode("utf-8"))

            if mensaje.get("tipo") == "LATIDO":
                nombre = mensaje.get("garita")

                if nombre:
                    with lock:
                        garitas[nombre] = {
                            "estado": "ACTIVA",
                            "ultimo_latido": time.time()
                        }

            elif mensaje.get("tipo") == "SUSCRIBIR":
                with lock:
                    clientes_panel.add(direccion)

                enviar_udp(udp_servidor, obtener_estado(), direccion)

        except (OSError, ValueError, json.JSONDecodeError):
            continue


def verificar_garitas():
    while True:
        time.sleep(1)
        ahora = time.time()
        cambio = False

        with lock:
            for datos in garitas.values():
                if ahora - datos["ultimo_latido"] > INTERVALO_INACTIVIDAD:
                    if datos["estado"] != "INACTIVA":
                        datos["estado"] = "INACTIVA"
                        cambio = True

        if cambio:
            publicar_estado()


def iniciar_servidor(host, port_eventos, port_admin, port_udp, perdida):
    global udp_servidor, PERDIDA

    if not 0 <= perdida <= 1:
        raise ValueError("La pérdida UDP debe estar entre 0 y 1.")

    PERDIDA = perdida

    udp_servidor = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_servidor.bind((host, port_udp))

    print("================================")
    print("     SERVIDOR CENTRAL PARKUPS")
    print("================================")
    print("TCP eventos:", port_eventos)
    print("TCP administración:", port_admin)
    print("UDP:", port_udp)
    print("Pérdida UDP:", PERDIDA)

    threading.Thread(target=atender_udp, daemon=True).start()
    threading.Thread(target=verificar_garitas, daemon=True).start()

    threading.Thread(
        target=iniciar_tcp,
        args=(host, port_eventos, "EVENTOS"),
        daemon=True
    ).start()

    iniciar_tcp(host, port_admin, "ADMIN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor central ParkUPS")

    parser.add_argument("--host", default=os.getenv("CENTRAL_HOST", "0.0.0.0"))
    parser.add_argument(
        "--port-eventos",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_EVENTOS", "5000"))
    )
    parser.add_argument(
        "--port-admin",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_ADMIN", "5001"))
    )
    parser.add_argument(
        "--port-udp",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_UDP", "6000"))
    )
    parser.add_argument(
        "--perdida",
        type=float,
        default=float(os.getenv("PERDIDA", "0.0"))
    )

    args = parser.parse_args()

    iniciar_servidor(
        args.host,
        args.port_eventos,
        args.port_admin,
        args.port_udp,
        args.perdida
    )
