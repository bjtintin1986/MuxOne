import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const out = (obj) => console.log(JSON.stringify(obj));

try {
  const dataDir = process.env.TA_DATA_DIR || path.join(os.homedir(), '.local', 'share', 'TeleAgent');
  const keyPath = process.env.TA_AES_KEY_FILE || path.join(here, 'token.key');
  const key = process.env.TA_AES_KEY
    ? Buffer.from(process.env.TA_AES_KEY.trim(), 'hex')
    : Buffer.from(fs.readFileSync(keyPath, 'utf8').trim(), 'hex');
  if (key.length !== 32) throw new Error('TeleAgent key missing or invalid');
  const users = path.join(dataDir, 'users');
  const accounts = fs.readdirSync(users)
    .filter((name) => name.startsWith('v1_public_'))
    .map((name) => {
      let mtime = -1;
      try { mtime = fs.statSync(path.join(users, name, 'app-auth', 'token.json')).mtimeMs; } catch {}
      return { name, mtime };
    })
    .filter((row) => row.mtime >= 0)
    .sort((a, b) => b.mtime - a.mtime);
  if (!accounts.length) throw new Error('TeleAgent 登录状态不存在，请先打开 TeleAgent 登录器');
  const tokenJson = JSON.parse(fs.readFileSync(path.join(users, accounts[0].name, 'app-auth', 'token.json'), 'utf8'));
  const raw = Buffer.from(tokenJson.encryptedToken, 'base64');
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, raw.subarray(3, 15));
  decipher.setAuthTag(raw.subarray(raw.length - 16));
  const token = Buffer.concat([decipher.update(raw.subarray(15, raw.length - 16)), decipher.final()]).toString('utf8').trim();
  if (!token) throw new Error('TeleAgent 登录令牌为空');
  const headers = { 'X-Token': token, Accept: 'application/json', 'User-Agent': 'super-agent/1.0' };
  const get = async (url) => {
    const res = await fetch(url, { headers });
    const text = await res.text();
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const json = JSON.parse(text);
    if (json && json.code !== undefined && String(json.code) !== '0' && String(json.code) !== '200' && json.success !== true) {
      throw new Error(json.msg || json.message || `TeleAgent code ${json.code}`);
    }
    return json;
  };
  const [points, center, info] = await Promise.all([
    get('https://agent.teleai.com.cn/meter/super-agent/user/portal/points/detail'),
    get('https://agent.teleai.com.cn/meter/super-agent/user/portal/companyStore/userCenter').catch(() => null),
    get('https://agent.teleai.com.cn/meter/cowork/user_info').catch(() => null),
  ]);
  const pointData = points?.data || {};
  const active = [];
  for (const group of pointData.groups || []) {
    for (const row of group.active || []) active.push(row);
  }
  const remain = Number(pointData.pointsBalance ?? 0) || 0;
  let total = active.reduce((sum, row) => sum + (Number(row.totalQuota) || 0), 0);
  if (total <= 0) {
    total = (center?.data?.activities || []).reduce((sum, row) => sum + (Number(row.total_activity_points) || 0), 0);
  }
  if (total < remain) total = remain;
  const used = Math.max(0, total - remain);
  const name = info?.data?.accountName || info?.data?.userName || 'TeleAgent 登录器';
  out({
    ok: true,
    remain,
    total,
    used,
    unit: '积分',
    name,
    plan: center?.data?.plan_display_name || '',
    models: 3,
  });
} catch (error) {
  out({ ok: false, error: String(error?.message || error) });
}
