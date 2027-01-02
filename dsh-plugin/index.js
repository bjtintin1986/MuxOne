import net from "node:net";
import http from "node:http";
import crypto from "node:crypto";
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync, unlinkSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

const API_PREFIX = "/api/dsh-muxone";
const GATEWAY = "http://127.0.0.1:8792";
const SCNET_ORIGIN = "https://www.scnet.cn";
const CONSOLE_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36";
const SCNET_PROFILE_DIR = join(homedir(), ".dsh", "muxone-scnet-browser-profile");
const SCNET_SESSION_FILE = join(homedir(), ".dsh", "muxone-scnet-session.json");

let scnetLogin = { state: "idle", error: "" };
let scnetLoginChild = null;
let traeLogin = { state: "idle", error: "", loginUrl: "" };
let traeServer = null;
let loomyLogin = { state: "idle", error: "" };
let loomyLoginChild = null;
const LOOMY_PROFILE_DIR = join(homedir(), ".dsh", "muxone-loomy-browser-profile");
const LOOMY_LOGIN_URL = "https://loomy.xunfei.cn/web/login";
const DUMATE_PROFILE_DIR = join(homedir(), ".dsh", "muxone-dumate-browser-profile");
const DUMATE_SESSION_FILE = join(homedir(), ".dsh", "muxone-dumate-session.json");
const DUMATE_LOGIN_URL = "https://login.bce.baidu.com/";
let dumateLogin = { state: "idle", error: "" };
let dumateLoginChild = null;

function dumateBrowserRunning() {
  return Boolean(dumateLoginChild && dumateLoginChild.exitCode === null && !dumateLoginChild.killed);
}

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

async function gatewayJson(path, options = {}) {
  const method = String(options.method || "GET").toUpperCase();
  let lastError;
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      const response = await fetch(GATEWAY + path, options);
      const text = await response.text();
      let payload;
      try {
        payload = text ? JSON.parse(text) : {};
      } catch {
        payload = { ok: false, error: text || `HTTP ${response.status}` };
      }
      if (response.status >= 500 && method === "GET" && attempt < 3) {
        lastError = new Error(`HTTP ${response.status}`);
        await sleep(250 * (attempt + 1));
        continue;
      }
      return { status: response.status, payload };
    } catch (error) {
      lastError = error;
      if (attempt < 3) {
        await sleep(250 * (attempt + 1));
        continue;
      }
      throw error;
    }
  }
  throw lastError;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function findBrowser() {
  const local = process.env.LOCALAPPDATA || join(homedir(), "AppData", "Local");
  const candidates = [
    process.env.DSH_MUXONE_BROWSER,
    join(process.env.ProgramFiles || "C:\\Program Files", "Microsoft", "Edge", "Application", "msedge.exe"),
    join(process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)", "Microsoft", "Edge", "Application", "msedge.exe"),
    join(process.env.ProgramFiles || "C:\\Program Files", "Google", "Chrome", "Application", "chrome.exe"),
    join(process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)", "Google", "Chrome", "Application", "chrome.exe"),
    join(local, "Google", "Chrome", "Application", "chrome.exe"),
  ];
  return candidates.filter(Boolean).find((p) => existsSync(p)) || "";
}

function freeTcpPort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

function cdpCommand(wsUrl, method, params = {}) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    const timer = setTimeout(() => {
      try {
        ws.close();
      } catch {}
      reject(new Error("CDP timeout"));
    }, 6000);
    ws.addEventListener("open", () => ws.send(JSON.stringify({ id: 1, method, params })));
    ws.addEventListener("message", (event) => {
      try {
        const msg = JSON.parse(typeof event.data === "string" ? event.data : String(event.data));
        if (msg.id === 1) {
          clearTimeout(timer);
          try {
            ws.close();
          } catch {}
          if (msg.error) reject(new Error(msg.error.message || "CDP error"));
          else resolve(msg.result || {});
        }
      } catch {}
    });
    ws.addEventListener("error", () => {
      clearTimeout(timer);
      reject(new Error("CDP connection failed"));
    });
  });
}

