/**
 * Prueba de carga y concurrencia con k6 para NopalPay.
 * Simula 15 usuarios virtuales concurrentes durante 20s ejecutando login,
 * consultas de saldo y transferencias simultáneas bidireccionales entre Diego y Alma
 * para validar ausencia de errores 500, p(95) < 500ms e integridad transaccional.
 */

import http from "k6/http";
import { check, sleep } from "k6";
import { Counter } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";

// Métricas personalizadas de integridad bancaria
const errores500 = new Counter("errores_500");
const saldosNegativos = new Counter("saldos_negativos");
const fugasIntegridad = new Counter("fugas_integridad");

// Token en memoria por cada Usuario Virtual (VU)
let vuToken = null;

export const options = {
  vus: 15,
  duration: "20s",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"],
    errores_500: ["count==0"],
    saldos_negativos: ["count==0"],
    fugas_integridad: ["count==0"],
    checks: ["rate>0.99"],
  },
};

function iniciarSesion(email, password) {
  const res = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email, password }),
    { headers: { "Content-Type": "application/json" } }
  );
  if (res.status >= 500) errores500.add(1);
  return res;
}

export function setup() {
  const health = http.get(`${BASE_URL}/api/health`);
  check(health, {
    "health check responde 200": (r) => r.status === 200,
  });

  const loginDiego = iniciarSesion("diego@nopalpay.mx", "Demo1234!");
  const loginAlma = iniciarSesion("alma@nopalpay.mx", "Demo1234!");

  const dBody = loginDiego.json();
  const aBody = loginAlma.json();

  const saldoDiego = Number(dBody.usuario.saldo);
  const saldoAlma = Number(aBody.usuario.saldo);

  return {
    saldoTotalInicial: Number((saldoDiego + saldoAlma).toFixed(2)),
  };
}

export default function () {
  const esDiego = __VU % 2 === 0;
  const email = esDiego ? "diego@nopalpay.mx" : "alma@nopalpay.mx";
  const cuentaDestino = esDiego ? "1000000003" : "1000000001";

  // 1. Login inicial por VU para evaluar autenticación bajo concurrencia
  if (!vuToken) {
    const resLogin = iniciarSesion(email, "Demo1234!");
    const okLogin = check(resLogin, {
      "login devuelve HTTP 200": (r) => r.status === 200,
      "login entrega access_token": (r) => Boolean(r.json("access_token")),
    });
    if (okLogin) {
      vuToken = resLogin.json("access_token");
    } else {
      sleep(0.2);
      return;
    }
  }

  const authHeaders = {
    Authorization: `Bearer ${vuToken}`,
    "Content-Type": "application/json",
  };

  // 2. Consulta de saldo y perfil (/api/me)
  const resMe = http.get(`${BASE_URL}/api/me`, { headers: authHeaders });
  if (resMe.status >= 500) errores500.add(1);

  check(resMe, {
    "GET /api/me responde 200": (r) => r.status === 200,
    "saldo consultado nunca es negativo": (r) => {
      const s = Number(r.json("saldo"));
      if (s < 0) saldosNegativos.add(1);
      return s >= 0;
    },
  });

  // 3. Transferencia concurrente bidireccional (bloqueo SELECT ... FOR UPDATE)
  const resTx = http.post(
    `${BASE_URL}/api/transferencias`,
    JSON.stringify({
      cuenta_destino: cuentaDestino,
      monto: 5.0,
      concepto: `Carga k6 VU-${__VU}`,
    }),
    { headers: authHeaders }
  );
  if (resTx.status >= 500) errores500.add(1);

  check(resTx, {
    "transferencia sin error 500": (r) => r.status < 500,
    "transferencia responde 201": (r) => r.status === 201,
    "nuevo saldo tras transferir >= 0": (r) => {
      const ns = Number(r.json("nuevo_saldo"));
      if (ns < 0) saldosNegativos.add(1);
      return ns >= 0;
    },
  });

  sleep(0.15);
}

export function teardown(data) {
  const loginDiego = iniciarSesion("diego@nopalpay.mx", "Demo1234!");
  const loginAlma = iniciarSesion("alma@nopalpay.mx", "Demo1234!");

  const saldoDiego = Number(loginDiego.json("usuario.saldo"));
  const saldoAlma = Number(loginAlma.json("usuario.saldo"));
  const sumaFinal = Number((saldoDiego + saldoAlma).toFixed(2));

  if (saldoDiego < 0 || saldoAlma < 0) {
    saldosNegativos.add(1);
  }
  if (Math.abs(sumaFinal - data.saldoTotalInicial) > 0.01) {
    fugasIntegridad.add(1);
  }

  console.log(
    `[k6 Teardown] Suma inicial: $${data.saldoTotalInicial.toFixed(2)} | Suma final: $${sumaFinal.toFixed(
      2
    )} (Diego: $${saldoDiego.toFixed(2)}, Alma: $${saldoAlma.toFixed(2)})`
  );
}
