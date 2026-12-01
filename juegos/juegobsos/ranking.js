/* Cliente del ranking online. Lo usan index.html y ranking.html.
 * Sin créditos en config.js no hace nada: el juego sigue funcionando. */
(function () {
  "use strict";

  const cfg = window.PYM_CONFIG || {};
  const base = String(cfg.supabaseUrl || "").replace(/\/+$/, "");
  const key = String(cfg.supabaseAnonKey || "");
  const configurado = !!(base && key);
  const pushVapidPublicKey = String(cfg.pushVapidPublicKey || "");

  const ID_KEY = "pym-bso-jugador-id";
  const ALIAS_KEY = "pym-bso-alias";
  const LIMITE = 24;
  let tokenPartida = null;

  function leer(clave) {
    try { return localStorage.getItem(clave) || ""; } catch (e) { return ""; }
  }
  function escribir(clave, valor) {
    try { localStorage.setItem(clave, valor); } catch (e) {}
  }

  function playerId() {
    let id = leer(ID_KEY);
    if (!id) {
      id = (window.crypto && crypto.randomUUID)
        ? crypto.randomUUID()
        : "p-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
      escribir(ID_KEY, id);
    }
    return id;
  }

  function aliasGuardado() {
    return leer(ALIAS_KEY).slice(0, LIMITE);
  }

  function normalizarAlias(valor) {
    return String(valor || "").replace(/\s+/g, " ").trim().slice(0, LIMITE);
  }

  // Día en hora de España, mismo criterio que ranking() y poles_diarias().
  function fechaMadrid() {
    try {
      return new Intl.DateTimeFormat("en-CA", {
        timeZone: "Europe/Madrid", year: "numeric", month: "2-digit", day: "2-digit"
      }).format(new Date());
    } catch (e) {
      return new Date().toISOString().slice(0, 10);
    }
  }

  async function rpc(nombre, parametros) {
    const respuesta = await fetch(base + "/rest/v1/rpc/" + nombre, {
      method: "POST",
      headers: {
        apikey: key,
        Authorization: "Bearer " + key,
        "Content-Type": "application/json"
      },
      body: JSON.stringify(parametros || {})
    });
    // PostgREST responde 204 sin cuerpo a las funciones que devuelven void.
    const texto = await respuesta.text();
    let datos = null;
    if (texto) {
      try { datos = JSON.parse(texto); } catch (e) { datos = null; }
    }
    if (!respuesta.ok) {
      const detalle = (datos && (datos.message || datos.details)) || texto || ("Error " + respuesta.status);
      throw new Error(detalle);
    }
    return datos;
  }

  // Se llama al pulsar «Dale al play». Si falla, el juego sigue funcionando.
  async function iniciarToken() {
    tokenPartida = null;
    if (!configurado) return null;
    try {
      tokenPartida = await rpc("emitir_token", {});
      return tokenPartida;
    } catch (e) {
      return null;
    }
  }

  // Se llama al terminar la décima respuesta, aunque no se envíe la puntuación.
  // No consume el token: el envío posterior sigue necesitándolo.
  async function partidaTerminada() {
    if (!configurado || !tokenPartida) return;
    try {
      await rpc("registrar_partida_terminada", { p_token: tokenPartida });
    } catch (e) {}
  }

  async function enviar(datos) {
    datos = datos || {};
    if (!configurado) {
      return { ok: false, mensaje: "El ranking todavía no está disponible." };
    }
    const alias = normalizarAlias(datos && datos.alias);
    if (!alias) {
      return { ok: false, mensaje: "Escribe un alias para salir en el ranking." };
    }
    const token = datos.token || tokenPartida;
    if (!token) {
      return { ok: false, mensaje: "Vuelve a pulsar «Dale al play» para abrir una partida." };
    }
    try {
      const id = await rpc("registrar_puntuacion", {
        p_jugador_id: playerId(),
        p_alias: alias,
        p_puntos: Number(datos.puntos) || 0,
        p_aciertos: Number(datos.aciertos) || 0,
        p_token: token,
        p_detalles: datos.detalles || []
      });
      tokenPartida = null;
      escribir(ALIAS_KEY, alias);
      // Si hay push activo, el alias de la suscripción debe seguir al del ranking.
      // Se hace en segundo plano para no retrasar ni condicionar el guardado de puntos.
      sincronizarAliasPush(alias);
      // null = la partida no ha mejorado la marca de hoy y no entra en ranking.
      return {
        ok: true,
        partida: id == null ? null : Number(id),
        mensaje: id == null
          ? "No supera tu mejor marca de hoy; no hay nuevo puesto."
          : "¡Nueva marca guardada! Mira la tarjeta de abajo 👇"
      };
    } catch (e) {
      return { ok: false, mensaje: "No se pudo enviar: " + e.message };
    }
  }

  async function cargar(periodo, fecha) {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return rpc("ranking", { p_periodo: periodo, p_fecha: fecha || null });
  }

  async function puesto(alias, periodo, fecha) {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    const filas = await rpc("puesto_de", {
      p_alias: normalizarAlias(alias),
      p_periodo: periodo || "diario",
      p_fecha: fecha || null
    });
    return Array.isArray(filas) && filas.length ? filas[0] : null;
  }

  async function periodosDisponibles(periodo) {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return rpc("periodos_disponibles", { p_periodo: periodo || "diario" });
  }

  async function cargarInsignias() {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return rpc("ranking_insignias", {});
  }

  async function puestoInsignias(alias) {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    const filas = await rpc("puesto_de_insignias", {
      p_alias: normalizarAlias(alias)
    });
    return Array.isArray(filas) && filas.length ? filas[0] : null;
  }

  async function cargarPoles() {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return rpc("ranking_poles", {});
  }

  async function puestoPoles(alias) {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    const filas = await rpc("puesto_de_poles", {
      p_alias: normalizarAlias(alias)
    });
    return Array.isArray(filas) && filas.length ? filas[0] : null;
  }

  async function polesRegistradas() {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return rpc("poles_registradas", {});
  }

  // Pole vigente de hoy (null si todavía no hay ninguna verificada).
  async function poleHoy() {
    const filas = await polesRegistradas();
    const hoy = fechaMadrid();
    return (Array.isArray(filas) ? filas : []).find(f =>
      String(f.fecha) === hoy && f.verificada !== false
    ) || null;
  }

  // Estimación antes de enviar: ¿sería pole y/o entraría en el top 10 de hoy?
  // Solo lectura; no consume token ni escribe nada. Un fallo deja el resultado
  // en "disponible: false" para que el juego no muestre un aviso engañoso.
  async function previsualizarEnvio(datos) {
    datos = datos || {};
    const alias = normalizarAlias(datos.alias);
    const puntos = Math.max(0, Number(datos.puntos) || 0);
    const aciertos = Math.max(0, Number(datos.aciertos) || 0);
    const sinDatos = { disponible: false, pole: false, top10: false, puesto: null, mejora: false };
    if (!configurado || !alias) return sinDatos;
    let pole, filas, actual;
    try {
      [pole, filas, actual] = await Promise.all([
        poleHoy(), cargar("diario"), puesto(alias, "diario")
      ]);
    } catch (e) {
      return sinDatos;
    }
    const seraPole = aciertos >= 5 && !pole;
    const mejora = !actual || puntos > Number(actual.puntos || 0);
    let puestoEstimado = null;
    if (mejora) {
      // La partida nueva sustituye a la marca anterior del alias. En empate de
      // puntos va detrás de las marcas antiguas (mismo desempate del ranking).
      const clave = alias.toLowerCase();
      const ajenas = (Array.isArray(filas) ? filas : []).filter(f =>
        String(f.alias || "").trim().toLowerCase() !== clave
      );
      const superiores = ajenas.filter(f => Number(f.puntos) > puntos).length;
      const empatadas = ajenas.filter(f => Number(f.puntos) === puntos).length;
      puestoEstimado = 1 + superiores + empatadas;
    }
    return {
      disponible: true,
      pole: seraPole,
      top10: mejora && puestoEstimado <= 10,
      puesto: puestoEstimado,
      mejora: mejora
    };
  }

  async function totalPartidas() {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return Number(await rpc("total_partidas", {})) || 0;
  }

  async function totalPartidasJugadas() {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return Number(await rpc("total_partidas_jugadas", {})) || 0;
  }

  async function detalles(id) {
    if (!configurado) throw new Error("El ranking todavía no está disponible.");
    return rpc("detalles_partida", { p_id: Number(id) });
  }

  // --- Notificaciones push (opt-in, best-effort) ---
  const PUSH_PREFS = [
    ["superado_diario", "Que alguien supere mi mejor marca diaria"],
    ["superado_semanal", "Que alguien supere mi mejor marca semanal"],
    ["superado_historico", "Que alguien supere mi mejor marca histórica"],
    ["top1_diario", "Nuevo top 1 diario"],
    ["top1_semanal", "Nuevo top 1 semanal"],
    ["top1_historico", "Nuevo top 1 histórico"],
    ["recordatorio_diario", "Recordatorio para jugar a las 12:00"],
    ["recordatorio_pole", "Aviso de pole disponible a las 00:00"]
  ];
  const PUSH_PREFS_KEY = "pym-bso-push-prefs";

  function pushEsIOS() {
    return /iP(hone|ad|od)/.test(navigator.userAgent) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  }

  function pushInstalada() {
    return !!(window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      window.navigator.standalone === true;
  }

  function pushSoportadoBase() {
    return !!(configurado && pushVapidPublicKey && window.isSecureContext &&
      "serviceWorker" in navigator && "PushManager" in window && "Notification" in window);
  }

  function pushSoportado() {
    return pushSoportadoBase() && (!pushEsIOS() || pushInstalada());
  }

  function pushPrefsLocales() {
    try {
      const raw = JSON.parse(localStorage.getItem(PUSH_PREFS_KEY) || "{}");
      const out = {};
      PUSH_PREFS.forEach(([k]) => { out[k] = !!raw[k]; });
      return out;
    } catch (e) {
      const out = {}; PUSH_PREFS.forEach(([k]) => { out[k] = false; }); return out;
    }
  }

  function guardarPushPrefsLocales(prefs) {
    try { localStorage.setItem(PUSH_PREFS_KEY, JSON.stringify(prefs || {})); } catch (e) {}
  }

  function base64UrlToUint8Array(base64String) {
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
    const raw = atob(base64);
    const out = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; ++i) out[i] = raw.charCodeAt(i);
    return out;
  }

  async function pushRegistro() {
    if (!pushSoportado()) return null;
    try {
      const reg = await navigator.serviceWorker.register("./sw.js", { scope: "./" });
      // Fuerza la comprobacion de actualizaciones de sw.js. Sin esto, el
      // movil puede seguir usando la version antigua (y por tanto el icono
      // old) hasta 24 h despues del despliegue.
      try { if (reg && reg.update) await reg.update(); } catch (e) {}
      return reg;
    } catch (e) {
      return null;
    }
  }

  async function pushSuscripcionActual() {
    const reg = await pushRegistro();
    if (!reg) return null;
    try { return await reg.pushManager.getSubscription(); } catch (e) { return null; }
  }

  async function pushEstado(sub) {
    if (!sub) return null;
    const json = sub.toJSON ? sub.toJSON() : {};
    if (!json.endpoint) return null;
    try { return await rpc("push_estado", { p_endpoint: json.endpoint }); } catch (e) { return null; }
  }

  function sincronizarAliasPush(alias) {
    if (!pushSoportado() || !alias) return;
    (async () => {
      try {
        const sub = await pushSuscripcionActual();
        if (!sub) return;
        const json = sub.toJSON ? sub.toJSON() : {};
        if (!json.endpoint) return;
        await rpc("push_actualizar_alias", {
          p_endpoint: json.endpoint,
          p_alias: alias
        });
      } catch (e) {}
    })();
  }

  // Fuerza la descarga de sw.js sin esperar a la siguiente navegacion.
  // Necesario para que los cambios de icono del badge se apliquen rapido.
  function pushActualizarServiceWorker() {
    if (!pushSoportado()) return;
    (async () => {
      try {
        const reg = await navigator.serviceWorker.getRegistration("./");
        if (reg && reg.update) await reg.update();
      } catch (e) {}
    })();
  }

  function aliasParaPush() {
    const input = document.getElementById("alias");
    const delFormulario = input ? normalizarAlias(input.value) : "";
    return normalizarAlias(aliasGuardado() || delFormulario || "");
  }

  function aliasDispositivo() {
    const alias = aliasParaPush();
    if (alias) return alias;
    // Sin alias todavía: identificador único del dispositivo para no mezclar
    // avisos personales con los de otros jugadores sin alias.
    const id = String(playerId() || "").replace(/[^a-z0-9]/gi, "");
    return ("~" + (id || "dispositivo")).slice(0, 24);
  }

  async function pushSincronizar(sub, prefs) {
    if (!configurado || !sub) return { ok: false, mensaje: "No hay suscripción push." };
    const json = sub.toJSON ? sub.toJSON() : {};
    const keys = json.keys || {};
    if (!json.endpoint || !keys.p256dh || !keys.auth) {
      return { ok: false, mensaje: "La suscripción push no es válida." };
    }
    try {
      await rpc("push_suscribir", {
        p_player_id: playerId(),
        p_alias: aliasDispositivo(),
        p_endpoint: json.endpoint,
        p_p256dh: keys.p256dh,
        p_auth: keys.auth,
        p_prefs: prefs || pushPrefsLocales()
      });
      guardarPushPrefsLocales(prefs || pushPrefsLocales());
      return { ok: true };
    } catch (e) {
      return { ok: false, mensaje: e.message };
    }
  }

  async function pushActivar(prefs) {
    if (!pushSoportado()) return { ok: false, mensaje: "Las notificaciones push no están disponibles en este navegador." };
    const permiso = await Notification.requestPermission();
    if (permiso !== "granted") return { ok: false, mensaje: "Permiso de notificaciones no concedido." };
    const reg = await pushRegistro();
    if (!reg) return { ok: false, mensaje: "No se pudo registrar el service worker." };
    let sub = await reg.pushManager.getSubscription();
    if (!sub) {
      try {
        sub = await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: base64UrlToUint8Array(pushVapidPublicKey)
        });
      } catch (e) {
        return { ok: false, mensaje: "No se pudo crear la suscripción push: " + e.message };
      }
    }
    const res = await pushSincronizar(sub, prefs);
    return res.ok ? { ok: true, mensaje: "Notificaciones activadas." } : res;
  }

  async function pushDesactivar() {
    const sub = await pushSuscripcionActual();
    if (sub) {
      try {
        const json = sub.toJSON ? sub.toJSON() : {};
        if (json.endpoint) await rpc("push_desactivar", { p_endpoint: json.endpoint });
      } catch (e) {}
      try { await sub.unsubscribe(); } catch (e) {}
    }
    return { ok: true };
  }

  async function pushGuardarPrefs(prefs) {
    guardarPushPrefsLocales(prefs);
    const sub = await pushSuscripcionActual();
    if (!sub) {
      return { ok: true, mensaje: "Preferencias guardadas. Activa las notificaciones para recibirlas." };
    }
    const json = sub.toJSON ? sub.toJSON() : {};
    if (!json.endpoint) return { ok: false, mensaje: "La suscripción push no es válida." };
    try {
      // Si el servidor no tiene la suscripción (por ejemplo, tras rotar el
      // endpoint), se vuelve a registrar en lugar de perder las preferencias.
      const estado = await pushEstado(sub);
      const fila = Array.isArray(estado) ? estado[0] : estado;
      if (!fila || fila.enabled === false) {
        return await pushSincronizar(sub, prefs);
      }
      await rpc("push_actualizar_prefs", {
        p_endpoint: json.endpoint,
        // Sin alias local no se pisa el alias que ya tenga la suscripción.
        p_alias: aliasParaPush(),
        p_prefs: prefs
      });
      return { ok: true };
    } catch (e) {
      return { ok: false, mensaje: e.message };
    }
  }

  function initPushUI() {
    const caja = document.getElementById("push-settings");
    if (!caja) return;
    const esPanel = caja.classList.contains("panel-filtro");
    const botonPanel = document.getElementById("toggle-push");
    const estado = document.getElementById("push-status");
    const lista = document.getElementById("push-prefs");
    const btn = document.getElementById("push-enable");
    if (!pushSoportado()) {
      if (pushSoportadoBase() && pushEsIOS() && !pushInstalada()) {
        // En el ranking el panel se abre con su botón; en el juego se muestra.
        if (!esPanel) caja.hidden = false;
        if (estado) estado.textContent = "En iPhone/iPad, instala el juego en la pantalla de inicio para activar las notificaciones.";
        if (lista) lista.innerHTML = "";
        if (btn) btn.hidden = true;
        return;
      }
      caja.hidden = true;
      if (botonPanel) botonPanel.hidden = true;
      return;
    }
    if (!esPanel) caja.hidden = false;
    const prefs = pushPrefsLocales();
    lista.innerHTML = "";
    PUSH_PREFS.forEach(([k, label]) => {
      const wrap = document.createElement("label");
      wrap.className = "push-pref";
      const cb = document.createElement("input");
      cb.type = "checkbox"; cb.value = k; cb.checked = !!prefs[k];
      cb.addEventListener("change", async () => {
        prefs[k] = cb.checked;
        guardarPushPrefsLocales(prefs);
        estado.textContent = "Guardando preferencias...";
        const res = await pushGuardarPrefs(prefs);
        estado.textContent = res.ok ? (res.mensaje || "Preferencias guardadas.") : res.mensaje;
      });
      wrap.appendChild(cb);
      wrap.append(" " + label);
      lista.appendChild(wrap);
    });

    const refrescar = async () => {
      let sub = await pushSuscripcionActual();
      const permiso = typeof Notification !== "undefined" ? Notification.permission : "default";
      if (sub) {
        // Recupera las preferencias del servidor si se borró el almacenamiento local.
        const respuesta = await pushEstado(sub);
        const servidor = Array.isArray(respuesta) ? respuesta[0] : respuesta;
        if (!servidor) {
          // La suscripción existe en el navegador pero no en el servidor
          // (por ejemplo, tras rotar el endpoint): se vuelve a registrar.
          const reparada = await pushSincronizar(sub, prefs);
          if (!reparada.ok) sub = null;
        } else if (servidor.enabled === false) {
          // El servidor la desactivó (por ejemplo, endpoint caducado): se recrea al activar.
          try { await sub.unsubscribe(); } catch (e) {}
          sub = null;
        } else if (servidor && servidor.prefs) {
          PUSH_PREFS.forEach(([k]) => {
            if (typeof servidor.prefs[k] === "boolean") prefs[k] = servidor.prefs[k];
          });
          guardarPushPrefsLocales(prefs);
          lista.querySelectorAll("input").forEach(cb => { cb.checked = !!prefs[cb.value]; });
        }
      }
      if (permiso === "denied") {
        estado.textContent = "Notificaciones bloqueadas en el navegador.";
        btn.disabled = true; return;
      }
      if (sub) {
        estado.textContent = "Notificaciones activadas en este dispositivo.";
        btn.textContent = "Desactivar notificaciones";
        btn.disabled = false;
        btn.onclick = async () => {
          btn.disabled = true;
          await pushDesactivar();
          estado.textContent = "Notificaciones desactivadas en este dispositivo.";
          btn.textContent = "Activar notificaciones";
          btn.disabled = false;
          btn.onclick = activar;
        };
      } else {
        estado.textContent = "Puedes recibir avisos del ranking y recordatorios.";
        btn.textContent = "Activar notificaciones";
        btn.disabled = false;
        btn.onclick = activar;
      }
    };

    const activar = async () => {
      btn.disabled = true;
      estado.textContent = "Activando notificaciones...";
      const actuales = pushPrefsLocales();
      // Si no hay ninguna pref marcada, activa las de top 1 por defecto.
      if (!PUSH_PREFS.some(([k]) => actuales[k])) {
        ["top1_diario", "top1_semanal", "top1_historico"].forEach(k => { actuales[k] = true; });
        guardarPushPrefsLocales(actuales);
        lista.querySelectorAll("input").forEach(cb => { cb.checked = !!actuales[cb.value]; });
      }
      const res = await pushActivar(actuales);
      if (res.ok) {
        await refrescar();
      } else {
        estado.textContent = res.mensaje || "No se pudo activar.";
        btn.disabled = typeof Notification !== "undefined" && Notification.permission === "denied";
      }
    };

    btn.onclick = activar;
    refrescar();
  }

  function initGameForm() {
    const caja = document.getElementById("score-submit");
    if (!caja) return;
    if (!configurado) { caja.hidden = true; return; }
    caja.hidden = false;
    const input = document.getElementById("alias");
    const boton = document.getElementById("save-score");
    const mensaje = document.getElementById("save-msg");
    // Precargado con el último alias usado en este equipo; se puede cambiar.
    if (input) input.value = aliasGuardado();
    if (boton) boton.disabled = false;
    if (mensaje) mensaje.textContent = "";
  }

  window.PYMRanking = {
    configurado: configurado,
    playerId: playerId,
    iniciarToken: iniciarToken,
    partidaTerminada: partidaTerminada,
    enviar: enviar,
    cargar: cargar,
    puesto: puesto,
    periodosDisponibles: periodosDisponibles,
    cargarInsignias: cargarInsignias,
    puestoInsignias: puestoInsignias,
    cargarPoles: cargarPoles,
    puestoPoles: puestoPoles,
    polesRegistradas: polesRegistradas,
    poleHoy: poleHoy,
    previsualizarEnvio: previsualizarEnvio,
    fechaMadrid: fechaMadrid,
    totalPartidas: totalPartidas,
    totalPartidasJugadas: totalPartidasJugadas,
    aliasGuardado: aliasGuardado,
    detalles: detalles,
    initGameForm: initGameForm,
    pushSoportado: pushSoportado,
    pushActualizarServiceWorker: pushActualizarServiceWorker,
    pushActivar: pushActivar,
    pushDesactivar: pushDesactivar,
    pushGuardarPrefs: pushGuardarPrefs,
    pushSuscripcionActual: pushSuscripcionActual,
    pushEstado: pushEstado,
    pushPrefsLocales: pushPrefsLocales,
    initPushUI: initPushUI
  };
})();