function listOf(data) {
  if (Array.isArray(data)) return data;
  if (!data || typeof data !== "object") return [];
  for (const key of ["records", "list", "data", "rows", "items"]) {
    if (Array.isArray(data[key])) return data[key];
  }
  return [];
}

async function consoleRequest(session, method, path, body, timeoutMs = 20000) {
  const headers = {
    "user-agent": CONSOLE_UA,
    accept: "application/json, text/plain, */*",
    referer: `${SCNET_ORIGIN}/ui/console/index.html`,
    version: "2.9.2",
    cookie: session.cookie || "",
  };
  if (session.token) headers.token = session.token;
  let payload;
  if (method === "POST") {
    headers["content-type"] = "application/json";
    payload = JSON.stringify(body || {});
  }
  const res = await fetch(`${SCNET_ORIGIN}${path}`, {
    method,
    headers,
    body: payload,
    signal: AbortSignal.timeout(timeoutMs),
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) throw new Error(`SCNet HTTP ${res.status}`);
  if (data && data.code !== undefined && String(data.code) !== "0") {
    throw new Error(String(data.msg || `SCNet code=${data.code}`));
  }
  return data ? data.data : null;
}

async function createKeyFromBrowserSession(session) {
  const info = await consoleRequest(session, "GET", "/acx/user/accounts/account-user-info");
  const rows = listOf(info);
  const user = rows[0] || {};
  const result = await consoleRequest(session, "POST", "/acx/llm/api-key/create", {
    createUser: user.userId,
    apiKeyName: `MuxOne ${new Date().toLocaleString("zh-CN", { hour12: false })}`,
    serviceTypes: ["model"],
    accessibleModelScope: "ALL",
    accountId: user.acctId || user.accountId,
    groupId: user.groupId,
  });
  const apiKey = String(result?.apiKey || result?.key || "");
  if (!apiKey) throw new Error("SCNet did not return an API key");
  return {
    apiKey,
    apiKeyId: String(result?.id || ""),
    userName: String(user.userName || "SCNet"),
    displayName: String(user.fullName || user.userName || "SCNet"),
  };
}

function resolveAcctId(info) {
  const rows = listOf(info);
  const row = rows.find((r) => String(r?.acctRole || "").toLowerCase() === "leader" && (r.acctId || r.accountId)) || rows.find((r) => r?.acctId || r?.accountId);
  return row ? String(row.acctId || row.accountId || "") : "";
}

async function fetchFreeCredits(cookie) {
  const session = { cookie, token: "" };
  const info = await consoleRequest(session, "GET", "/acx/user/accounts/account-user-info");
  const acctId = resolveAcctId(info);
  if (!acctId) throw new Error("未找到平台账户 ID");
  const data = await consoleRequest(session, "POST", "/acx/charge/account/llmapi/resource/list/statistics", { accountId: acctId, page: 1, size: 100 });
  const rows = listOf(data);
  const active = rows.filter((r) => r && (!r.status || r.status === "enable"));
  const remain = Number(data?.totalBalance) > 0 ? Number(data?.totalBalance) || 0 : active.reduce((sum, r) => sum + (Number(r.balance ?? r.remain) || 0), 0);
  const total = Number(data?.totalPurchaseCount) > 0 ? Number(data?.totalPurchaseCount) || 0 : active.reduce((sum, r) => sum + (Number(r.purchaseCount ?? r.total) || 0), 0);
  const used = Number(data?.totalUsed) || Math.max(0, total - remain);
  return { ok: true, remain, total, used, accountId: acctId, records: active.map((r) => ({
    model: String(r.resourceId || r.model || ""),
    total: Number(r.purchaseCount ?? r.total) || 0,
    remain: Number(r.balance ?? r.remain) || 0,
    expireTime: r.expireTime || "",
  })).filter((r) => r.model) };
}

async function readScnetSession() {
  try {
    return JSON.parse(readFileSync(SCNET_SESSION_FILE, "utf8"));
  } catch {
    return null;
  }
}

function saveScnetSession(cookie) {
  try {
    writeFileSync(SCNET_SESSION_FILE, JSON.stringify({ cookie, updatedAt: Date.now() }), "utf8");
  } catch {}
}

async function queryScnetQuota() {
  const saved = await readScnetSession();
  if (!saved || !saved.cookie) return { ok: false, error: "尚未绑定 SCNet 控制台会话，请先完成浏览器登录" };
  try {
    return await fetchFreeCredits(saved.cookie);
  } catch (error) {
    return { ok: false, error: String(error?.message || error) };
  }
}

async function pollScnetLogin(port, child) {
  const started = Date.now();
  while (Date.now() - started < 10 * 60 * 1000) {
    await sleep(1200);
    if (scnetLogin.state !== "waiting") return;
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/list`, { signal: AbortSignal.timeout(3000) });
      if (!res.ok) continue;
      const list = await res.json();
      const page = list.find((item) => item.type === "page" && item.webSocketDebuggerUrl);
      if (!page) continue;
      let cookies = [];
      try {
        const result = await cdpCommand(page.webSocketDebuggerUrl, "Network.getAllCookies");
        cookies = Array.isArray(result.cookies) ? result.cookies : [];
      } catch {
        continue;
      }
      const scnetCookies = cookies.filter((c) => String(c.domain || "").includes("scnet.cn"));
      const cookie = scnetCookies.map((c) => `${c.name}=${c.value}`).join("; ");
      if (!cookie.toLowerCase().includes("token=")) continue;
      const session = { cookie, token: "" };
      const info = await consoleRequest(session, "GET", "/acx/user/accounts/account-user-info");
      const infoRows = listOf(info);
      if (!infoRows.length) continue;
      saveScnetSession(cookie);
      const user = infoRows[0] || {};
      const displayName = String(user.fullName || user.userName || "SCNet");
      const existing = await gatewayJson("/api/channels/accounts?provider=scnet");
      const accountCount = Array.isArray(existing?.payload?.accounts) ? existing.payload.accounts.length : 0;
      if (accountCount === 0) {
        const created = await createKeyFromBrowserSession(session);
        const added = await gatewayJson("/api/channels/accounts", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ provider: "scnet", action: "add", token: created.apiKey, name: created.displayName }),
        });
        if (added.status >= 400) throw new Error("SCNet API key created but MuxOne rejected it");
      }
      scnetLogin = { state: "done", error: "", name: displayName };
      try {
        child.kill();
      } catch {}
      return;
    } catch (error) {
      scnetLogin = { state: "error", error: String(error?.message || error) };
      try {
        child.kill();
      } catch {}
      return;
    }
  }
  if (scnetLogin.state === "waiting") {
    scnetLogin = { state: "error", error: "浏览器登录超时或已关闭" };
    try {
      child.kill();
    } catch {}
  }
}

async function startScnetLogin() {
  if (scnetLogin.state === "waiting") {
    return { ok: true, status: "waiting", state: "waiting" };
  }
  const browser = findBrowser();
  if (!browser) {
    scnetLogin = { state: "error", error: "未找到 Edge / Chrome 浏览器" };
    return { ok: false, state: "error", error: scnetLogin.error };
  }
  try {
    mkdirSync(SCNET_PROFILE_DIR, { recursive: true });
    const port = await freeTcpPort();
    const child = spawn(
      browser,
      [
        `--remote-debugging-port=${port}`,
        "--remote-allow-origins=*",
        `--user-data-dir=${SCNET_PROFILE_DIR}`,
        "--no-first-run",
        "--no-default-browser-check",
        `${SCNET_ORIGIN}/ui/console/index.html#/llm/free-credit`,
      ],
      { windowsHide: false, stdio: "ignore", detached: false },
    );
    scnetLoginChild = child;
    scnetLogin = { state: "waiting", error: "" };
    child.on("error", (error) => {
      if (scnetLogin.state === "waiting") {
        scnetLogin = { state: "error", error: `无法打开浏览器：${String(error?.message || error)}` };
      }
    });
    pollScnetLogin(port, child);
    return { ok: true, status: "waiting", state: "waiting" };
  } catch (error) {
    scnetLogin = { state: "error", error: `无法打开浏览器：${String(error?.message || error)}` };
    return { ok: false, state: "error", error: scnetLogin.error };
  }
}

