// Minimal Chrome DevTools Protocol helper (Node >= 22: global WebSocket + fetch).
// Each launch gets its own profile and a port chosen by Chrome (--remote-debugging-port=0),
// so parallel or leftover headless Chromes can never be mistaken for ours.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
export async function launch() {
  const dir = mkdtempSync(path.join(tmpdir(), 'film-chrome-'));
  const proc = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`,
    '--hide-scrollbars', '--disable-gpu', '--disable-dev-shm-usage', '--no-first-run', '--no-default-browser-check', '--force-device-scale-factor=1', 'about:blank'], { stdio: 'ignore' });
  const cleanup = () => { try { proc.kill(); } catch {} try { rmSync(dir, { recursive: true, force: true }); } catch {} };
  let port;
  for (let i = 0; i < 100 && !port; i++) { try { port = +readFileSync(path.join(dir, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch {} if (!port) await new Promise(r => setTimeout(r, 100)); }
  if (!port) { cleanup(); throw new Error('Chrome did not start'); }
  let tabs = [];
  for (let i = 0; i < 50 && !tabs.length; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch {} if (!tabs.length) await new Promise(r => setTimeout(r, 100)); }
  const page = tabs.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise(r => ws.addEventListener('open', r, { once: true }));
  let id = 0; const pending = new Map(); const waiters = [];
  ws.addEventListener('message', e => { const m = JSON.parse(e.data);
    if (m.id && pending.has(m.id)) { const { res, rej } = pending.get(m.id); pending.delete(m.id); m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); }
    else if (m.method) waiters.filter(w => w.method === m.method).forEach(w => { waiters.splice(waiters.indexOf(w), 1); w.res(m.params); }); });
  const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })); });
  const once = method => new Promise(res => waiters.push({ method, res }));
  let closing = false;
  process.on('exit', cleanup);
  for (const sig of ['SIGINT', 'SIGTERM', 'uncaughtException', 'unhandledRejection']) process.on(sig, e => { console.error('render aborted:', e); cleanup(); process.exit(1); });
  ws.addEventListener('close', () => { if (!closing) { console.error('Chrome connection closed unexpectedly'); cleanup(); process.exit(1); } });
  await send('Page.enable');
  return { send, once, close: () => { closing = true; ws.close(); cleanup(); } };
}
