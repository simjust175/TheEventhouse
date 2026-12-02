// Restart-persistence and restore rehearsal (issue #2, acceptance step 7), against a running server.
// Uses a harmless marker record (a contact named "Ops drill <stamp>") and records the evidence in
// <out>/ops-drill.json, which tools/e2e-acceptance.mjs merges into its step-7 result.
//
//   TEH_E2E_PASSWORD=<owner password> node tools/ops-drill.mjs <command> [--base URL] [--out qa/staging]
//
// The drill, in order (docs/09_DEPLOYMENT_RENDER.md, steps 7–8):
//   mark            create the marker record
//   (restart the service)
//   verify-restart  the marker is still there
//   (on the server: cd server && python tools/backup.py --out /var/data/backups)
//   delete-marker   delete it, as if data had been lost after the backup
//   (on the server: python tools/restore.py /var/data/backups/<archive> --on-next-start, then restart)
//   verify-restore  the marker is back: the backup restored the data
//   cleanup         delete the marker for good
import { request as pwRequest } from 'playwright-core';
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';

const arg = (k, d) => { const i = process.argv.indexOf(k); return i > -1 ? process.argv[i + 1] : d; };
const cmd = process.argv[2];
const BASE = arg('--base', 'http://127.0.0.1:4870/').replace(/\/?$/, '/');
const OUT = arg('--out', BASE.startsWith('https://') ? 'qa/staging' : 'qa/acceptance');
const PASSWORD = process.env.TEH_E2E_PASSWORD;
const COMMANDS = ['mark', 'verify-restart', 'delete-marker', 'verify-restore', 'cleanup'];
if (!COMMANDS.includes(cmd) || !PASSWORD) {
  console.error(`Usage: TEH_E2E_PASSWORD=... node tools/ops-drill.mjs <${COMMANDS.join('|')}> [--base URL] [--out DIR]`);
  process.exit(2);
}
mkdirSync(OUT, { recursive: true });
const FILE = `${OUT}/ops-drill.json`;
const state = existsSync(FILE) ? JSON.parse(readFileSync(FILE, 'utf8')) : {};
if (cmd !== 'mark' && (!state.marker || state.base !== BASE)) { console.error(`No drill marker for ${BASE}: run "mark" first.`); process.exit(2); }

const api = await pwRequest.newContext({ baseURL: BASE, extraHTTPHeaders: { Origin: BASE.replace(/\/$/, '') } });
const health = await (await api.get('api/health')).json();
const login = await api.post('api/auth/login', { data: { username: 'owner', password: PASSWORD } });
if (!login.ok()) { console.error('Owner login failed: ' + await login.text()); process.exit(1); }
const csrf = (await login.json()).csrf;
const call = (method, p, data) => api.fetch('api/' + p, { method, data, headers: { 'x-csrf-token': csrf } });
const markerExists = async () => (await call('GET', `records/contacts/${state.marker.id}`)).status() === 200;
const now = () => new Date().toISOString();

let ok = true, msg = '';
if (cmd === 'mark') {
  const name = 'Ops drill ' + Date.now().toString(36);
  const r = await call('POST', 'records/contacts', { name, notes: 'Temporary marker for the restart and restore rehearsal. Safe to delete.' });
  const rec = await r.json();
  ok = r.status() === 201 || r.status() === 200;
  Object.assign(state, { base: BASE, commit: health.commit || null, marker: { id: rec.id, name, created_at: now() },
    restart_verified: false, restore_verified: false, restart: null, restore: null });
  msg = ok ? `Marker "${name}" (#${rec.id}) created. Now restart the service, then run verify-restart.` : JSON.stringify(rec);
} else if (cmd === 'verify-restart') {
  ok = await markerExists();
  state.restart_verified = ok;
  state.restart = { checked_at: now(), commit: health.commit || null };
  msg = ok ? 'The marker survived the restart. Next: take a backup on the server, then run delete-marker.' : 'The marker is missing after the restart: data did NOT persist.';
} else if (cmd === 'delete-marker') {
  const r = await call('DELETE', `records/contacts/${state.marker.id}`);
  ok = r.ok() && !(await markerExists());
  state.restore = { marker_deleted_at: now() };
  msg = ok ? 'Marker deleted. Now restore the backup taken before this step (--on-next-start), restart, then run verify-restore.' : 'Could not delete the marker.';
} else if (cmd === 'verify-restore') {
  ok = !!state.restore?.marker_deleted_at && await markerExists();
  state.restore_verified = ok;
  state.restore = { ...state.restore, checked_at: now(), commit: health.commit || null };
  msg = ok ? 'The marker is back: the backup restored the data.' : 'The marker is not back: the restore did NOT bring the data back.';
} else if (cmd === 'cleanup') {
  if (await markerExists()) await call('DELETE', `records/contacts/${state.marker.id}`);
  ok = !(await markerExists());
  state.cleaned_up_at = now();
  msg = ok ? 'Marker removed.' : 'Marker still present.';
}
writeFileSync(FILE, JSON.stringify(state, null, 2));
await api.dispose();
console.log((ok ? 'OK   ' : 'FAIL ') + msg);
process.exit(ok ? 0 : 1);
