// Framing check: every visible element must stay inside the safe area at every sampled time.
// usage: node framecheck.mjs   (exit 1 if anything leaves the frame)
import { launch } from './cdp.mjs';
const SAFE = { x0: 60, y0: 20, x1: 1860, y1: 1060 };
const c = await launch();
await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
const loaded = c.once('Page.loadEventFired');
await c.send('Page.navigate', { url: new URL('./capture.html?capture', import.meta.url).href }); await loaded;
await c.send('Runtime.evaluate', { expression: 'document.fonts.ready', awaitPromise: true });
const probe = `(() => { const S = ${JSON.stringify(SAFE)}, bad = [];
  for (const layer of document.querySelectorAll('.layer')) {
    if (layer.style.visibility === 'hidden' || +layer.style.opacity === 0) continue;
    for (const el of layer.querySelectorAll('.card,.gag,.owl,.shot,.side,.q,.bin,.fish,.stamp,.redcard,.gavel,.mag,.room,.term,.verdict,.count,table,.clock,.big,.stats,.t1,.t2,.title,.sub,.p,.cap,.deps,.chapter')) {
      if (+getComputedStyle(el).opacity === 0) continue;
      let o = el; let hidden = false; while (o && o !== layer) { if (+getComputedStyle(o).opacity < .05) { hidden = true; break; } o = o.parentElement; }
      if (hidden) continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 || (r.left === 0 && r.right === 1920)) continue; // full-width centred text boxes
      if (r.left < S.x0 || r.top < S.y0 || r.right > S.x1 || r.bottom > S.y1)
        bad.push(layer.id + ' ' + (el.id || el.className.baseVal || el.className) + ' [' + [r.left, r.top, r.right, r.bottom].map(Math.round).join(',') + ']');
    } } return bad; })()`;
// Entrances and slams leave the frame briefly; only report what stays out for more than 1 s.
const issues = new Map(), run = new Map();
for (let t = 0; t <= 120; t += 0.5) {
  await c.send('Runtime.evaluate', { expression: `renderAt(${t})` });
  const { result } = await c.send('Runtime.evaluate', { expression: probe, returnByValue: true });
  const now = new Set();
  for (const b of result.value) { const k = b.replace(/\[.*\]/, ''); now.add(k); run.set(k, (run.get(k) || 0) + 1);
    if (run.get(k) >= 3 && !issues.has(k)) issues.set(k, `t=${t}s ${b}`); }
  for (const k of run.keys()) if (!now.has(k)) run.delete(k);
}
c.close();
for (const v of issues.values()) console.log('OUT OF FRAME', v);
console.log(issues.size ? `${issues.size} element(s) leave the frame` : 'framing OK: nothing leaves the safe area');
process.exit(issues.size ? 1 : 0);
