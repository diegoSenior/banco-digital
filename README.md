# NopalPay — Banca Digital Minimalista

> *"Tan segura que si intentan tocar tu lana, se espinan."*

**NopalPay** es una plataforma de banca digital dockerizada de extremo a extremo con identidad visual mexicana moderna. Permite gestionar cuentas bancarias con CLABE interbancaria, validar identidad mediante expedientes KYC, ejecutar transferencias internas instantáneas y envíos SPEI externos con atomicidad transaccional, pagar servicios, abonar saldo y exportar comprobantes oficiales en PDF, Excel y Word.

---

## 1. Identidad Visual y Stack Tecnológico

### Paleta de Diseño

| Rol Visual | Color | Código Hex | Uso en la Interfaz |
| :--- | :--- | :--- | :--- |
| **Fondo y Tarjetas** | Blanco Puro / Blanco Nieve | `#FFFFFF` / `#F8FAFC` | Superficies limpias, tarjetas minimalistas y alto espacio negativo. |
| **Bordes y Tipografía** | Gris Pizarra / Azul Oscuro | `#E2E8F0` / `#0F172A` | Contornos suaves, títulos y cifras tabulares de alto contraste. |
| **Identidad Institucional** | **Verde Nopal** | `#15803D` (hover `#166534`) | Botones principales, logotipo SVG geométrico, ingresos (`+`) y estatus `VERIFICADA`. |
| **Alertas y Cargos** | **Rojo Alerta** | `#DC2626` | Cargos salientes (`-`), avisos de cuenta `PENDIENTE` y errores de validación. |

### Stack Tecnológico Completo

| Capa | Tecnología | Función en NopalPay |
| :--- | :--- | :--- |
| **Backend API** | Python 3.11 + FastAPI | API REST tipada, validación Pydantic v2, ciclo `lifespan`, `BackgroundTasks` y servicio de estáticos. |
| **Base de Datos** | PostgreSQL 16 | Persistencia con precisión `DECIMAL(12,2)`, restricciones `CHECK` y bloqueo pesimista `SELECT ... FOR UPDATE`. |
| **Infraestructura** | Docker & Docker Compose v2 | Orquestación reproducible de 3 contenedores (`db`, `adminer`, `app`) con *healthchecks* y volúmenes. |
| **Gestor de BD** | Adminer | Interfaz web ligera en puerto `8080` para inspección de tablas, índices y datos semilla. |
| **Frontend Web** | HTML5 + Tailwind CSS + JavaScript | Panel bancario único minimalista, menú lateral desplegable (*drawer*), protección anti-doble clic y descargas con `Blob`. |
| **Reportes PDF** | `fpdf2` | Estado de cuenta institucional con nopal vectorial y tickets individuales con sello digital SHA-256. |
| **Reportes Excel** | `openpyxl` | Libros `.xlsx` formateados en verde nopal con desglose de ingresos/egresos y totales. |
| **Reportes Word** | `python-docx` | Constancias bancarias oficiales `.docx` con datos del titular, CLABE, KYC y sello electrónico. |
| **Pruebas API** | Postman (Colección v2.1) | Suite automatizada de flujo normal (*Happy Path*) y pruebas de seguridad (*Cliente Tóxico*). |
| **Pruebas de Carga** | Grafana k6 | Simulación concurrente de usuarios virtuales para validar latencia `p(95) < 500ms` e integridad transaccional. |

---

## 2. Guía de Despliegue Rápido y Cuentas de Prueba

### Despliegue con Docker Compose

```bash
# 1. Posicionarse en la raíz del proyecto
cd banco-digital

# 2. (Opcional si aún no existe .env) Copiar el archivo de variables de ejemplo
cp .env.example .env

# 3. Construir e iniciar todos los servicios en segundo plano
docker compose up -d --build

# 4. Verificar que los 3 contenedores estén activos y db esté healthy
docker compose ps
```

### Verificación de Salud y Accesos

```bash
# Comprobar salud de la API y conexión real con PostgreSQL (SELECT 1)
curl http://localhost:8000/api/health
# Respuesta esperada: {"status":"ok","banco":"NopalPay"}
```

| Servicio | URL de Acceso | Descripción |
| :--- | :--- | :--- |
| **App Web NopalPay** | `http://localhost:8000` | Interfaz bancaria minimalista (Login, Registro, Panel, Menú lateral). |
| **Swagger UI (OpenAPI)** | `http://localhost:8000/docs` | Documentación interactiva y pruebas directas de endpoints. |
| **Health Check** | `http://localhost:8000/api/health` | Diagnóstico de estado de FastAPI y PostgreSQL 16. |
| **Adminer** | `http://localhost:8080` | Sistema: `PostgreSQL` \| Servidor: `db` \| Usuario: `nopalpay` \| BD: `nopalpay_db`. |

### Cuentas Semilla Precargadas

Todas las cuentas de prueba comparten la contraseña universal **`Demo1234!`** y disponen de botones de acceso rápido en la pantalla de inicio de sesión:

