
import argparse
import os
import socket

from comun.protocolo import enviar_tcp, recibir_tcp


def ejecutar(host, puerto):
    print("ADMINISTRACION PARKUPS")

    while True:
        comando = input(
            "\n1. Consultar\n2. Cambiar capacidad\n"
            "3. Bloquear zona\n4. Desbloquear zona\n"
            "5. Historial\n0. Salir\nOpcion: "
        )

        if comando == "0":
            break

        try:
            if comando == "1":
                zona = input("Zona (A/B/C o Enter para todas): ").upper()
                mensaje = {"tipo": "CONSULTAR", "zona": zona or None}

            elif comando == "2":
                zona = input("Zona: ").upper()
                capacidad = int(input("Nueva capacidad: "))
                mensaje = {
                    "tipo": "CAPACIDAD",
                    "zona": zona,
                    "capacidad": capacidad
                }

            elif comando in ("3", "4"):
                zona = input("Zona: ").upper()
                mensaje = {
                    "tipo": "BLOQUEAR" if comando == "3" else "DESBLOQUEAR",
                    "zona": zona
                }

            elif comando == "5":
                cantidad = int(input("Cantidad de registros: "))
                mensaje = {"tipo": "HISTORIAL", "cantidad": cantidad}

            else:
                print("Opcion invalida.")
                continue

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(10)
                sock.connect((host, puerto))
                enviar_tcp(sock, mensaje)
                respuesta = recibir_tcp(sock)

                print("\nRespuesta del servidor:")
                print(respuesta)

        except (OSError, ValueError) as error:
            print("Error de conexion:", error)

        except KeyboardInterrupt:
            print("\nAdministrador detenido.")
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--host",
        default=os.getenv("CENTRAL_HOST", "central")
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("CENTRAL_PORT_ADMIN", "5001"))
    )

    args = parser.parse_args()
    ejecutar(args.host, args.port)
