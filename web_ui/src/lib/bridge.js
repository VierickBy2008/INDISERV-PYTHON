// Puente seguro hacia window.pywebview.api con verificación real de métodos y bus de eventos

const listeners = new Map();

window.__indiservEvent = (eventName, payload) => {
  const set = listeners.get(eventName);
  if (!set) return;
  for (const fn of set) {
    try {
      fn(payload);
    } catch (e) {
      console.error("[IndiServEvent]", eventName, e);
    }
  }
};

export function subscribeEvent(eventName, handler) {
  if (!listeners.has(eventName)) listeners.set(eventName, new Set());
  listeners.get(eventName).add(handler);
  return () => {
    const s = listeners.get(eventName);
    if (s) s.delete(handler);
  };
}

let readyPromise = null;

function isApiPopulated(method) {
  const api = window.pywebview?.api;
  if (!api || typeof api !== "object") return false;
  if (method) return typeof api[method] === "function";
  return typeof api.get_app_boot === "function" || Object.keys(api).length > 0;
}

export function waitForBridge(timeoutMs = 12000, expectedMethod = null) {
  if (isApiPopulated(expectedMethod)) {
    return Promise.resolve(window.pywebview.api);
  }
  if (!readyPromise) {
    readyPromise = new Promise((resolve) => {
      let settled = false;
      const finish = (api) => {
        if (settled) return;
        settled = true;
        clearInterval(poll);
        clearTimeout(timer);
        window.removeEventListener("pywebviewready", onReady);
        if (!api) {
          // Nunca dejar memorizado un null tras timeout: permitir reintentos posteriores
          readyPromise = null;
        }
        resolve(api || null);
      };

      const onReady = () => {
        if (isApiPopulated()) {
          finish(window.pywebview.api);
        } else {
          // Dar unos milisegundos extra por si los métodos se adjuntan en el siguiente microtask
          setTimeout(() => {
            if (isApiPopulated()) finish(window.pywebview.api);
          }, 60);
        }
      };

      window.addEventListener("pywebviewready", onReady);

      const poll = setInterval(() => {
        if (isApiPopulated()) {
          finish(window.pywebview.api);
        }
      }, 35);

      const timer = setTimeout(() => {
        finish(isApiPopulated() ? window.pywebview.api : null);
      }, timeoutMs);
    });
  }
  return readyPromise;
}

export async function callApi(method, ...args) {
  let api = await waitForBridge(12000, method);
  if (!api || typeof api[method] !== "function") {
    // Reintento corto si el puente terminó de inyectarse justo después
    await new Promise((r) => setTimeout(r, 150));
    api = window.pywebview?.api || (await waitForBridge(4000, method));
  }
  if (!api || typeof api[method] !== "function") {
    return { ok: false, error: `Método IPC no disponible: ${method}` };
  }
  try {
    return await api[method](...args);
  } catch (err) {
    return { ok: false, error: String(err?.message || err || "Error IPC") };
  }
}
