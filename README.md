# PARKUPS – ENTREGABLE 3
## Servicios distribuidos con Docker y PostgreSQL

**Universidad Politécnica Salesiana**  
**Carrera:** Computación  
**Asignatura:** Sistemas Distribuidos  
**Periodo:** 2026–2027

## 1. Descripción del proyecto

ParkUPS es un sistema distribuido para gestionar un estacionamiento mediante servicios independientes que se comunican utilizando sockets TCP y UDP. En este entregable se incorporan contenedores Docker, orquestación con Docker Compose y persistencia de información mediante PostgreSQL.

## 2. Tecnologías utilizadas

- Python 3.12.
- Docker y Docker Compose.
- PostgreSQL 16.
- Sockets TCP y UDP.
- JSON para intercambio de mensajes.
- Red interna de Docker.
- Git y GitHub.

## 3. Arquitectura del sistema

El proyecto está compuesto por los siguientes servicios:

- **Central:** recibe eventos de las garitas, atiende solicitudes administrativas y distribuye actualizaciones UDP.
- **Garitas:** registran eventos del estacionamiento y envían información al servidor central.
- **Panel:** recibe actualizaciones UDP y muestra la ocupación de las zonas.
- **Admin:** permite consultar ocupación, modificar capacidades, bloquear zonas y consultar el historial.
- **Base de datos:** PostgreSQL almacena los registros históricos.
- **Módulo común:** contiene las funciones de comunicación compartidas.

## 4. Estructura del proyecto

```text
ParkUPS_E3/
├── admin/
│   ├── Dockerfile
│   └── admin.py
├── central/
│   ├── Dockerfile
│   └── servidor.py
├── comun/
│   └── protocolo.py
├── db/
│   └── init.sql
├── garita/
│   ├── Dockerfile
│   └── garita.py
├── panel/
│   ├── Dockerfile
│   └── panel.py
├── .dockerignore
├── .env.example
├── .gitignore
├── compose.yaml
├── Dockerfile.grande
├── requirements.txt
└── README.md
```

## 5. Comunicación y puertos

| Servicio | Protocolo | Puerto |
|---|---|---:|
| Garitas – Central | TCP interno | 5000 |
| Admin – Central | TCP | 5001 |
| Panel – Central | UDP | 6000 |
| Garitas – Central (latidos) | UDP interno | 6000 |

Solo se publican al equipo anfitrión los puertos 5001/TCP y 6000/UDP. Los demás servicios se comunican mediante la red interna de Docker.

## 6. Requisitos

- Docker Desktop instalado y en ejecución.
- Git instalado.
- Python 3.12 para ejecutar clientes externos.
- Puerto 5001/TCP y puerto 6000/UDP disponibles.

## 7. Configuración inicial

Clonar el repositorio:

```bash
git clone https://github.com/Mitskicola/ParkUPS-Entregable-2.git
cd ParkUPS-Entregable-2
```

Crear el archivo de configuración:

```powershell
Copy-Item .env.example .env
```

Editar `.env` y establecer una contraseña propia para `DB_PASSWORD`.

## 8. Despliegue con Docker Compose

Construir las imágenes e iniciar los servicios con tres garitas:

```bash
docker compose up -d --build --scale garita=3
```

Consultar el estado:

```bash
docker compose ps
```

Consultar los registros:

```bash
docker compose logs -f panel
```

Consultar el consumo de recursos:

```bash
docker stats --no-stream
```

## 9. Escalabilidad de las garitas

Para iniciar tres instancias:

```bash
docker compose up -d --scale garita=3
```

Para reducir a dos instancias:

```bash
docker compose up -d --scale garita=2
```

Las instancias se comunican con el servidor central mediante el nombre del servicio `central` dentro de la red Docker.

## 10. Cliente administrativo

Ejecutar el administrador bajo demanda dentro de Docker:

```bash
docker compose --profile herramientas run --rm admin
```

También es posible ejecutar el administrador desde el equipo anfitrión, fuera de Docker:

```bash
python -m admin.admin --host localhost --port 5001
```

El administrador permite consultar la ocupación, modificar capacidades, bloquear y desbloquear zonas y consultar el historial.

## 11. Panel de ocupación

Ejecutar el panel dentro de Docker:

```bash
docker compose logs -f panel
```

Para ejecutar un panel externo desde el equipo anfitrión:

```bash
python -m panel.panel --host localhost --port-udp 6000
```

El panel recibe actualizaciones UDP y permite observar la ocupación y el estado de las garitas.

## 12. Pruebas y mantenimiento

Reiniciar el servidor central:

```bash
docker compose restart central
```

Consultar registros de los servicios:

```bash
docker compose logs --since 2m central garita panel
```

Configurar pérdida de paquetes UDP mediante la variable `PERDIDA` del archivo `.env`. Para simular una pérdida del 20 %:

```text
PERDIDA=0.2
```

Aplicar el cambio recreando el servicio:

```bash
docker compose up -d --force-recreate central
```

Para restaurar el funcionamiento normal, establecer `PERDIDA=0.0` y recrear el servicio nuevamente.

## 13. Persistencia de datos

Los registros históricos se almacenan en PostgreSQL mediante un volumen nombrado `datos_parkups`.

Para detener los servicios sin eliminar los datos:

```bash
docker compose down
```

Para iniciar nuevamente:

```bash
docker compose up -d --scale garita=3
```

El historial se conserva mientras no se elimine el volumen.

## 14. Detener el sistema

```bash
docker compose down
```

**Importante:** no utilizar `docker compose down -v` si se desea conservar el historial almacenado.

## 15. Autor

**Darío Xavier Espín Coque**  
Universidad Politécnica Salesiana  
Carrera de Computación  
Asignatura: Sistemas Distribuidos