async function pollDumateLogin(port, child) {
  const started = Date.now();
  while (Date.now() - started < 10 * 60 * 1000) {
    await sleep(1200);
    if (dumateLogin.state !== "waiting") return;
    if (child.exitCode !== null) {
      dumateLogin = { state: "error", error: "浏览器窗口已关闭，请重新点击浏览器登录" };
      return;
    }
    try {
      const res = await fetch("http://127.0.0.1:" + port + "/json/list", { signal: AbortSignal.timeout(3000) });
      if (!res.ok) continue;
      const list = await res.json();
      const page = list.find((item) => item.type === "page" && item.webSocketDebuggerUrl);
      if (!page) continue;
      let cookies = [];
      try {
        const result = await cdpCommand(page.webSocketDebuggerUrl, "Network.getAllCookies");
        cookies = Array.isArray(result.cookies) ? result.cookies : [];
      } catch {
        continue;
      }
      const baiduCookies = cookies.filter((c) => {
        const domain = String(c.domain || "").toLowerCase();
        return domain.includes("baidu.com") || domain.includes("dumate.cn") || domain.includes("dumate.baidu.com");
      });
      const names = new Set(baiduCookies.map((c) => c.name));
      if (!names.has("bce-sessionid")) continue;
      const cookie = baiduCookies.map((c) => c.name + "=" + c.value).join("; ");
      const tokenRes = await fetch("https://console.bce.baidu.com/api/dumate/app/token/get", {
        headers: { Cookie: cookie, "User-Agent": CONSOLE_UA, Accept: "application/json" },
        signal: AbortSignal.timeout(10000),
      });
      const tokenPayload = await tokenRes.json().catch(() => ({}));
      if (!tokenRes.ok || tokenPayload.code !== 0 || !tokenPayload.result || !tokenPayload.result.token) continue;
      mkdirSync(join(homedir(), ".dsh"), { recursive: true });
      writeFileSync(DUMATE_SESSION_FILE, JSON.stringify({ cookies: baiduCookies, savedAt: Date.now() }), { encoding: "utf8" });
      dumateLogin = { state: "done", error: "" };
      try {
        child.kill();
      } catch {}
      return;
    } catch (error) {
      dumateLogin = { state: "error", error: String(error?.message || error) };
      try {
        child.kill();
      } catch {}
      return;
    }
  }
  if (dumateLogin.state === "waiting") {
    dumateLogin = { state: "error", error: "浏览器登录超时或已关闭" };
    try {
      child.kill();
    } catch {}
  }
}

