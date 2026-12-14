
import argparse
import json
import os
import socket
import time

from comun.protocolo import enviar_udp


def ejecutar(host, puerto):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("", 0))
    sock.settimeout(5)

    print("PANEL DE OCUPACION PARKUPS")
    print("Esperando actualizaciones UDP...")

    ultima_secuencia = 0
    ultima_suscripcion = 0

    while True:
        try:
            if time.time() - ultima_suscripcion >= 3:
                enviar_udp(
                    sock,
                    {"tipo": "SUSCRIBIR"},
                    (host, puerto)
                )
                ultima_suscripcion = time.time()
                print("Suscripción UDP enviada.")

            datos, direccion = sock.recvfrom(65535)
            estado = json.loads(datos.decode("utf-8"))

            secuencia = estado.get("secuencia", 0)

            if secuencia and secuencia <= ultima_secuencia:
                print("Mensaje repetido o fuera de orden. Descartado.")
                continue

            if secuencia:
                if ultima_secuencia and secuencia > ultima_secuencia + 1:
                    print("Se detectaron mensajes UDP perdidos.")

                ultima_secuencia = secuencia

            print("\n========== OCUPACION ==========")

            for zona in ["A", "B", "C"]:
                actual = estado["ocupacion"][zona]
                maximo = estado["capacidad"][zona]
                print(f"Zona {zona}: {actual}/{maximo} espacios ocupados")

            print("Zonas bloqueadas:", estado.get("bloqueadas", []))
            print("Estado de garitas:", estado.get("garitas", {}))
            print("Secuencia:", secuencia)
            print("==============================")

        except socket.timeout:
            print("Esperando actualización del servidor...")

        except (OSError, ValueError, KeyError) as error:
            print("Error:", error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--host",
        default=os.getenv("CENTRAL_HOST", "central")
    )
    parser.add_argument(
        "--port-udp",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_UDP", "6000"))
    )

    args = parser.parse_args()
    ejecutar(args.host, args.port_udp)