| Titular | Correo Electrónico | Número de Cuenta | CLABE Interbancaria | Saldo Inicial | Estatus KYC |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Diego Rangel** | `diego@nopalpay.mx` | `1000000001` | `012180001000000001` | `$15,000.00` | `VERIFICADA` |
| **Melisa Zetina** | `melisa@nopalpay.mx` | `1000000002` | `012180001000000002` | `$5,000.00` | `PENDIENTE` |
| **Alma Suárez** | `alma@nopalpay.mx` | `1000000003` | `012180001000000003` | `$8,500.00` | `VERIFICADA` |

---

## 3. Arquitectura del Sistema

### Diagrama 1 — Arquitectura de Contenedores

```mermaid
graph TD
    NAV["Navegador Web (Cliente)"] -->|HTTP / Fetch + JWT| APP["Contenedor app: FastAPI + Uvicorn (Puerto 8000)"]
    PM["Postman (Pruebas Funcionales)"] -->|HTTP JSON / Multipart| APP
    K6["Grafana k6 (Carga y Concurrencia)"] -->|HTTP Concurrente| APP

    APP -->|SQLAlchemy Pool + psycopg2| DB["Contenedor db: PostgreSQL 16 (Puerto 5432)"]
    APP -->|Guarda y lee expedientes| KYC["Volumen Persistente ./uploads -> /app/uploads"]
    APP -->|Sirve HTML, CSS y JS| FE["Volumen ./frontend -> /app/frontend"]

    QA["Operador / QA"] -->|HTTP Puerto 8080| ADM["Contenedor adminer: Adminer UI (Puerto 8080)"]
    ADM -->|TCP 5432| DB
    DB -->|Datos persistentes| PG["Volumen Docker pgdata"]
```

### Diagrama 2 — Modelo Entidad-Relación

```mermaid
erDiagram
    usuarios {
        SERIAL id PK "Llave primaria autoincremental"
        VARCHAR nombre_completo "VARCHAR(150) NOT NULL"
        VARCHAR email UK "VARCHAR(255) UNIQUE NOT NULL"
        VARCHAR password_hash "VARCHAR(255) NOT NULL (bcrypt directo)"
        VARCHAR numero_cuenta UK "VARCHAR(10) UNIQUE NOT NULL"
        VARCHAR clabe UK "VARCHAR(18) UNIQUE NOT NULL"
        DECIMAL saldo "DECIMAL(12,2) NOT NULL DEFAULT 0.00 CHECK >= 0"
        VARCHAR estado_kyc "VARCHAR(20) PENDIENTE o VERIFICADA"
        VARCHAR documento_ruta "VARCHAR(255) NULL (Auditoría KYC)"
        TIMESTAMP creado_en "DEFAULT CURRENT_TIMESTAMP (Auditoría)"
    }

    movimientos {
        SERIAL id PK "Llave primaria autoincremental"
        VARCHAR folio UK "VARCHAR(36) UNIQUE NOT NULL (NP-XXXXXXXX)"
        VARCHAR tipo "TRANSFERENCIA_INTERNA | TRANSFERENCIA_SPEI | PAGO_SERVICIO | DEPOSITO"
        INT cuenta_origen_id FK "REFERENCES usuarios(id) NULL"
        INT cuenta_destino_id FK "REFERENCES usuarios(id) NULL"
        VARCHAR cuenta_destino_externa "VARCHAR(20) NULL (Cuenta SPEI o Referencia)"
        VARCHAR beneficiario_nombre "VARCHAR(120) NULL"
        DECIMAL monto "DECIMAL(12,2) NOT NULL CHECK > 0"
        VARCHAR concepto "VARCHAR(150) NULL"
        TIMESTAMP creado_en "DEFAULT CURRENT_TIMESTAMP (Auditoría)"
    }

    usuarios ||--o{ movimientos : "cuenta_origen_id (emisor)"
    usuarios ||--o{ movimientos : "cuenta_destino_id (receptor)"
```

### Diagrama 3 — Secuencia de Transferencia Atómica y Validación KYC

```mermaid
sequenceDiagram
    actor U as Usuario Autenticado
    participant API as FastAPI (/api/transferencias)
    participant DB as PostgreSQL 16
    participant BG as BackgroundTasks (Comprobante)

    U->>API: POST /api/transferencias (Bearer JWT, cuenta_destino, monto, concepto)
    API->>API: Valida token JWT, formato 10-18 dígitos y monto Decimal estricto

    alt Cuenta en estado PENDIENTE y monto > $1,000.00 MXN
        API-->>U: HTTP 403 Forbidden ("Cuenta no verificada: sube tu identificación...")
    else Autotransferencia o formato inválido
        API-->>U: HTTP 400 Bad Request
    else Validaciones iniciales correctas
        API->>DB: BEGIN + SELECT ... FOR UPDATE ORDER BY id ASC + populate_existing()
        DB-->>API: Bloqueo pesimista adquirido sobre cuentas involucradas

        alt Saldo insuficiente (saldo < monto)
            API->>DB: ROLLBACK
            API-->>U: HTTP 400 Bad Request ("Saldo insuficiente")
        else Saldo suficiente
            API->>DB: UPDATE usuarios (descuenta emisor; acredita receptor si es interna)
            API->>DB: INSERT INTO movimientos (folio NP-XXXXXXXX, tipo, monto)
            API->>DB: COMMIT
            API-->>BG: Envía comprobante HTML/texto (try/except con log en consola)
            API-->>U: HTTP 201 Created (folio, nuevo_saldo)
            U->>API: GET /api/movimientos/{folio}/ticket.pdf (Bearer JWT)
            API->>DB: Verifica propiedad del folio (emisor o receptor)
            API-->>U: HTTP 200 OK (application/pdf con sello digital SHA-256)
        end
    end
```

