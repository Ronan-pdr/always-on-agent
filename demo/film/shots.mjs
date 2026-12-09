import { launch } from './cdp.mjs';
import { writeFileSync } from 'node:fs';
const R = 'https://github.com/Ronan-pdr/always-on-agent';
const shots = [
  ['findings', `${R}/issues?q=is%3Aopen+label%3Atype%3Afinding`],
  ['issue7', `${R}/issues/7`],
  ['report', `${R}/blob/main/reports/2026-12-09-incident-triage.md`],
];
const c = await launch();
await c.send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await c.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
for (const [name, url] of shots) {
  const loaded = c.once('Page.loadEventFired');
  await c.send('Page.navigate', { url }); await loaded; await new Promise(r => setTimeout(r, 2500));
  const { data } = await c.send('Page.captureScreenshot', { format: 'jpeg', quality: 82 });
  writeFileSync(new URL(`./shots/${name}.jpg`, import.meta.url), Buffer.from(data, 'base64')); console.log('shot', name);
}
c.close();