async function startDumateLogin() {
  if (dumateLogin.state === "waiting") {
    if (dumateBrowserRunning()) return { ok: true, state: "waiting" };
    dumateLogin = { state: "idle", error: "" };
  }
  const browser = findBrowser();
  if (!browser) {
    dumateLogin = { state: "error", error: "未找到 Edge / Chrome 浏览器" };
    return { ok: false, state: "error", error: dumateLogin.error };
  }
  try {
    mkdirSync(DUMATE_PROFILE_DIR, { recursive: true });
    const port = await freeTcpPort();
    const child = spawn(
      browser,
      [
        "--remote-debugging-port=" + port,
        "--remote-allow-origins=*",
        "--user-data-dir=" + DUMATE_PROFILE_DIR,
        "--new-window",
        "--no-first-run",
        "--no-default-browser-check",
        DUMATE_LOGIN_URL,
      ],
      { windowsHide: false, stdio: "ignore", detached: false },
    );
    dumateLoginChild = child;
    dumateLogin = { state: "waiting", error: "" };
    child.on("error", (error) => {
      if (dumateLogin.state === "waiting") {
        dumateLogin = { state: "error", error: "无法打开浏览器：" + String(error?.message || error) };
      }
    });
    child.on("exit", () => {
      if (dumateLogin.state === "waiting") {
        dumateLogin = { state: "error", error: "浏览器窗口已关闭，请重新点击浏览器登录" };
      }
    });
    pollDumateLogin(port, child);
    return { ok: true, state: "waiting" };
  } catch (error) {
    dumateLogin = { state: "error", error: "无法打开浏览器：" + String(error?.message || error) };
    return { ok: false, state: "error", error: dumateLogin.error };
  }
}

