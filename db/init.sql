-- Esquema inicial de la base de datos para NopalPay

-- Tabla principal de usuarios y cuentas bancarias
CREATE TABLE IF NOT EXISTS usuarios (
    id SERIAL PRIMARY KEY,
    nombre_completo VARCHAR(150) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    numero_cuenta VARCHAR(10) UNIQUE NOT NULL,
    clabe VARCHAR(18) UNIQUE NOT NULL,
    saldo NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (saldo >= 0),
    estado_kyc VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE' CHECK (estado_kyc IN ('PENDIENTE', 'VERIFICADA')),
    documento_ruta VARCHAR(255) NULL,
    creado_en TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de movimientos: transferencias internas, SPEI externas, pago de servicios y depósitos
CREATE TABLE IF NOT EXISTS movimientos (
    id SERIAL PRIMARY KEY,
    folio VARCHAR(36) UNIQUE NOT NULL,
    tipo VARCHAR(30) NOT NULL DEFAULT 'TRANSFERENCIA_INTERNA' CHECK (
        tipo IN ('TRANSFERENCIA_INTERNA', 'TRANSFERENCIA_SPEI', 'PAGO_SERVICIO', 'DEPOSITO')
    ),
    cuenta_origen_id INT NULL REFERENCES usuarios(id),
    cuenta_destino_id INT NULL REFERENCES usuarios(id),
    cuenta_destino_externa VARCHAR(20) NULL,
    beneficiario_nombre VARCHAR(120) NULL,
    monto NUMERIC(12,2) NOT NULL CHECK (monto > 0),
    concepto VARCHAR(150),
    creado_en TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Índices para acelerar consultas por correo, cuenta y folios de movimientos
CREATE INDEX IF NOT EXISTS idx_movimientos_origen ON movimientos (cuenta_origen_id);
CREATE INDEX IF NOT EXISTS idx_movimientos_destino ON movimientos (cuenta_destino_id);

-- 3 cuentas semilla precargadas (contraseña en texto plano: Demo1234!)
INSERT INTO usuarios (
    nombre_completo,
    email,
    password_hash,
    numero_cuenta,
    clabe,
    saldo,
    estado_kyc
)
VALUES
    (
        'Diego Rangel',
        'diego@nopalpay.mx',
        '$2b$12$ZNtiO8McmFuuTeq.LeKu2OSkEQNCH5E77w.yVZqKyIA85.SP9saki',
        '1000000001',
        '012180001000000001',
        15000.00,
        'VERIFICADA'
    ),
    (
        'Melisa Zetina',
        'melisa@nopalpay.mx',
        '$2b$12$ZNtiO8McmFuuTeq.LeKu2OSkEQNCH5E77w.yVZqKyIA85.SP9saki',
        '1000000002',
        '012180001000000002',
        5000.00,
        'PENDIENTE'
    ),
    (
        'Alma Suárez',
        'alma@nopalpay.mx',
        '$2b$12$ZNtiO8McmFuuTeq.LeKu2OSkEQNCH5E77w.yVZqKyIA85.SP9saki',
        '1000000003',
        '012180001000000003',
        8500.00,
        'VERIFICADA'
    )
ON CONFLICT (email) DO NOTHING;
