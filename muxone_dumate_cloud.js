#!/usr/bin/env node
const fs = require("fs");
const os = require("os");
const path = require("path");
const crypto = require("crypto");

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) qianfan-desktop-app/1.0.105 Chrome/150.0.7871.114 Electron/43.1.1 Safari/537.36";
const DUMATE_CLIENT_TYPE = "desktop";
const DUMATE_DEVICE_ID = "1|windows.919cd9b88e838dc74f3b2f6c089e7b0e087d84eb8d3ffe99e4c0fe62be914237";
const DUMATE_CHANNEL = "1064559j";
const BASES = ["https://console.bce.baidu.com", "https://dumate.baidu.com"];
const SKIP_DOMAINS = new Set([".hm.baidu.com", "hao123.com", ".hao123.com", "yoojia.com", ".yoojia.com", "xlab.baidu.com"]);

function dataDir() {
  const override = process.env.DUMATE_USER_DATA_DIR || process.env.MUXONE_DUMATE_DATA_DIR;
  if (override && override.trim()) return override.trim();
  if (process.platform === "darwin") return path.join(os.homedir(), "Library", "Application Support", "qianfan-desktop-app");
  if (process.platform === "linux") return path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), ".config"), "qianfan-desktop-app");
  return path.join(process.env.APPDATA || path.join(os.homedir(), "AppData", "Roaming"), "qianfan-desktop-app");
}

function loadCookies() {
  const sessionPath = path.join(os.homedir(), ".dsh", "muxone-dumate-session.json");
  if (fs.existsSync(sessionPath)) {
    try {
      const session = JSON.parse(fs.readFileSync(sessionPath, "utf8"));
      if (Array.isArray(session.cookies) && session.cookies.length) return session.cookies;
    } catch {}
  }
  const dir = dataDir();
  const authPath = path.join(dir, "auth.json");
  const keyPath = path.join(dir, ".cookie-key");
  if (!fs.existsSync(authPath) || !fs.existsSync(keyPath)) throw new Error("未找到 DuMate 桌面端登录文件，请先登录桌面端");
  const auth = JSON.parse(fs.readFileSync(authPath, "utf8"));
  const key = fs.readFileSync(keyPath);
  if (!Buffer.isBuffer(key) || key.length !== 32) throw new Error(".cookie-key 不是有效的 32 字节密钥");
  if (typeof auth.cookies !== "string" || !auth.cookies) throw new Error("auth.json 中缺少加密 cookies，请先登录 DuMate 桌面端");
  const raw = Buffer.from(auth.cookies, "base64");
  if (raw.length < 29) throw new Error("auth.json cookies 密文长度不足");
  const decipher = crypto.createDecipheriv("aes-256-gcm", key, raw.subarray(0, 12));
  decipher.setAuthTag(raw.subarray(12, 28));
  const plain = Buffer.concat([decipher.update(raw.subarray(28)), decipher.final()]).toString("utf8");
  const cookies = JSON.parse(plain);
  if (!Array.isArray(cookies) || !cookies.length) throw new Error("DuMate cookies 解密为空");
  return cookies;
}

