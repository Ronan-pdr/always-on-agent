import { launch } from './cdp.mjs';
import { writeFileSync, mkdirSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
// Frames go to a local temp dir by default: thousands of files inside a synced folder (OneDrive, iCloud) make renders die midway.
const FPS = 25, DUR = 120, dir = pathToFileURL(path.resolve(process.env.FRAMES_DIR || path.join(tmpdir(), 'always-on-film-frames')) + '/');
// RESUME=1 keeps frames already rendered, so a crashed run picks up where it stopped.
if (!process.env.RESUME) rmSync(dir, { recursive: true, force: true });
mkdirSync(dir, { recursive: true });
const c = await launch();
await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
const loaded = c.once('Page.loadEventFired');
await c.send('Page.navigate', { url: new URL('./capture.html?capture', import.meta.url).href }); await loaded;
await c.send('Runtime.evaluate', { expression: 'document.fonts.ready', awaitPromise: true });
const t0 = Date.now();
for (let i = 0; i < FPS * DUR; i++) {
  if (existsSync(new URL(`f${String(i).padStart(5, '0')}.jpg`, dir))) continue;
  await c.send('Runtime.evaluate', { expression: `renderAt(${i / FPS})` });
  const { data } = await c.send('Page.captureScreenshot', { format: 'jpeg', quality: 88, optimizeForSpeed: true });
  try { writeFileSync(new URL(`f${String(i).padStart(5, '0')}.jpg`, dir), Buffer.from(data, 'base64')); }
  catch (e) { console.error(`cannot write frame ${i}:`, e.message); process.exit(1); }
  if (i % 250 === 0) console.log(`frame ${i}/${FPS * DUR} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
}
console.log('done', ((Date.now() - t0) / 1000).toFixed(0) + 's'); c.close();
