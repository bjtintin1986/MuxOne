import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.FREEBUFF_PORT || 18081);
const API = 'https://www.codebuff.com';
const CLIENT_VERSION = '0.2.39';
const UA = 'ai-sdk/openai-compatible/0.0.0-test/codebuff ai-sdk/provider-utils/3.0.25 runtime/browser';
const PROMPT = fs.readFileSync(path.join(__dirname, 'freebuff-system-prompt.txt'), 'utf8');
const token = (process.env.FREEBUFF_TOKEN || '').trim() || (process.env.FREEBUFF_TOKEN_FILE ? fs.readFileSync(process.env.FREEBUFF_TOKEN_FILE, 'utf8').trim() : '');
if (!token) { console.error('missing FREEBUFF_TOKEN'); process.exit(1); }

const expose = {
  'beam-1.0': 'm-9877f4d3ee',
  'flint-1.1': 'm-52d8f320d5',
  'nemotron-3.5-lightning': 'm-ddc687c50f',
  'glyph-cluster': 'm-02244092cb',
  'solar-mini-4.5': 'm-69307952f8',
  'solar-pro-4': 'm-9a7e098cc1'
};
let catalog = null;
let claimId = 'cli:' + crypto.randomUUID();
let sessionExpiry = 0;
let sessionRowKey = '';
let sessionInstanceId = '';
let sessionModel = '';