function cookieHeader(cookies, hostname) {
  const parts = [];
  for (const c of cookies) {
    if (!c || !c.name || c.value == null) continue;
    const rawDomain = c.domain ? String(c.domain) : "";
    const domain = rawDomain.replace(/^\./, "");
    if (rawDomain && SKIP_DOMAINS.has(rawDomain.toLowerCase())) continue;
    if (domain && hostname && !(hostname === domain || hostname.endsWith("." + domain))) continue;
    let value = String(c.value).replace(/^["']+|["']+$/g, "");
    if (/[:|;=\s]/.test(value)) value = '"' + value + '"';
    parts.push(c.name + "=" + value);
  }
  return parts.join("; ");
}

function csrfToken(cookies, hostname) {
  const hit = cookies.find(c => c && c.name === "bce-user-info");
  if (!hit) return "";
  return String(hit.value || "").replace(/^["']+|["']+$/g, "");
}

async function consoleRequest(cookies, api, opts = {}) {
  const method = opts.method || "GET";
  const body = opts.body;
  let lastErr = null;
  for (const base of BASES) {
    const hostname = new URL(base).hostname;
    const header = {
      Cookie: cookieHeader(cookies, hostname),
      "User-Agent": UA,
      Accept: "application/json",
      Referer: base + "/",
      Origin: base,
      "X-Dumate-Client-Type": DUMATE_CLIENT_TYPE,
      "X-Dumate-Device-Id": DUMATE_DEVICE_ID,
      "X-Dumate-Channel": DUMATE_CHANNEL,
    };
    if (method !== "GET") {
      header["Content-Type"] = "application/json";
      header["X-Requested-With"] = "XMLHttpRequest";
      header["csrftoken"] = csrfToken(cookies, hostname);
      header["dumate-version"] = process.env.DUMATE_CLIENT_VERSION || "1.0.105";
      header["X-Dumate-Client-Type"] = "desktop";
    }
    let res;
    try {
      res = await fetch(base + api, {
        method,
        headers: header,
        body: method !== "GET" ? JSON.stringify(body == null ? {} : body) : undefined,
        redirect: "manual",
        signal: AbortSignal.timeout(15000),
      });
    } catch (err) {
      lastErr = err;
      continue;
    }
    if (res.status >= 300 && res.status < 400) throw new Error("DuMate 登录态已过期，请重新登录桌面端");
    const text = await res.text();
    let payload = null;
    try { payload = JSON.parse(text); } catch {}
    if (!res.ok || payload === null || typeof payload !== "object") {
      lastErr = new Error("DuMate 接口返回异常 HTTP " + res.status);
      continue;
    }
    if (payload.code !== 0 || payload.success === false) {
      const message = String(payload.message || ("code=" + payload.code));
      if (/登录|过期|login/i.test(message)) {
        const err = new Error("DuMate 登录态已过期，请重新登录桌面端");
        err.status = 401;
        throw err;
      }
      throw new Error(message);
    }
    return payload.result;
  }
  throw lastErr || new Error("无法连接 DuMate 控制台");
}

function number(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}

async function quotaFromCookies(cookies) {
  const r = await consoleRequest(
    cookies,
    "/api/dumate/points/quota_overview?timezone=Asia%2FShanghai&clientType=desktop&ignoreLoginBonus=true"
  );
  const data = r || {};
  const poolRows = [];
  for (const list of [data.subscription, data.incremental]) {
    if (!Array.isArray(list)) continue;
    for (const row of list) {
      if (!row || typeof row !== "object") continue;
      if (row.product && String(row.product) !== "dumate") continue;
      if (row.status && String(row.status) !== "active") continue;
      poolRows.push(row);
    }
  }
  let total = 0;
  let used = 0;
  let remain = 0;
  const records = [];
  for (const row of poolRows) {
    const t = number(row.totalPoints);
    const u = number(row.usedPoints);
    const r = Math.max(0, t - u);
    total += t;
    used += u;
    remain += r;
    let label = String(row.packageType || row.source || "积分包");
    if (row.packageType === "plan_experience") label = "体验版积分";
    else if (row.source === "login_bonus") label = "每日签到积分";
    else if (row.source === "event_bonus") label = "活动积分";
    else if (row.packageType === "plan_point") label = "加购积分";
    else if (row.packageType === "grant_point") label = "赠送积分";
    const expire = row.expireDate || row.pointsExpireDate;
    records.push({
      model: label,
      remain: r,
      total: t,
      expireTime: expire ? new Date(number(expire) * 1000).toISOString().slice(0, 10) : "",
    });
  }
  if (!poolRows.length) {
    total = number(data.totalPoints);
    used = number(data.usedPoints);
    remain = Math.max(0, total - used);
  }
  return { remain, total, used, records };
}

async function quota() {
  const cookies = loadCookies();
  const data = await quotaFromCookies(cookies);
  return { ok: true, ...data, unit: "积分" };
}

async function checkin() {
  const cookies = loadCookies();
  const beforeInfo = (await consoleRequest(cookies, "/api/dumate/points/loginBonusInfo")) || {};
  if (beforeInfo.hasIssued === true) {
    return { ok: true, already: true, claimed: false, message: "今日已领取" };
  }
  const beforeQuota = await quotaFromCookies(cookies).catch(() => null);
  await consoleRequest(cookies, "/api/dumate/points/loginBonus", { method: "POST", body: {} });
  const afterInfo = (await consoleRequest(cookies, "/api/dumate/points/loginBonusInfo")) || {};
  if (afterInfo.hasIssued !== true) {
    return { ok: false, error: "签到请求已发送，但尚未确认到账" };
  }
  let delta = 0;
  const afterQuota = await quotaFromCookies(cookies).catch(() => null);
  if (beforeQuota && afterQuota) delta = Math.max(0, afterQuota.remain - beforeQuota.remain);
  return {
    ok: true,
    already: false,
    claimed: true,
    message: delta > 0 ? ("领取成功 +" + delta + " 积分") : "领取成功",
    points: delta,
  };
}

async function tokenFromCookies(cookies) {
  const r = (await consoleRequest(cookies, "/api/dumate/app/token/get")) || {};
  if (!r.token) throw new Error("DuMate 未返回 gateway token");
  return { token: r.token, expiresAt: r.expired_at || "" };
}

async function token() {
  const cookies = loadCookies();
  const t = await tokenFromCookies(cookies);
  return { ok: true, token: t.token, expiresAt: t.expiresAt };
}

async function models() {
  const cookies = loadCookies();
  const t = await tokenFromCookies(cookies);
  const res = await fetch("https://dumate-svc.baidu.com/gateway/apis/v1/models", {
    headers: { Authorization: "Bearer " + t.token, Accept: "application/json", "User-Agent": UA },
    signal: AbortSignal.timeout(15000),
  });
  if (!res.ok) throw new Error("DuMate 模型列表请求失败 HTTP " + res.status);
  const payload = await res.json();
  return { ok: true, models: Array.isArray(payload.data) ? payload.data : [] };
}

(async () => {
  const action = process.argv[2] || "quota";
  try {
    let result;
    if (action === "quota") result = await quota();
    else if (action === "checkin") result = await checkin();
    else if (action === "token") result = await token();
    else if (action === "models") result = await models();
    else result = { ok: false, error: "unknown action" };
    process.stdout.write(JSON.stringify(result));
  } catch (err) {
    process.stdout.write(JSON.stringify({ ok: false, error: err && err.message ? err.message : String(err) }));
  }
})();
