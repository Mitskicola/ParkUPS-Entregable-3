
import json
import struct


def enviar_tcp(sock, mensaje):
    """Envía un mensaje JSON delimitado por longitud."""
    datos = json.dumps(mensaje).encode("utf-8")
    cabecera = struct.pack("!I", len(datos))
    sock.sendall(cabecera + datos)


def recibir_exactamente(sock, cantidad):
    """Recibe exactamente la cantidad de bytes indicada."""
    datos = b""

    while len(datos) < cantidad:
        parte = sock.recv(cantidad - len(datos))

        if not parte:
            return None

        datos += parte

    return datos


def recibir_tcp(sock):
    """Recibe un mensaje JSON mediante TCP."""
    cabecera = recibir_exactamente(sock, 4)

    if cabecera is None:
        return None

    longitud = struct.unpack("!I", cabecera)[0]

    datos = recibir_exactamente(sock, longitud)

    if datos is None:
        return None

    return json.loads(datos.decode("utf-8"))


def enviar_udp(sock, mensaje, destino):
    """Envía un mensaje JSON mediante UDP."""
    datos = json.dumps(mensaje).encode("utf-8")
    sock.sendto(datos, destino)


def recibir_udp(sock):
    """Recibe y decodifica un mensaje JSON mediante UDP."""
    datos, direccion = sock.recvfrom(65535)

    mensaje = json.loads(datos.decode("utf-8"))

    return mensaje, direccion