---

## 4. Blindaje de Seguridad ("Pruebas Cliente Tóxico") y Evidencias QA

### Controles de Seguridad Implementados

| Riesgo / Caso Tóxico | Control Implementado en NopalPay | Comportamiento Verificado |
| :--- | :--- | :--- |
| **Imprecisión monetaria (punto flotante)** | Validación estricta con `Decimal` (`_validar_monto_decimal`) vía `str` + columnas `DECIMAL(12,2)` en PostgreSQL. | Rechaza más de 2 decimales, valores booleanos o `NaN` (`HTTP 422`). |
| **Concurrencia y doble clic** | Bloqueo inmediato de botones en UI (`"Procesando..."`) + bloqueo pesimista `SELECT ... FOR UPDATE` ordenado por `id` con `.populate_existing()`. | Cero condiciones de carrera y cero saldos negativos bajo carga simultánea. |
| **Restricción KYC por monto** | Validación de `estado_kyc == "PENDIENTE"` antes y después del bloqueo transaccional cuando `monto > $1,000.00 MXN`. | Bloqueo estricto con `HTTP 403 Forbidden`. |
| **Autotransferencias y destinos inválidos** | Comprobación de identidad entre emisor/receptor y regex `^\d{10,18}$` rechazando letras o longitudes menores. | Rechazo controlado con `HTTP 400 Bad Request`. |
| **Subida de ejecutables `.exe` en KYC** | Validación de extensión (`.jpg`, `.jpeg`, `.png`, `.pdf`), tamaño máximo de `5 MB` (`HTTP 413`), *magic bytes* reales y prevención de *path traversal*. | Bloqueo de ejecutables disfrazados con `HTTP 400 Bad Request`. |
| **Acceso sin autenticación o a folios ajenos** | Dependencia `get_current_user` (JWT HS256) y verificación de pertenencia en `ticket.pdf` y `kyc/document`. | `HTTP 401` sin token válido / `HTTP 403` sobre folios de terceros. |

### Cómo Ejecutar las Pruebas Automatizadas

#### 1. Colección de Postman
1. Abre Postman e importa el archivo [postman/NopalPay.postman_collection.json](postman/NopalPay.postman_collection.json).
2. Confirma que la variable de colección `base_url` tenga el valor `http://localhost:8000`.
3. Ejecuta la colección completa con **Run collection** (primero `01 - Flujo Normal (Happy Path)` y luego `02 - Pruebas Cliente Tóxico (Seguridad y Validaciones)`).
4. Resultado verificado: **`38/38` aserciones aprobadas, `0` fallos y `0` errores**.

#### 2. Pruebas de Carga y Concurrencia con k6
Con los contenedores arriba (`docker compose up -d`), ejecuta desde la raíz del repositorio:

```bash
k6 run k6/load_test.js
```

El script [k6/load_test.js](k6/load_test.js) ejecuta `15` usuarios virtuales concurrentes durante `20s` realizando login, consulta de saldo (`GET /api/me`) y transferencias simultáneas bidireccionales entre Diego y Alma (`SELECT ... FOR UPDATE`):
- **Aserciones (`checks`):** `100.00%` (`5,876 / 5,876`).
- **Tasa de error HTTP (`http_req_failed`):** `0.00%` (`0 / 2,358` peticiones).
- **Latencia `p(95)`:** `106.17ms` (umbral `< 500ms`).
- **Integridad:** `errores_500 = 0`, `saldos_negativos = 0` y `fugas_integridad = 0` tras `1,169` iteraciones concurrentes.

### Evidencias Visuales y Archivos de Respaldo

- **Bitácora completa de k6:** [docs/evidencias/k6_resultados.txt](docs/evidencias/k6_resultados.txt)
- **Muestras descargadas en PDF:**
  - [Estado de Cuenta Digital (PDF)](docs/evidencias/Estado_Cuenta.pdf)
  - [Ticket Transferencia Interna NopalPay (PDF)](docs/evidencias/Transferencia_Ticket.pdf)
  - [Ticket Transferencia SPEI Externa (PDF)](docs/evidencias/Transferencia_Extenerna.Ticket.pdf)
  - [Ticket Pago de Servicio CFE (PDF)](docs/evidencias/Pago_Servicio_Ticket.pdf)

![Pruebas Automatizadas Postman](docs/evidencias/postman_tests.png)

![Pruebas de Carga y Concurrencia k6](docs/evidencias/k6_carga.png)