function uuid() { return crypto.randomUUID(); }
function base36(n = 13) {
  const chars = '0123456789abcdefghijklmnopqrstuvwxyz';
  let s = '';
  const bytes = crypto.randomBytes(n);
  for (let i = 0; i < n; i++) s += chars[bytes[i] % 36];
  return s;
}
function textOf(content) {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) return content.map(p => typeof p === 'string' ? p : (p && typeof p.text === 'string' ? p.text : '')).join('\n');
  return '';
}
function commonHeaders() {
  return {
    'authorization': 'Bearer ' + token,
    'user-agent': UA,
    'x-freebuff-client': 'cli',
    'x-freebuff-client-version': CLIENT_VERSION,
    'accept': 'application/json, text/event-stream'
  };
}
async function loadCatalog() {
  const r = await fetch(API + '/api/v1/freebuff/models', {
    headers: { ...commonHeaders(), 'x-freebuff-catalog-protocol': '1' }
  });
  if (!r.ok) throw new Error('catalog ' + r.status);
  const j = await r.json();
  catalog = j;
  const rows = (j.rows || []).filter(row => row.access === 'open' && !row.premium && (row.opensAt === undefined || row.opensAt <= j.issuedAt));
  console.log('catalog:', rows.length, 'open models;', Object.entries(expose).map(([id, key]) => id + '=' + (rows.some(x => x.key === key) ? key : 'MISSING')).join(' '));
}
function rowFor(id) {
  const key = expose[id];
  if (!key || !catalog) return null;
  return (catalog.rows || []).find(row => row.key === key) || null;
}
async function admit(row) {
  if (sessionExpiry > Date.now() + 5000 && sessionRowKey === row.key) return;
  try {
    const gr = await fetch(API + '/api/v1/freebuff/session', { headers: commonHeaders() });
    if (gr.ok) {
      const s = await gr.json();
      const exp = Date.parse(s?.expiresAt || '') || 0;
      if (s?.status === 'active' && exp > Date.now() + 5000) {
        if (s.model === row.key) {
          sessionExpiry = exp;
          sessionRowKey = row.key;
          sessionInstanceId = s.instanceId || '';
          sessionModel = s.model || '';
          console.log('reusing active session', sessionInstanceId, sessionModel);
          return;
        }
      }
    }
  } catch {}
  claimId = 'cli:' + crypto.randomUUID();
  const headers = {
    ...commonHeaders(),
    'x-freebuff-instance-id': claimId,
    'x-freebuff-desktop-attempt-id': uuid(),
    'x-freebuff-model': row.handle,
    'x-freebuff-wallet-spend-limit': 'session',
    'x-freebuff-catalog-protocol': '1',
    'x-freebuff-multi-session': '1',
    'x-freebuff-purchase-continuity': '1',
    'x-freebuff-first-tab-discount': '0',
    'x-freebuff-sse-gzip-recovery': '1'
  };
  if (catalog?.fetchId) headers['x-freebuff-catalog-fetch'] = catalog.fetchId;
  let r = await fetch(API + '/api/v1/freebuff/session/admission', { method: 'POST', headers });
  let body = await r.json().catch(() => null);
  if (r.status === 409 && body?.currentInstanceId) {
    headers['x-freebuff-takeover-instance-id'] = body.currentInstanceId;
    r = await fetch(API + '/api/v1/freebuff/session/admission', { method: 'POST', headers });
    body = await r.json().catch(() => null);
    if (r.status === 409) {
      delete headers['x-freebuff-takeover-instance-id'];
      r = await fetch(API + '/api/v1/freebuff/session/admission', { method: 'POST', headers });
      body = await r.json().catch(() => null);
    }
  }
  if (!r.ok) throw new Error('admission ' + r.status + ' ' + JSON.stringify(body || {}).slice(0, 300));
  sessionExpiry = Date.parse(body?.expiresAt || '') || (Date.now() + 30 * 60 * 1000);
  sessionRowKey = row.key;
  sessionInstanceId = body?.instanceId || claimId;
  sessionModel = body?.model || '';
}
function agentIdFor(model) {
  return String(model).includes('deepseek') ? 'base3-free-deepseek-flash' : 'base3-free-catalog';
}
async function startRun(model) {
  const r = await fetch(API + '/api/v1/agent-runs', {
    method: 'POST',
    headers: { ...commonHeaders(), 'content-type': 'application/json' },
    body: JSON.stringify({ action: 'START', agentId: agentIdFor(model), ancestorRunIds: [] })
  });
  const j = await r.json().catch(() => null);
  if (!r.ok || !j?.runId) throw new Error('start run ' + r.status + ' ' + JSON.stringify(j || {}).slice(0, 300));
  return j.runId;
}
async function finishRun(runId) {
  try {
    await fetch(API + '/api/v1/agent-runs', {
      method: 'POST',
      headers: { ...commonHeaders(), 'content-type': 'application/json' },
      body: JSON.stringify({ action: 'FINISH', runId, status: 'completed', totalSteps: 1, directCredits: 0, totalCredits: 0 })
    });
  } catch {}
}
function buildMessages(messages) {
  const list = Array.isArray(messages) ? messages : [];
  const sys = list.filter(m => m.role === 'system' || m.role === 'developer').map(m => textOf(m.content)).filter(Boolean).join('\n\n');
  const rest = list.filter(m => m.role !== 'system' && m.role !== 'developer');
  const date = new Date().toLocaleDateString('en-US', { timeZone: 'UTC', month: 'long', day: 'numeric', year: 'numeric' });
  const prompt = PROMPT.replace('{CURRENT_DATE}', date);
  return [{ role: 'system', content: prompt + (sys ? '\n\n' + sys : '') }, ...rest];
}
function metadataFor(runId, messages) {
  const lastUser = [...messages].reverse().find(m => m.role === 'user');
  const chars = lastUser ? textOf(lastUser.content).length : 0;
  return {
    run_id: runId,
    client_id: base36(),
    cost_mode: 'free',
    freebuff_instance_id: sessionInstanceId || claimId,
    freebuff_multi_session: '1',
    surface: 'cli',
    trace_session_id: uuid(),
    freebuff_client_env: 'v1;in=0;out=0;tp=none;term=0;ct=0;sz=0x0;ci=0;ssh=0;l=0;p=na;g=na;osc=na;tzo=0;px=none;tls=1;ca=0',
    freebuff_input_profile: 'v1;tc=' + chars + ';ke=' + (chars > 0 ? 1 : 0) + ';mc=' + (chars > 1 ? 1 : 0) + ';pc=0;pe=0;ms=0;cps=' + chars,
    repo_snapshot: JSON.stringify({ gitAvailable: false, repositoryVisibility: 'unknown', fileCount: 0, fileCountIsLowerBound: false, testFileCount: 0, changedFileCount: 0, changedFileScanTruncated: false }),
    llm_step_number: '1'
  };
}
function collectSse(text) {
  let content = '';
  let reasoning = '';
  let usage = null;
  let id = 'chatcmpl-freebuff';
  let model = '';
  for (const line of text.split(/\r?\n/)) {
    if (!line.startsWith('data: ')) continue;
    const d = line.slice(6).trim();
    if (!d || d === '[DONE]') continue;
    try {
      const j = JSON.parse(d);
      if (j.id) id = j.id;
      if (j.model) model = j.model;
      if (j.usage) usage = j.usage;
      const c = j.choices?.[0];
      if (c?.delta?.content) content += c.delta.content;
      if (c?.delta?.reasoning_content) reasoning += c.delta.reasoning_content;
      if (c?.message?.content) content += c.message.content;
    } catch {}
  }
  return { id, model, content, reasoning, usage };
}
async function chat(req, res, payload) {
  const id = payload.model;
  const row = rowFor(id);
  if (!row) return sendJson(res, 400, { error: { message: 'unknown freebuff model: ' + id, type: 'invalid_request_error' } });
  try {
    const upstreamModel = row.handle;
    const messages = buildMessages(payload.messages);
    let r;
    let runId;
    for (let attempt = 0; ; attempt++) {
      await admit(row);
      runId = await startRun(upstreamModel);
      const upstream = {
        ...payload,
        model: upstreamModel,
        messages,
        stream: true,
        provider: { data_collection: 'deny' },
        codebuff_metadata: metadataFor(runId, messages)
      };
      delete upstream.tools;
      delete upstream.tool_choice;
      delete upstream.functions;
      const headers = {
        ...commonHeaders(),
        'content-type': 'application/json',
        'x-freebuff-client-version': CLIENT_VERSION,
        'x-freebuff-sse-gzip-recovery': '1',
        'x-freebuff-instance-id': sessionInstanceId || claimId
      };
      if (catalog?.fetchId) headers['x-freebuff-catalog-fetch'] = catalog.fetchId;
      r = await fetch(API + '/api/v1/chat/completions', { method: 'POST', headers, body: JSON.stringify(upstream) });
      if (r.ok) break;
      const body = await r.text();
      await finishRun(runId);
      if (r.status === 409 && body.includes('session_superseded') && attempt === 0) {
        sessionExpiry = 0;
        sessionRowKey = '';
        sessionInstanceId = '';
        continue;
      }
      return sendJson(res, r.status, { error: { message: body.slice(0, 1000), type: 'upstream_error' } });
    }
    if (payload.stream === false) {
      const text = await r.text();
      await finishRun(runId);
      const c = collectSse(text);
      const out = {
        id: c.id,
        object: 'chat.completion',
        created: Math.floor(Date.now() / 1000),
        model: id,
        choices: [{ index: 0, message: { role: 'assistant', content: c.content, ...(c.reasoning ? { reasoning_content: c.reasoning } : {}) }, finish_reason: 'stop' }],
        usage: c.usage || { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0 }
      };
      return sendJson(res, 200, out);
    }
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', 'connection': 'keep-alive' });
    for await (const chunk of r.body) res.write(chunk);
    res.end();
    await finishRun(runId);
  } catch (e) {
    sendJson(res, 502, { error: { message: String(e?.message || e), type: 'server_error' } });
  }
}
function sendJson(res, status, obj) {
  if (res.headersSent) { try { res.end(); } catch {} return; }
  const body = JSON.stringify(obj);
  res.writeHead(status, { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) });
  res.end(body);
}
const server = http.createServer(async (req, res) => {
  try {
    if (req.method === 'GET' && (req.url === '/health' || req.url === '/')) return sendJson(res, 200, { ok: true });
    if (req.method === 'GET' && req.url === '/v1/models') {
      const ids = Object.keys(expose).filter(id => rowFor(id));
      return sendJson(res, 200, { object: 'list', data: ids.map(id => ({ id, object: 'model', created: 0, owned_by: 'freebuff' })) });
    }
    if (req.method === 'POST' && req.url === '/v1/chat/completions') {
      let raw = '';
      for await (const chunk of req) raw += chunk;
      const payload = JSON.parse(raw);
      return await chat(req, res, payload);
    }
    sendJson(res, 404, { error: { message: 'not found', type: 'invalid_request_error' } });
  } catch (e) {
    sendJson(res, 500, { error: { message: String(e?.message || e), type: 'server_error' } });
  }
});
loadCatalog().then(() => { server.listen(PORT, '127.0.0.1', () => console.log('freebuff sidecar on', PORT)); }).catch(e => { console.error('startup:', e.message); process.exit(1); });
