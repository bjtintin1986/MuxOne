import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const home = os.homedir();
const localState = path.join(home, 'AppData/Roaming/Freebuff/Local State');
const secretsPath = path.join(home, '.config/freebuff-desktop/state.json.auth-secrets.json');
if (!fs.existsSync(localState) || !fs.existsSync(secretsPath)) throw new Error('Freebuff Desktop login state not found.');
const local = JSON.parse(fs.readFileSync(localState, 'utf8'));
const raw = Buffer.from(local.os_crypt.encrypted_key, 'base64');
if (raw.subarray(0, 5).toString() !== 'DPAPI') throw new Error('unexpected Freebuff safeStorage prefix');
const b64 = raw.subarray(5).toString('base64');
const ps = "Add-Type -AssemblyName System.Security; $b=[Convert]::FromBase64String('" + b64 + "'); $p=[System.Security.Cryptography.ProtectedData]::Unprotect($b,$null,[System.Security.Cryptography.DataProtectionScope]::CurrentUser); [Convert]::ToBase64String($p)";
const key = Buffer.from(execFileSync('powershell', ['-NoProfile', '-Command', ps], { encoding: 'utf8' }).trim(), 'base64');
if (key.length !== 32) throw new Error('bad key length');
const secrets = JSON.parse(fs.readFileSync(secretsPath, 'utf8'));
function decrypt(value) {
  const b = Buffer.from(value, 'base64');
  if (b.subarray(0, 3).toString() !== 'v10') return '';
  const d = crypto.createDecipheriv('aes-256-gcm', key, b.subarray(3, 15));
  d.setAuthTag(b.subarray(b.length - 16));
  return Buffer.concat([d.update(b.subarray(15, b.length - 16)), d.final()]).toString('utf8');
}
let token = '';
const authKey = 'auth/' + crypto.createHash('sha256').update('https://www.codebuff.com').digest('hex');
if (typeof secrets[authKey] === 'string') {
  const text = decrypt(secrets[authKey]);
  try {
    const auth = JSON.parse(text);
    if (typeof auth?.token === 'string' && auth.token.trim()) token = auth.token.trim();
  } catch {}
}
if (!token) {
  for (const v of Object.values(secrets)) {
    const text = decrypt(v);
    if (!text) continue;
    try {
      const parsed = JSON.parse(text);
      if (typeof parsed?.token === 'string' && parsed.token.trim()) { token = parsed.token.trim(); break; }
    } catch {
      if (/^[0-9a-f-]{36}$/i.test(text)) { token = text; break; }
    }
  }
}
if (!token) throw new Error('Freebuff session token not found in Desktop state.');
fs.writeFileSync(path.join(here, 'freebuff-token.txt'), token);
console.log('Freebuff sidecar token ready.');
