import { launch } from './cdp.mjs';
import { writeFileSync, mkdirSync, rmSync } from 'node:fs';
const FPS = 25, DUR = 120, dir = new URL('./frames/', import.meta.url);
rmSync(dir, { recursive: true, force: true }); mkdirSync(dir);
const c = await launch(9335);
await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
const loaded = c.once('Page.loadEventFired');
await c.send('Page.navigate', { url: new URL('./capture.html?capture', import.meta.url).href }); await loaded;
await c.send('Runtime.evaluate', { expression: 'document.fonts.ready', awaitPromise: true });
const t0 = Date.now();
for (let i = 0; i < FPS * DUR; i++) {
  await c.send('Runtime.evaluate', { expression: `renderAt(${i / FPS})` });
  const { data } = await c.send('Page.captureScreenshot', { format: 'jpeg', quality: 88, optimizeForSpeed: true });
  writeFileSync(new URL(`f${String(i).padStart(5, '0')}.jpg`, dir), Buffer.from(data, 'base64'));
  if (i % 250 === 0) console.log(`frame ${i}/${FPS * DUR} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
}
console.log('done', ((Date.now() - t0) / 1000).toFixed(0) + 's'); c.close();
