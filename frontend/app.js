/**
 * Lógica principal del frontend de NopalPay.
 * Maneja sesión JWT, drawer lateral, transferencias universales, servicios, recargas, KYC y descargas Blob.
 */

(() => {
  "use strict";

  const CLAVE_TOKEN = "nopalpay_token";
  const MAX_KYC_BYTES = 5 * 1024 * 1024;

  // Estado en memoria del usuario autenticado
  let usuarioActual = null;

  // Vistas y alertas
  const vistaAcceso = document.getElementById("vista-acceso");
  const vistaPanel = document.getElementById("vista-panel");
  const alertaAcceso = document.getElementById("alerta-acceso");
  const alertaPanel = document.getElementById("alerta-panel");

  // Acceso (Login / Registro / Botones Demo)
  const tabLogin = document.getElementById("tab-login");
  const tabRegistro = document.getElementById("tab-registro");
  const formLogin = document.getElementById("form-login");
  const formRegistro = document.getElementById("form-registro");
  const inputLoginEmail = document.getElementById("login-email");
  const inputLoginPassword = document.getElementById("login-password");
  const inputRegNombre = document.getElementById("reg-nombre");
  const inputRegEmail = document.getElementById("reg-email");
  const inputRegPassword = document.getElementById("reg-password");
  const btnLogin = document.getElementById("btn-login");
  const btnRegistro = document.getElementById("btn-registro");
  const btnDemoDiego = document.getElementById("btn-demo-diego");
  const btnDemoMelisa = document.getElementById("btn-demo-melisa");
  const btnDemoAlma = document.getElementById("btn-demo-alma");

  // Drawer y barra superior
  const drawerMenu = document.getElementById("drawer-menu");
  const drawerBackdrop = document.getElementById("drawer-backdrop");
  const btnAbrirDrawer = document.getElementById("btn-abrir-drawer");
  const btnCerrarDrawer = document.getElementById("btn-cerrar-drawer");
  const saludoTitular = document.getElementById("saludo-titular");
  const saludoMovil = document.getElementById("saludo-movil");
  const btnCerrarSesion = document.getElementById("btn-cerrar-sesion");

  // Resumen de cuenta
  const seccionResumen = document.getElementById("seccion-resumen");
  const saldoDisponible = document.getElementById("saldo-disponible");
  const badgeKyc = document.getElementById("badge-kyc");
  const textoCuenta = document.getElementById("texto-cuenta");
  const textoClabe = document.getElementById("texto-clabe");
  const btnDescargarPdf = document.getElementById("btn-descargar-pdf");

  // KYC (solo visible si estado_kyc === "PENDIENTE")
  const seccionKycPendiente = document.getElementById("seccion-kyc-pendiente");
  const formKyc = document.getElementById("form-kyc");
  const inputKycArchivo = document.getElementById("kyc-archivo");
  const btnSubirKyc = document.getElementById("btn-subir-kyc");

  // Transferencias
  const seccionTransferir = document.getElementById("seccion-transferir");
  const formTransferencia = document.getElementById("form-transferencia");
  const inputTxDestino = document.getElementById("tx-destino");
  const inputTxBeneficiario = document.getElementById("tx-beneficiario");
  const inputTxMonto = document.getElementById("tx-monto");
  const inputTxConcepto = document.getElementById("tx-concepto");
  const btnTransferir = document.getElementById("btn-transferir");

  // Pago de servicios
  const seccionServicios = document.getElementById("seccion-servicios");
  const formServicios = document.getElementById("form-servicios");
  const selectSrvTipo = document.getElementById("srv-tipo");
  const inputSrvReferencia = document.getElementById("srv-referencia");
  const inputSrvMonto = document.getElementById("srv-monto");
  const btnPagarServicio = document.getElementById("btn-pagar-servicio");

  // Depósitos / Recargas
  const seccionDepositos = document.getElementById("seccion-depositos");
  const formDeposito = document.getElementById("form-deposito");
  const inputDepMonto = document.getElementById("dep-monto");
  const inputDepConcepto = document.getElementById("dep-concepto");
  const btnDepositar = document.getElementById("btn-depositar");

  // Historial y modal de ayuda
  const tablaMovimientos = document.getElementById("tabla-movimientos");
  const contadorMovimientos = document.getElementById("contador-movimientos");
  const modalAyuda = document.getElementById("modal-ayuda");
  const btnCerrarAyuda = document.getElementById("btn-cerrar-ayuda");
  const btnEntendidoAyuda = document.getElementById("btn-entendido-ayuda");

  const formateadorMoneda = new Intl.NumberFormat("es-MX", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  /** Formatea un valor numérico en pesos mexicanos ($15,000.00 MXN). */
  function formatearMXN(valor) {
    return `$${formateadorMoneda.format(Number(valor || 0))} MXN`;
  }

  /** Formatea fecha ISO estrictamente en zona horaria oficial de Ciudad de México (CDMX). */
  function formatearFecha(fechaIso) {
    if (!fechaIso) return "-";
    const texto = String(fechaIso).trim();
    // Si por alguna razón llega una fecha sin zona horaria, se interpreta como UTC
    const tieneZona = /(?:Z|[+-]\d{2}:\d{2})$/i.test(texto);
    const fecha = new Date(tieneZona ? texto : `${texto}Z`);
    if (Number.isNaN(fecha.getTime())) return texto;

    const partes = new Intl.DateTimeFormat("es-MX", {
      timeZone: "America/Mexico_City",
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).formatToParts(fecha);

    const mapa = Object.fromEntries(partes.map((p) => [p.type, p.value]));
    return `${mapa.day}/${mapa.month}/${mapa.year} ${mapa.hour}:${mapa.minute}:${mapa.second}`;
  }

  /** Muestra alertas en texto seguro; opcionalmente agrega botón de Descargar Ticket PDF. */
  function mostrarAlerta(elemento, tipo, mensaje, folioTicket = "") {
    elemento.replaceChildren();
    elemento.className = "rounded-xl px-4 py-3 text-sm mb-5";
    if (!mensaje) {
      elemento.classList.add("hidden");
      return;
    }

    elemento.classList.add(tipo === "exito" ? "alerta-exito" : "alerta-error");
    const contenedor = document.createElement("div");
    contenedor.className = "flex flex-wrap items-center justify-between gap-3";

    const texto = document.createElement("span");
    texto.textContent = mensaje;
    contenedor.appendChild(texto);

    if (folioTicket) {
      const btnTicket = document.createElement("button");
      btnTicket.type = "button";
      btnTicket.className =
        "bg-[#15803D] hover:bg-[#166534] text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition cursor-pointer shrink-0";
      btnTicket.textContent = "Descargar Ticket PDF";
      btnTicket.addEventListener("click", () => {
        descargarTicketFolio(folioTicket, btnTicket);
      });
      contenedor.appendChild(btnTicket);
    }

    elemento.appendChild(contenedor);
  }

  function limpiarAlertas() {
    mostrarAlerta(alertaAcceso, "error", "");
    mostrarAlerta(alertaPanel, "error", "");
  }

  /** Alterna mostrar / ocultar contraseña con cambio de ícono de ojo. */
  function inicializarBotonesOjoPassword() {
    document.querySelectorAll(".btn-ojo-password").forEach((boton) => {
      boton.addEventListener("click", () => {
        const inputId = boton.dataset.togglePassword;
        const input = document.getElementById(inputId);
        if (!input) return;

        const mostrar = input.type === "password";
        input.type = mostrar ? "text" : "password";

        const svg = boton.querySelector("svg");
        if (!svg) return;
        if (mostrar) {
          svg.innerHTML =
            '<path stroke-linecap="round" stroke-linejoin="round" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M3 3l18 18" />';
        } else {
          svg.innerHTML =
            '<path stroke-linecap="round" stroke-linejoin="round" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /><circle cx="12" cy="12" r="3" />';
        }
      });
    });
  }

  /** Alterna entre las pestañas de Iniciar Sesión y Abrir Cuenta. */
  function cambiarTabAcceso(tab) {
    limpiarAlertas();
    const esLogin = tab === "login";
    tabLogin.classList.toggle("activa", esLogin);
    tabLogin.setAttribute("aria-selected", String(esLogin));
    tabRegistro.classList.toggle("activa", !esLogin);
    tabRegistro.setAttribute("aria-selected", String(!esLogin));
    formLogin.classList.toggle("hidden", !esLogin);
    formRegistro.classList.toggle("hidden", esLogin);
  }

  function mostrarVistaAcceso(mensajeError = "") {
    usuarioActual = null;
    cerrarDrawer();
    cerrarModalAyuda();
    vistaPanel.classList.add("hidden");
    vistaAcceso.classList.remove("hidden");
    if (mensajeError) {
      mostrarAlerta(alertaAcceso, "error", mensajeError);
    }
  }

  function mostrarVistaPanel() {
    vistaAcceso.classList.add("hidden");
    vistaPanel.classList.remove("hidden");
  }

  function obtenerToken() {
    return localStorage.getItem(CLAVE_TOKEN);
  }

  function guardarToken(token) {
    localStorage.setItem(CLAVE_TOKEN, token);
  }

  function cerrarSesion(mensaje = "") {
    localStorage.removeItem(CLAVE_TOKEN);
    formTransferencia.reset();
    formServicios.reset();
    formDeposito.reset();
    formKyc.reset();
    mostrarVistaAcceso(mensaje);
  }

  /** Control del menú lateral desplegable (Drawer). */
  function abrirDrawer() {
    drawerBackdrop.classList.remove("hidden");
    drawerMenu.classList.remove("drawer-cerrado");
    drawerMenu.classList.add("drawer-abierto");
  }

  function cerrarDrawer() {
    drawerMenu.classList.remove("drawer-abierto");
    drawerMenu.classList.add("drawer-cerrado");
    drawerBackdrop.classList.add("hidden");
  }

  function abrirModalAyuda() {
    modalAyuda.classList.remove("hidden");
  }

  function cerrarModalAyuda() {
    modalAyuda.classList.add("hidden");
  }

  function enfocarSeccion(seccion, inputFocus = null) {
    if (!seccion) return;
    seccion.scrollIntoView({ behavior: "smooth", block: "center" });
    seccion.classList.add("seccion-destacada");
    setTimeout(() => seccion.classList.remove("seccion-destacada"), 1200);
    if (inputFocus) {
      setTimeout(() => inputFocus.focus(), 250);
    }
  }

  /** Protección anti-doble clic para botones durante peticiones al servidor. */
  async function ejecutarConBloqueo(boton, textoProcesando, accion) {
    if (!boton || boton.disabled) return;
    const textoOriginal = boton.textContent;
    boton.disabled = true;
    boton.textContent = textoProcesando;
    try {
      await accion();
    } finally {
      boton.disabled = false;
      boton.textContent = textoOriginal;
    }
  }

  /** Extrae mensajes de error en español desde respuestas del backend. */
  async function extraerMensajeError(respuesta, mensajePorDefecto) {
    try {
      const cuerpo = await respuesta.json();
      if (Array.isArray(cuerpo?.errores) && cuerpo.errores.length > 0) {
        const detalles = cuerpo.errores
          .map((item) => item?.mensaje || item?.campo)
          .filter(Boolean)
          .join(" ");
        return detalles || cuerpo.detail || mensajePorDefecto;
      }
      if (typeof cuerpo?.detail === "string" && cuerpo.detail.trim()) {
        return cuerpo.detail;
      }
    } catch (_err) {
      // Ignora cuerpos no JSON
    }
    return mensajePorDefecto;
  }

  /** Fetch con Bearer JWT y redirección automática al login en HTTP 401. */
  async function fetchAutenticado(url, opciones = {}) {
    const token = obtenerToken();
    if (!token) {
      cerrarSesion("Inicia sesión para continuar.");
      throw new Error("NO_TOKEN");
    }

    const headers = new Headers(opciones.headers || {});
    headers.set("Authorization", `Bearer ${token}`);

    const respuesta = await fetch(url, { ...opciones, headers });
    if (respuesta.status === 401) {
      cerrarSesion("Tu sesión expiró o es inválida. Inicia sesión nuevamente.");
      throw new Error("SESION_EXPIRADA");
    }
    return respuesta;
  }

  /** Renderiza los datos del titular, visibilidad KYC e historial de movimientos. */
  function renderizarPanel(datos) {
    usuarioActual = datos;
    saludoTitular.textContent = datos.nombre_completo;
    saludoMovil.textContent = `Titular: ${datos.nombre_completo}`;
    saldoDisponible.textContent = formatearMXN(datos.saldo);
    textoCuenta.textContent = datos.numero_cuenta;
    textoClabe.textContent = datos.clabe;

    const verificada = datos.estado_kyc === "VERIFICADA";
    badgeKyc.className = "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold transition";
    if (verificada) {
      badgeKyc.classList.add("insignia-verificada", "cursor-pointer", "hover:opacity-85");
      badgeKyc.textContent = datos.documento_ruta ? "VERIFICADA • Ver documento" : "VERIFICADA";
      badgeKyc.title = "Haz clic para consultar tu expediente KYC";
      // Oculta completamente el recuadro de subida KYC cuando ya está verificada
      seccionKycPendiente.classList.add("hidden");
    } else {
      badgeKyc.classList.add("insignia-pendiente", "cursor-pointer");
      badgeKyc.textContent = "PENDIENTE • Límite $1,000 MXN por envío";
      badgeKyc.title = "Haz clic para subir tu identificación oficial";
      seccionKycPendiente.classList.remove("hidden");
    }

    renderizarMovimientos(datos.movimientos || []);
    mostrarVistaPanel();
  }

  /** Renderiza la tabla de movimientos con botón individual Ticket PDF en cada fila. */
  function renderizarMovimientos(movimientos) {
    tablaMovimientos.replaceChildren();
    contadorMovimientos.textContent = `${movimientos.length} ${
      movimientos.length === 1 ? "movimiento" : "movimientos"
    }`;

    if (movimientos.length === 0) {
      const filaVacia = document.createElement("tr");
      const celda = document.createElement("td");
      celda.colSpan = 5;
      celda.className = "py-8 px-6 text-center text-slate-400";
      celda.textContent = "Aún no tienes movimientos registrados.";
      filaVacia.appendChild(celda);
      tablaMovimientos.appendChild(filaVacia);
      return;
    }

    for (const mov of movimientos) {
      const fila = document.createElement("tr");
      fila.className = "hover:bg-[#F8FAFC] transition-colors";

      // Folio
      const tdFolio = document.createElement("td");
      tdFolio.className = "py-3.5 px-6 font-mono text-xs font-semibold text-slate-700 whitespace-nowrap";
      tdFolio.textContent = mov.folio;

      // Concepto y contraparte / destino
      const tdConcepto = document.createElement("td");
      tdConcepto.className = "py-3.5 px-6";
      const pConcepto = document.createElement("p");
      pConcepto.className = "font-medium text-[#0F172A]";
      pConcepto.textContent = mov.concepto || "Operación NopalPay";

      const pDetalle = document.createElement("p");
      pDetalle.className = "text-xs text-slate-500 mt-0.5";
      if (mov.tipo_operacion === "DEPOSITO") {
        pDetalle.textContent = "Abono en cuenta propia";
      } else if (mov.tipo_operacion === "PAGO_SERVICIO") {
        pDetalle.textContent = `Servicio: ${mov.contraparte_nombre || "Servicio"} (Ref. ${mov.contraparte_cuenta || "-"})`;
      } else if (mov.tipo_operacion === "TRANSFERENCIA_SPEI") {
        pDetalle.textContent = `SPEI a: ${mov.beneficiario_nombre || "Beneficiario"} (${mov.contraparte_cuenta || "-"})`;
      } else {
        const prefijo = mov.es_ingreso ? "De" : "Para";
        pDetalle.textContent = `${prefijo}: ${mov.contraparte_nombre || "NopalPay"}`;
      }
      tdConcepto.append(pConcepto, pDetalle);

      // Fecha / Hora
      const tdFecha = document.createElement("td");
      tdFecha.className = "py-3.5 px-6 text-xs text-slate-500 whitespace-nowrap";
      tdFecha.textContent = formatearFecha(mov.creado_en);

      // Monto (+ verde en ingresos, - rojo en egresos)
      const tdMonto = document.createElement("td");
      const esIngreso = Boolean(mov.es_ingreso);
      tdMonto.className = `py-3.5 px-6 text-right font-semibold whitespace-nowrap numeros-tabulares ${
        esIngreso ? "monto-ingreso" : "monto-cargo"
      }`;
      const signo = esIngreso ? "+" : "-";
      tdMonto.textContent = `${signo}$${formateadorMoneda.format(Number(mov.monto || 0))}`;

      // Botón Ticket PDF por movimiento
      const tdTicket = document.createElement("td");
      tdTicket.className = "py-3.5 px-6 text-right whitespace-nowrap";
      const btnTicket = document.createElement("button");
      btnTicket.type = "button";
      btnTicket.className =
        "text-xs font-semibold text-[#15803D] hover:text-[#166534] bg-[#F8FAFC] hover:bg-[#F0FDF4] border border-[#E2E8F0] rounded-lg px-2.5 py-1.5 transition cursor-pointer";
      btnTicket.textContent = "Ticket PDF";
      btnTicket.addEventListener("click", () => {
        descargarTicketFolio(mov.folio, btnTicket);
      });
      tdTicket.appendChild(btnTicket);

      fila.append(tdFolio, tdConcepto, tdFecha, tdMonto, tdTicket);
      tablaMovimientos.appendChild(fila);
    }
  }

  /** Consulta GET /api/me y actualiza la pantalla completa. */
  async function cargarPerfil(silencioso = false) {
    try {
      const resp = await fetchAutenticado("/api/me");
      if (!resp.ok) {
        const msg = await extraerMensajeError(resp, "No fue posible cargar tu información bancaria.");
        mostrarAlerta(alertaPanel, "error", msg);
        return;
      }
      const datos = await resp.json();
      renderizarPanel(datos);
    } catch (error) {
      if (error.message === "NO_TOKEN" || error.message === "SESION_EXPIRADA") return;
      if (!silencioso) {
        mostrarAlerta(alertaPanel, "error", "Error de conexión al consultar tu cuenta.");
      } else {
        cerrarSesion();
      }
    }
  }

  /** Copia cuenta o CLABE al portapapeles con confirmación visual. */
  async function copiarAlPortapapeles(boton, tipoCampo) {
    if (!usuarioActual) return;
    const valor = tipoCampo === "clabe" ? usuarioActual.clabe : usuarioActual.numero_cuenta;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(valor);
      } else {
        const area = document.createElement("textarea");
        area.value = valor;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        document.body.removeChild(area);
      }
      const textoPrevio = boton.textContent;
      boton.textContent = "¡Copiado!";
      setTimeout(() => {
        boton.textContent = textoPrevio;
      }, 1800);
    } catch (_err) {
      mostrarAlerta(alertaPanel, "error", "No se pudo copiar al portapapeles.");
    }
  }

  /** Descarga o abre en nueva pestaña un archivo protegido con JWT mediante Blob. */
  async function manejarArchivoProtegido({ url, modo, nombreArchivo, boton, textoProcesando, mostrarExito = true }) {
    await ejecutarConBloqueo(boton, textoProcesando, async () => {
      try {
        const resp = await fetchAutenticado(url);
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "No fue posible obtener el documento solicitado.");
          mostrarAlerta(alertaPanel, "error", msg);
          return;
        }

        const blob = await resp.blob();
        const blobUrl = URL.createObjectURL(blob);

        if (modo === "descargar") {
          const enlace = document.createElement("a");
          enlace.href = blobUrl;
          enlace.download = nombreArchivo;
          document.body.appendChild(enlace);
          enlace.click();
          document.body.removeChild(enlace);
          setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
          if (mostrarExito) {
            mostrarAlerta(alertaPanel, "exito", `Archivo ${nombreArchivo} descargado correctamente.`);
          }
        } else {
          const ventana = window.open(blobUrl, "_blank", "noopener,noreferrer");
          if (!ventana) {
            const enlace = document.createElement("a");
            enlace.href = blobUrl;
            enlace.download = nombreArchivo;
            document.body.appendChild(enlace);
            enlace.click();
            document.body.removeChild(enlace);
          }
          setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
        }
      } catch (error) {
        if (error.message === "NO_TOKEN" || error.message === "SESION_EXPIRADA") return;
        mostrarAlerta(alertaPanel, "error", "Error de red al obtener el archivo.");
      }
    });
  }

  /** Descarga el ticket individual en PDF de un folio específico. */
  async function descargarTicketFolio(folio, boton = null) {
    const btnTemporal = boton || btnDescargarPdf;
    await manejarArchivoProtegido({
      url: `/api/movimientos/${encodeURIComponent(folio)}/ticket.pdf`,
      modo: "descargar",
      nombreArchivo: `ticket-${folio}.pdf`,
      boton: btnTemporal,
      textoProcesando: "Descargando...",
      mostrarExito: false,
    });
  }

  // ==================== EVENTOS DE ACCESO ====================

  inicializarBotonesOjoPassword();

  tabLogin.addEventListener("click", () => cambiarTabAcceso("login"));
  tabRegistro.addEventListener("click", () => cambiarTabAcceso("registro"));

  btnDemoDiego.addEventListener("click", () => {
    cambiarTabAcceso("login");
    inputLoginEmail.value = "diego@nopalpay.mx";
    inputLoginPassword.value = "Demo1234!";
  });

  btnDemoMelisa.addEventListener("click", () => {
    cambiarTabAcceso("login");
    inputLoginEmail.value = "melisa@nopalpay.mx";
    inputLoginPassword.value = "Demo1234!";
  });

  btnDemoAlma.addEventListener("click", () => {
    cambiarTabAcceso("login");
    inputLoginEmail.value = "alma@nopalpay.mx";
    inputLoginPassword.value = "Demo1234!";
  });

  formLogin.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarAlerta(alertaAcceso, "error", "");

    const email = inputLoginEmail.value.trim();
    const password = inputLoginPassword.value;
    if (!email || !password) {
      mostrarAlerta(alertaAcceso, "error", "Ingresa tu correo electrónico y contraseña.");
      return;
    }

    await ejecutarConBloqueo(btnLogin, "Procesando...", async () => {
      try {
        const resp = await fetch("/api/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password }),
        });
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "Credenciales incorrectas.");
          mostrarAlerta(alertaAcceso, "error", msg);
          return;
        }
        const data = await resp.json();
        guardarToken(data.access_token);
        formLogin.reset();
        await cargarPerfil();
      } catch (_err) {
        mostrarAlerta(alertaAcceso, "error", "No fue posible conectar con el servidor.");
      }
    });
  });

  formRegistro.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarAlerta(alertaAcceso, "error", "");

    const nombre_completo = inputRegNombre.value.trim();
    const email = inputRegEmail.value.trim();
    const password = inputRegPassword.value;

    if (nombre_completo.length < 2) {
      mostrarAlerta(alertaAcceso, "error", "Ingresa tu nombre completo (mínimo 2 caracteres).");
      return;
    }
    if (!email) {
      mostrarAlerta(alertaAcceso, "error", "Ingresa un correo electrónico válido.");
      return;
    }
    if (password.length < 8) {
      mostrarAlerta(alertaAcceso, "error", "La contraseña debe tener al menos 8 caracteres.");
      return;
    }

    await ejecutarConBloqueo(btnRegistro, "Procesando...", async () => {
      try {
        const resp = await fetch("/api/auth/register", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ nombre_completo, email, password }),
        });
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "No se pudo completar el registro.");
          mostrarAlerta(alertaAcceso, "error", msg);
          return;
        }
        const data = await resp.json();
        guardarToken(data.access_token);
        formRegistro.reset();
        await cargarPerfil();
        mostrarAlerta(alertaPanel, "exito", "¡Cuenta creada! Recibiste $1,000.00 MXN de bono de bienvenida.");
      } catch (_err) {
        mostrarAlerta(alertaAcceso, "error", "No fue posible conectar con el servidor.");
      }
    });
  });

  // ==================== EVENTOS DEL DRAWER Y AYUDA ====================

  btnAbrirDrawer.addEventListener("click", abrirDrawer);
  btnCerrarDrawer.addEventListener("click", cerrarDrawer);
  drawerBackdrop.addEventListener("click", cerrarDrawer);

  btnCerrarAyuda.addEventListener("click", cerrarModalAyuda);
  btnEntendidoAyuda.addEventListener("click", cerrarModalAyuda);
  modalAyuda.addEventListener("click", (evento) => {
    if (evento.target === modalAyuda) cerrarModalAyuda();
  });

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") {
      cerrarDrawer();
      cerrarModalAyuda();
    }
  });

  async function abrirExpedienteKyc(boton = null) {
    if (usuarioActual?.estado_kyc === "PENDIENTE") {
      enfocarSeccion(seccionKycPendiente, inputKycArchivo);
    } else if (usuarioActual?.documento_ruta) {
      await manejarArchivoProtegido({
        url: "/api/kyc/document",
        modo: "ver",
        nombreArchivo: usuarioActual.documento_ruta,
        boton: boton || badgeKyc,
        textoProcesando: "Abriendo...",
      });
    } else {
      mostrarAlerta(
        alertaPanel,
        "exito",
        "Tu cuenta ya está VERIFICADA de origen y no requiere documento adicional."
      );
    }
  }

  badgeKyc.addEventListener("click", () => abrirExpedienteKyc(badgeKyc));

  document.querySelectorAll(".nav-drawer").forEach((item) => {
    item.addEventListener("click", async () => {
      const destino = item.dataset.nav;
      cerrarDrawer();

      if (destino === "resumen") {
        enfocarSeccion(seccionResumen);
      } else if (destino === "transferir") {
        enfocarSeccion(seccionTransferir, inputTxDestino);
      } else if (destino === "servicios") {
        enfocarSeccion(seccionServicios, inputSrvReferencia);
      } else if (destino === "depositos") {
        enfocarSeccion(seccionDepositos, inputDepMonto);
      } else if (destino === "expediente") {
        await abrirExpedienteKyc(item);
      } else if (destino === "estado-cuenta") {
        const cuenta = usuarioActual?.numero_cuenta || "nopalpay";
        await manejarArchivoProtegido({
          url: "/api/reportes/estado-cuenta.pdf",
          modo: "descargar",
          nombreArchivo: `estado-cuenta-${cuenta}.pdf`,
          boton: btnDescargarPdf,
          textoProcesando: "Generando PDF...",
        });
      } else if (destino === "exportar-excel") {
        const cuenta = usuarioActual?.numero_cuenta || "nopalpay";
        await manejarArchivoProtegido({
          url: "/api/reportes/movimientos.xlsx",
          modo: "descargar",
          nombreArchivo: `movimientos-${cuenta}.xlsx`,
          boton: item,
          textoProcesando: "Exportando...",
        });
      } else if (destino === "constancia-word") {
        const cuenta = usuarioActual?.numero_cuenta || "nopalpay";
        await manejarArchivoProtegido({
          url: "/api/reportes/constancia.docx",
          modo: "descargar",
          nombreArchivo: `constancia-${cuenta}.docx`,
          boton: item,
          textoProcesando: "Generando Word...",
        });
      } else if (destino === "ayuda") {
        abrirModalAyuda();
      } else if (destino === "logout") {
        cerrarSesion();
      }
    });
  });

  // ==================== EVENTOS BANCARIOS ====================

  btnCerrarSesion.addEventListener("click", () => cerrarSesion());

  document.querySelectorAll(".btn-copiar").forEach((boton) => {
    boton.addEventListener("click", () => {
      copiarAlPortapapeles(boton, boton.dataset.copiar);
    });
  });

  // Transferencias (internas y SPEI externas)
  formTransferencia.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarAlerta(alertaPanel, "error", "");

    const cuenta_destino = inputTxDestino.value.trim().replace(/\s+/g, "");
    const beneficiario = inputTxBeneficiario.value.trim() || null;
    const montoTexto = inputTxMonto.value.trim();
    const concepto = inputTxConcepto.value.trim() || "Transferencia NopalPay";

    if (!/^\d{10,18}$/.test(cuenta_destino)) {
      mostrarAlerta(
        alertaPanel,
        "error",
        "Ingresa una cuenta, tarjeta o CLABE válida de entre 10 y 18 dígitos numéricos."
      );
      return;
    }
    const montoNum = Number(montoTexto);
    if (!montoTexto || Number.isNaN(montoNum) || montoNum <= 0) {
      mostrarAlerta(alertaPanel, "error", "Ingresa un monto válido mayor a $0.00 MXN.");
      return;
    }

    await ejecutarConBloqueo(btnTransferir, "Procesando...", async () => {
      try {
        const resp = await fetchAutenticado("/api/transferencias", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            cuenta_destino,
            beneficiario,
            monto: montoTexto,
            concepto,
          }),
        });
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "No fue posible completar la transferencia.");
          mostrarAlerta(alertaPanel, "error", msg);
          return;
        }
        const data = await resp.json();
        saldoDisponible.textContent = formatearMXN(data.nuevo_saldo);
        formTransferencia.reset();
        await cargarPerfil();
        mostrarAlerta(
          alertaPanel,
          "exito",
          `${data.mensaje} • Folio ${data.folio} por ${formatearMXN(data.monto)}.`,
          data.folio
        );
      } catch (error) {
        if (error.message === "NO_TOKEN" || error.message === "SESION_EXPIRADA") return;
        mostrarAlerta(alertaPanel, "error", "Error de conexión al enviar la transferencia.");
      }
    });
  });

  // Pago de Servicios
  formServicios.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarAlerta(alertaPanel, "error", "");

    const servicio = selectSrvTipo.value;
    const referencia = inputSrvReferencia.value.trim().replace(/\s+/g, "");
    const montoTexto = inputSrvMonto.value.trim();

    if (referencia.length < 8 || referencia.length > 20) {
      mostrarAlerta(alertaPanel, "error", "La referencia debe tener entre 8 y 20 caracteres.");
      return;
    }
    const montoNum = Number(montoTexto);
    if (!montoTexto || Number.isNaN(montoNum) || montoNum <= 0) {
      mostrarAlerta(alertaPanel, "error", "Ingresa un monto válido mayor a $0.00 MXN.");
      return;
    }

    await ejecutarConBloqueo(btnPagarServicio, "Procesando...", async () => {
      try {
        const resp = await fetchAutenticado("/api/servicios/pagar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            servicio,
            referencia,
            monto: montoTexto,
          }),
        });
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "No fue posible pagar el servicio.");
          mostrarAlerta(alertaPanel, "error", msg);
          return;
        }
        const data = await resp.json();
        saldoDisponible.textContent = formatearMXN(data.nuevo_saldo);
        formServicios.reset();
        await cargarPerfil();
        mostrarAlerta(
          alertaPanel,
          "exito",
          `${data.mensaje} • Folio ${data.folio} por ${formatearMXN(data.monto)}.`,
          data.folio
        );
      } catch (error) {
        if (error.message === "NO_TOKEN" || error.message === "SESION_EXPIRADA") return;
        mostrarAlerta(alertaPanel, "error", "Error de conexión al pagar el servicio.");
      }
    });
  });

  // Abono / Recarga de Saldo
  formDeposito.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarAlerta(alertaPanel, "error", "");

    const montoTexto = inputDepMonto.value.trim();
    const concepto = inputDepConcepto.value.trim() || "Depósito / Recarga NopalPay";
    const montoNum = Number(montoTexto);

    if (!montoTexto || Number.isNaN(montoNum) || montoNum < 1 || montoNum > 50000) {
      mostrarAlerta(alertaPanel, "error", "El monto de recarga debe estar entre $1.00 y $50,000.00 MXN.");
      return;
    }

    await ejecutarConBloqueo(btnDepositar, "Procesando...", async () => {
      try {
        const resp = await fetchAutenticado("/api/depositos", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            monto: montoTexto,
            concepto,
          }),
        });
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "No fue posible abonar el saldo.");
          mostrarAlerta(alertaPanel, "error", msg);
          return;
        }
        const data = await resp.json();
        saldoDisponible.textContent = formatearMXN(data.nuevo_saldo);
        formDeposito.reset();
        await cargarPerfil();
        mostrarAlerta(
          alertaPanel,
          "exito",
          `${data.mensaje} • Folio ${data.folio} por ${formatearMXN(data.monto)}.`,
          data.folio
        );
      } catch (error) {
        if (error.message === "NO_TOKEN" || error.message === "SESION_EXPIRADA") return;
        mostrarAlerta(alertaPanel, "error", "Error de conexión al procesar la recarga.");
      }
    });
  });

  // Subida KYC
  formKyc.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarAlerta(alertaPanel, "error", "");

    const archivo = inputKycArchivo.files?.[0];
    if (!archivo) {
      mostrarAlerta(alertaPanel, "error", "Selecciona un archivo JPG, PNG o PDF antes de subir.");
      return;
    }
    if (archivo.size > MAX_KYC_BYTES) {
      mostrarAlerta(alertaPanel, "error", "El archivo supera el límite permitido de 5 MB.");
      return;
    }

    const formData = new FormData();
    formData.append("file", archivo);

    await ejecutarConBloqueo(btnSubirKyc, "Procesando...", async () => {
      try {
        const resp = await fetchAutenticado("/api/kyc/upload", {
          method: "POST",
          body: formData,
        });
        if (!resp.ok) {
          const msg = await extraerMensajeError(resp, "No fue posible verificar tu documento.");
          mostrarAlerta(alertaPanel, "error", msg);
          return;
        }
        formKyc.reset();
        await cargarPerfil();
        mostrarAlerta(
          alertaPanel,
          "exito",
          "¡Identificación verificada! Tu cuenta ya opera sin el límite de $1,000.00 MXN."
        );
      } catch (error) {
        if (error.message === "NO_TOKEN" || error.message === "SESION_EXPIRADA") return;
        mostrarAlerta(alertaPanel, "error", "Error de conexión al subir tu identificación.");
      }
    });
  });

  // Estado de Cuenta PDF
  btnDescargarPdf.addEventListener("click", async () => {
    const cuenta = usuarioActual?.numero_cuenta || "nopalpay";
    await manejarArchivoProtegido({
      url: "/api/reportes/estado-cuenta.pdf",
      modo: "descargar",
      nombreArchivo: `estado-cuenta-${cuenta}.pdf`,
      boton: btnDescargarPdf,
      textoProcesando: "Generando PDF...",
    });
  });

  // ==================== ARRANQUE INICIAL ====================

  (async function iniciarApp() {
    if (obtenerToken()) {
      await cargarPerfil(true);
    } else {
      mostrarVistaAcceso();
    }
  })();
})();
