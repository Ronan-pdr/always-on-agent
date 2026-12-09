import { launch } from './cdp.mjs';
import { writeFileSync, mkdirSync } from 'node:fs';
const times = process.argv.slice(2).map(Number);
mkdirSync(new URL('./stills/', import.meta.url), { recursive: true });
const c = await launch(9334);
await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
const loaded = c.once('Page.loadEventFired');
await c.send('Page.navigate', { url: new URL('./capture.html?capture', import.meta.url).href }); await loaded;
await c.send('Runtime.evaluate', { expression: 'document.fonts.ready', awaitPromise: true });
const err = await c.send('Runtime.evaluate', { expression: 'typeof window.renderAt' }); console.log('renderAt:', err.result.value);
for (const t of times) {
  await c.send('Runtime.evaluate', { expression: `renderAt(${t})` });
  const { data } = await c.send('Page.captureScreenshot', { format: 'jpeg', quality: 70 });
  writeFileSync(new URL(`./stills/t${t}.jpg`, import.meta.url), Buffer.from(data, 'base64'));
}
console.log('stills', times.join(' ')); c.close();