function startTraeLogin() {
  if (traeLogin.state === "waiting" && traeLogin.loginUrl) {
    return Promise.resolve({ ok: true, state: "waiting", loginUrl: traeLogin.loginUrl });
  }
  if (traeServer) {
    try { traeServer.close(); } catch {}
    traeServer = null;
  }
  const machineId = crypto.randomBytes(32).toString("hex");
  const deviceId = Array.from(crypto.randomBytes(15)).map((b) => String(b % 10)).join("");
  return new Promise((resolve) => {
    let settled = false;
    const done = (result) => { if (settled) return; settled = true; resolve(result); };
    const server = http.createServer((req, res) => {
      const url = new URL(req.url ?? "/", "http://127.0.0.1");
      if (!url.pathname.startsWith("/authorize")) {
        res.writeHead(404);
        res.end();
        return;
      }
      const query = url.searchParams;
      const parseParam = (raw) => {
        if (!raw) return null;
        for (const candidate of [raw, (() => { try { return decodeURIComponent(raw); } catch { return raw; } })()]) {
          try {
            const value = JSON.parse(candidate);
            if (value && typeof value === "object") return value;
          } catch {}
        }
        return null;
      };
      const userInfo = parseParam(query.get("userInfo")) || {};
      const userJwt = parseParam(query.get("userJwt")) || {};
      const refreshToken = query.get("refreshToken") || userJwt.RefreshToken || "";
      const accessToken = query.get("accessToken") || (!refreshToken ? userJwt.Token : "") || "";
      const uid = userInfo.UserID || userInfo.uid || "";
      const name = userInfo.ScreenName || userInfo.nickname || "TRAE";
      void (async () => {
        try {
          const { status, payload } = await gatewayJson("/api/channels/login/trae/complete", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ refreshToken, accessToken, uid, name, machineId, deviceId }),
          });
          if (status >= 400 || payload.ok === false) throw new Error(payload.error || `HTTP ${status}`);
          traeLogin = { state: "done", error: "", loginUrl: "" };
          res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
          res.end("<html><body style=\"font-family:sans-serif;padding:40px\">TRAE 登录成功，可以关闭此窗口并返回 DSH。</body></html>");
          done({ ok: true, state: "done" });
        } catch (error) {
          traeLogin = { state: "error", error: String(error?.message || error), loginUrl: "" };
          res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
          res.end(`<html><body style="font-family:sans-serif;padding:40px">TRAE 登录失败：${traeLogin.error}</body></html>`);
          done({ ok: false, state: "error", error: traeLogin.error });
        } finally {
          try { server.close(); } catch {}
          if (traeServer === server) traeServer = null;
        }
      })();
    });
    server.on("error", (error) => {
      traeLogin = { state: "error", error: String(error?.message || error), loginUrl: "" };
      done({ ok: false, state: "error", error: traeLogin.error });
    });
    server.listen(0, "127.0.0.1", () => {
      traeServer = server;
      const port = server.address().port;
      const callbackUrl = `http://127.0.0.1:${port}/authorize`;
      const params = new URLSearchParams({
        login_version: "1",
        auth_from: "solo",
        login_channel: "native_ide",
        plugin_version: "2.3.62834",
        auth_type: "local",
        client_id: "en1oxy7wnw8j9n",
        redirect: "0",
        login_trace_id: (machineId + deviceId).slice(-16).padStart(16, "0"),
        auth_callback_url: callbackUrl,
        machine_id: machineId,
        device_id: deviceId,
        x_device_id: deviceId,
        x_machine_id: machineId,
        x_device_brand: "PC",
        x_device_type: "PC",
        x_os_version: "1.0",
        x_app_version: "3.4.46",
        x_app_type: "stable",
      });
      const loginUrl = "https://www.trae.cn/authorization?" + params.toString();
      traeLogin = { state: "waiting", error: "", loginUrl };
      done({ ok: true, state: "waiting", loginUrl });
    });
  });
}

