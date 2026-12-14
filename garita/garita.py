
import argparse
import os
import random
import socket
import threading
import time

from comun.protocolo import enviar_tcp, recibir_tcp, enviar_udp


def generar_placa():
    letras = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    numeros = "0123456789"

    return (
        random.choice(letras)
        + random.choice(letras)
        + random.choice(letras)
        + "-"
        + "".join(random.choices(numeros, k=4))
    )


def enviar_latido(host, puerto, garita):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    while True:
        mensaje = {
            "tipo": "LATIDO",
            "garita": garita,
            "timestamp": time.time()
        }

        try:
            enviar_udp(sock, mensaje, (host, puerto))
        except OSError as error:
            print("Error enviando latido:", error)

        time.sleep(2)


def enviar_evento(host, puerto, mensaje):
    for intento in range(3):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(5)
                sock.connect((host, puerto))

                enviar_tcp(sock, mensaje)
                respuesta = recibir_tcp(sock)

                if respuesta:
                    return respuesta

        except (OSError, ValueError) as error:
            print("Error de conexión:", error)

        if intento < 2:
            print("Reintentando conexión...")
            time.sleep(2)

    return None


def ejecutar(args):
    vehiculos = []

    hilo = threading.Thread(
        target=enviar_latido,
        args=(args.host, args.port_udp, args.garita),
        daemon=True
    )
    hilo.start()

    print("================================")
    print("       GARITA PARKUPS")
    print("================================")
    print("Garita:", args.garita)
    print("Zona:", args.zona)
    print("Servidor:", args.host)
    print("Presiona Ctrl+C para detener.")

    try:
        while True:
            if not vehiculos or random.random() < 0.65:
                evento = "ENTRADA"
                placa = generar_placa()
            else:
                evento = "SALIDA"
                placa = random.choice(vehiculos)

            mensaje = {
                "tipo": "EVENTO",
                "evento": evento,
                "placa": placa,
                "zona": args.zona,
                "garita": args.garita,
                "vehiculo": random.choice([
                    "AUTO",
                    "MOTO",
                    "CAMIONETA"
                ]),
                "timestamp": time.time()
            }

            print("\nEnviando:", evento, placa)

            respuesta = enviar_evento(
                args.host,
                args.port_tcp,
                mensaje
            )

            if respuesta:
                print("Respuesta:", respuesta)

                if respuesta.get("tipo") == "ACK":
                    if evento == "ENTRADA":
                        vehiculos.append(placa)
                    elif placa in vehiculos:
                        vehiculos.remove(placa)
            else:
                print("No se pudo comunicar con el servidor.")

            time.sleep(args.tasa)

    except KeyboardInterrupt:
        print("\nGarita detenida.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Simulador de garita ParkUPS"
    )

    parser.add_argument(
        "--host",
        default=os.getenv("CENTRAL_HOST", "central")
    )
    parser.add_argument(
        "--port-tcp",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_EVENTOS", "5000"))
    )
    parser.add_argument(
        "--port-udp",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_UDP", "6000"))
    )
    parser.add_argument(
        "--garita",
        default=os.getenv("GARITA_ID", socket.gethostname())
    )
    parser.add_argument(
        "--zona",
        choices=["A", "B", "C"],
        default=os.getenv("GARITA_ZONA", "A")
    )
    parser.add_argument(
        "--tasa",
        type=float,
        default=float(os.getenv("GARITA_TASA", "5"))
    )

    args = parser.parse_args()
    ejecutar(args)
