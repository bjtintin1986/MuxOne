const API_PREFIX = "/api/dsh-muxone";
const GATEWAY = "http://127.0.0.1:8792";

function readBody(req) {
  return new Promise((resolve) => {
    let raw = "";
    req.on("data", (chunk) => {
      raw += chunk;
    });
    req.on("end", () => {
      try {
        resolve(raw ? JSON.parse(raw) : {});
      } catch {
        resolve({});
      }
    });
  });
}

function send(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
  });
  res.end(body);
}

async function gatewayJson(path, options) {
  const response = await fetch(GATEWAY + path, options);
  const text = await response.text();
  let payload;
  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    payload = { ok: false, error: text || `HTTP ${response.status}` };
  }
  return { status: response.status, payload };
}

function createHandler() {
  return async function handler(req, res) {
    const url = new URL(req.url ?? "/", "http://localhost");
    const at = url.pathname.indexOf(API_PREFIX);
    const route = at >= 0 ? url.pathname.slice(at + API_PREFIX.length).replace(/\/+$/, "") || "/" : "/";
    const method = String(req.method ?? "GET").toUpperCase();
    try {
      if (method === "GET" && route === "/channels") {
        const { status, payload } = await gatewayJson("/api/channels");
        return send(res, status, payload);
      }
      if (method === "GET" && route === "/accounts") {
        const { status, payload } = await gatewayJson("/api/channels/accounts" + url.search);
        return send(res, status, payload);
      }
      if (method === "GET" && route === "/login/status") {
        const { status, payload } = await gatewayJson("/api/channels/login/status" + url.search);
        return send(res, status, payload);
      }
      if (method === "POST" && route === "/accounts") {
        const body = await readBody(req);
        const { status, payload } = await gatewayJson("/api/channels/accounts", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
        return send(res, status, payload);
      }
      if (method === "POST" && route === "/login/start") {
        const body = await readBody(req);
        const { status, payload } = await gatewayJson("/api/channels/login/start", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
        return send(res, status, payload);
      }
      if (method === "POST" && route === "/settings") {
        const body = await readBody(req);
        const { status, payload } = await gatewayJson("/api/channels/settings", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
        return send(res, status, payload);
      }
      return send(res, 404, { ok: false, error: "not found" });
    } catch (error) {
      return send(res, 502, { ok: false, error: String(error?.message || error) });
    }
  };
}

export const name = "dsh-muxone";
export const inject = [];

export function apply(ctx) {
  ctx.logger?.info?.("[dsh-muxone] settings plugin loaded");
  ctx.inject?.(["webServer"], (scoped) => {
    const server = scoped.webServer;
    if (!server || typeof server.register !== "function") return;
    scoped.effect(
      () => server.register({ kind: "prefix", path: API_PREFIX, auth: "required", handler: createHandler() }),
      "dsh-muxone: api routes",
    );
  });
}