async function loomyAccountCount() {
  const { status, payload } = await gatewayJson("/api/channels/accounts?provider=loomy");
  if (status >= 400 || !payload || payload.ok === false) return 0;
  return Array.isArray(payload.accounts) ? payload.accounts.length : 0;
}

async function pollLoomyLogin(initialCount) {
  const started = Date.now();
  while (Date.now() - started < 10 * 60 * 1000) {
    await sleep(2000);
    if (loomyLogin.state !== "waiting") return;
    try {
      const count = await loomyAccountCount();
      if (count > initialCount) {
        loomyLogin = { state: "done", error: "" };
        return;
      }
    } catch {}
  }
  if (loomyLogin.state === "waiting") loomyLogin = { state: "error", error: "Loomy 登录超时" };
}

async function startLoomyLogin() {
  const pageUrl = `${GATEWAY}/loomy/login`;
  if (loomyLogin.state === "waiting") {
    return { ok: true, state: "waiting", verificationUri: pageUrl, message: "浏览器登录中，请完成短信登录" };
  }
  const initialCount = await loomyAccountCount();
  loomyLogin = { state: "waiting", error: "" };
  void pollLoomyLogin(initialCount);
  return { ok: true, state: "waiting", verificationUri: pageUrl, message: "已打开 Loomy 登录页，请完成短信登录" };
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
      if (method === "GET" && route === "/channels/models") {
        const { status, payload } = await gatewayJson("/api/channels/models" + url.search);
        return send(res, status, payload);
      }
      if (method === "GET" && route === "/usage") {
        const { status, payload } = await gatewayJson("/api/usage");
        return send(res, status, payload);
      }
      if (method === "GET" && route === "/accounts") {
        const { status, payload } = await gatewayJson("/api/channels/accounts" + url.search);
        return send(res, status, payload);
      }
      if (method === "GET" && route === "/update/check") {
        const { status, payload } = await gatewayJson("/api/update/check");
        return send(res, status, payload);
      }
      if (method === "POST" && route === "/update/apply") {
        try {
          const { status, payload } = await gatewayJson("/api/update/apply", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify(await readBody(req)),
          });
          return send(res, status, payload);
        } catch (error) {
          return send(res, 502, { ok: false, error: String(error?.message || error) });
        }
      }
      if (method === "GET" && route === "/balances") {
        const { status, payload } = await gatewayJson("/api/balances" + url.search);
        return send(res, status, payload);
      }
      if (method === "GET" && route === "/quota") {
        const provider = url.searchParams.get("provider");
        if (provider !== "scnet") return send(res, 400, { ok: false, error: "unsupported provider" });
        const payload = await queryScnetQuota();
        return send(res, 200, payload);
      }
      if (method === "GET" && route === "/login/status") {
        const provider = url.searchParams.get("provider");
        if (provider === "scnet") return send(res, 200, { ok: true, ...scnetLogin });
        if (provider === "trae") return send(res, 200, { ok: true, ...traeLogin });
        if (provider === "loomy") return send(res, 200, { ok: true, ...loomyLogin });
        if (provider === "dumate") return send(res, 200, { ok: true, ...dumateLogin });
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
      if (method === "POST" && route === "/channels/claim") {
        const body = await readBody(req);
        const { status, payload } = await gatewayJson("/api/channels/claim", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
        return send(res, status, payload);
      }
      if (method === "POST" && route === "/login/start") {
        const body = await readBody(req);
        if (body.provider === "scnet") {
          const result = await startScnetLogin();
          return send(res, result.ok ? 200 : 500, result);
        }
        if (body.provider === "trae") {
          const result = await startTraeLogin();
          return send(res, result.ok ? 200 : 500, result);
        }
        if (body.provider === "loomy") {
          const result = await startLoomyLogin();
          return send(res, result.ok ? 200 : 500, result);
        }
        if (body.provider === "dumate") {
          const result = await startDumateLogin();
          return send(res, result.ok ? 200 : 500, result);
        }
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
