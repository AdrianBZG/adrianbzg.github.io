#!/usr/bin/env node
/*
Browser checks and screenshots for bazaga.ai. Run from anywhere in the repository.

  audit   Accessibility, navigation, theme and layout checks on every page. Exits 1 on failure.
            node .github/skills/check-site/scripts/browser.mjs audit [--live]
  shot    One screenshot, to look at a change.
            node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/news.png --selector "#news"
            Options: --path /research/  --theme dark  --width 390  --height 844  --pad 16  --full  --live
                     --hover ".rx-social a" shows those elements as they look under the mouse
  card    Export the social card SVG to PNG and check that its text fits.
            node .github/skills/check-site/scripts/browser.mjs card [--out /tmp/card.png]

Needs Node 22+, Edge, Chrome or Chromium (or BROWSER_PATH), and internet access for the CDN styles.
It serves the working tree itself, uses a temporary browser profile and blocks Google Analytics.
*/
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { parseArgs } from 'node:util';

const ROOT = path.resolve(import.meta.dirname, '../../../..');
const LIVE = 'https://bazaga.ai';
const CARD = { svg: 'assets/img/og-card-1200x630.svg', png: 'assets/img/og-card-1200x630.png', width: 1200, height: 630 };
const AXE = {
  url: 'https://cdn.jsdelivr.net/npm/axe-core@4.14.1/axe.min.js',
  sha384: 'xt1SFg49QaDwsyt0Xfs2XAyBtYPClXl3X2q5OOLeGAUmq9jZTYIMdztpF99WdhiH',
};
// Deliberate choices by the site owner, not defects: links in text are marked by color alone,
// and the 404 page sends visitors to the homepage after three seconds.
const ACCEPTED = new Set(['link-in-text-block', 'meta-refresh']);

// Runs inside the page: luminance and contrast as WCAG defines them.
const CONTRAST = `
  const channel = value => (value /= 255) <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  const luminance = ([red, green, blue]) => 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue);
  const contrast = (one, other) => (Math.max(one, other) + 0.05) / (Math.min(one, other) + 0.05);`;

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function findBrowser() {
  const candidates = [
    process.env.BROWSER_PATH,
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    ...['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge'].map(name => `/usr/bin/${name}`),
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  ];
  const found = candidates.find(file => file && existsSync(file));
  if (!found) throw new Error('No Edge, Chrome or Chromium found. Set BROWSER_PATH to its executable.');
  return found;
}

/** Serves the working tree the way GitHub Pages does, including 404.html for unknown paths. */
async function serve(extra = {}) {
  const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpeg': 'image/jpeg', '.webp': 'image/webp' };
  const server = createServer((request, response) => {
    const url = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
    let file = path.join(ROOT, url.endsWith('/') ? `${url}index.html` : url);
    let status = 200;
    if (!extra[url] && (!file.startsWith(ROOT + path.sep) || !existsSync(file))) [status, file] = [404, path.join(ROOT, '404.html')];
    response.writeHead(status, { 'content-type': types[path.extname(file)] ?? 'application/octet-stream' });
    response.end(extra[url] ?? readFileSync(file));
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  return { base: `http://127.0.0.1:${server.address().port}`, stop: () => server.close() };
}

/** A minimal Chrome DevTools Protocol client, so the script needs no packages. */
async function openBrowser() {
  const profile = mkdtempSync(path.join(tmpdir(), 'bazaga-site-'));
  const flags = ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', '--hide-scrollbars'];
  if (process.getuid?.() === 0) flags.push('--no-sandbox');
  const child = spawn(findBrowser(), [...flags, 'about:blank'], { stdio: 'ignore' });
  const exited = new Promise(resolve => child.once('exit', resolve));

  let target;
  for (let tries = 0; tries < 120 && !target; tries++) {
    await sleep(250);
    try {
      const port = readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0];
      target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(entry => entry.type === 'page');
    } catch { /* still starting */ }
  }
  if (!target) throw new Error('The browser did not start.');

  const socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise(resolve => socket.addEventListener('open', resolve, { once: true }));
  const pending = new Map();
  const errors = [];
  let lastId = 0;
  let onLoad = () => {};
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(data);
    if (message.id) {
      const { resolve, reject } = pending.get(message.id);
      pending.delete(message.id);
      message.error ? reject(new Error(message.error.message)) : resolve(message.result);
    } else if (message.method === 'Page.loadEventFired') onLoad();
    else if (message.method === 'Runtime.exceptionThrown') {
      const { exception, text } = message.params.exceptionDetails;
      errors.push((exception?.description ?? text).split('\n')[0]);
    } else if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error') {
      errors.push(`${message.params.entry.text} ${message.params.entry.url ?? ''}`.trim());
    }
  });
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    pending.set(++lastId, { resolve, reject });
    socket.send(JSON.stringify({ id: lastId, method, params }));
  });
  for (const domain of ['Page', 'Runtime', 'Network', 'Log', 'DOM', 'CSS']) await send(`${domain}.enable`);
  await send('Network.setBlockedURLs', { urls: ['*googletagmanager.com*', '*google-analytics.com*'] });

  const browser = {
    errors,
    async run(expression) {
      const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
      if (exceptionDetails) throw new Error((exceptionDetails.exception?.description ?? exceptionDetails.text).split('\n')[0].replace(/^Error: /, ''));
      return result.value;
    },
    async screen(width, height = 850, scheme = 'light') {
      await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 768 });
      await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: scheme }, { name: 'prefers-reduced-motion', value: 'reduce' }] });
    },
    /** Loads a page. `theme` is the visitor's stored choice; `before` runs ahead of the page's own scripts. */
    async open(url, { theme, before = '', images = true } = {}) {
      const source = (theme ? `localStorage.setItem('theme', '${theme}');` : '') + before;
      const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source });
      const loaded = new Promise(resolve => { onLoad = resolve; });
      await send('Page.navigate', { url });
      await loaded;
      await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
      await browser.run(`(async () => {
        if (${images}) {
          document.querySelectorAll('img[loading=lazy]').forEach(img => { img.loading = 'eager'; });
          await Promise.all([...document.images].map(img => img.complete || new Promise(done => { img.onload = img.onerror = done; })));
        }
        await document.fonts.ready;
        await new Promise(done => setTimeout(done, 600)); // theme.js animates colors for 500 ms
      })()`);
    },
    box: (selector, pad = 0) => browser.run(`(() => {
      const element = document.querySelector(${JSON.stringify(selector)});
      if (!element) throw new Error('Nothing on the page matches ' + ${JSON.stringify(selector)});
      const { left, top, width, height } = element.getBoundingClientRect();
      const x = Math.max(0, left + scrollX - ${pad}), y = Math.max(0, top + scrollY - ${pad});
      return { x, y, width: Math.min(innerWidth - x, width + ${2 * pad}), height: height + ${2 * pad} };
    })()`),
    /** Shows every match as it looks under the mouse, until another page is opened. */
    async hover(selector) {
      const { root } = await send('DOM.getDocument', { depth: 0 });
      const { nodeIds } = await send('DOM.querySelectorAll', { nodeId: root.nodeId, selector });
      if (!nodeIds.length) throw new Error(`Nothing on the page matches ${selector}`);
      for (const nodeId of nodeIds) await send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: ['hover'] });
    },
    async click(selector) {
      const { x, y } = await browser.run(`(() => { const r = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`);
      for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
      await sleep(600);
    },
    async press(key, code, windowsVirtualKeyCode, text) {
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode, text });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode });
      await sleep(200);
    },
    async capture(clip) {
      const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: Boolean(clip), ...(clip && { clip: { scale: 1, ...clip } }) });
      return data;
    },
    async close() {
      send('Browser.close').catch(() => {});
      await Promise.race([exited, sleep(5000)]);
      child.kill();
      // Helper processes can outlive the browser for a moment and write to the profile again.
      for (let tries = 0; tries < 20 && existsSync(profile); tries++) {
        try { rmSync(profile, { recursive: true, force: true }); } catch { /* still in use */ }
        await sleep(150);
      }
    },
  };
  return browser;
}

async function audit(browser, base) {
  const axe = await (await fetch(AXE.url)).text();
  if (createHash('sha384').update(axe).digest('base64') !== AXE.sha384) throw new Error('axe-core does not match its expected hash.');

  let failed = 0;
  const check = (label, problems) => {
    failed += problems.length > 0;
    console.log(`${problems.length ? 'FAIL' : 'PASS'}  ${label}`);
    for (const problem of problems) console.log(`        ${problem}`);
  };
  const theme = () => browser.run('document.documentElement.dataset.theme');

  for (const page of ['/', '/research/', '/no-such-page']) {
    const rules = new Map();
    const missing = new Set();
    for (const colors of ['light', 'dark']) for (const width of [390, 1280]) {
      await browser.screen(width);
      await browser.open(base + page, { theme: colors });
      await browser.run(`${axe};0`);
      const found = await browser.run(`axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] })
        .then(result => result.violations.map(v => ({ id: v.id, count: v.nodes.length, help: v.help, first: v.nodes[0].target.join(' ') })))`);
      for (const { id, count, help, first } of found) {
        if (ACCEPTED.has(id)) continue;
        if (!rules.has(id)) rules.set(id, { text: `${help} (${id}): ${count} found, first at ${first}`, where: [] });
        rules.get(id).where.push(`${colors} ${width}px`);
      }
      for (const src of await browser.run('[...document.images].filter(img => !img.naturalWidth).map(img => img.src)')) missing.add(`image does not load: ${src}`);
    }
    check(`${page} accessibility and images`, [...missing, ...[...rules.values()].map(({ text, where }) => `${text} [${where.join(', ')}]`)]);
    const wide = [];
    for (const width of [320, 390, 768, 1280]) {
      await browser.screen(width);
      const extra = await browser.run('document.documentElement.scrollWidth - innerWidth');
      if (extra > 0) wide.push(`${extra}px too wide at ${width}px`);
    }
    check(`${page} fits every screen width`, wide);

    // axe measures the page at rest and cannot see icon fonts, so measure links and buttons under the mouse here.
    await browser.open(base + page);
    await browser.hover('a, button');
    const faint = await browser.run(`(() => {
      ${CONTRAST}
      const context = new OffscreenCanvas(1, 1).getContext('2d', { willReadFrequently: true });
      const painted = layers => { // in order, because some are transparent
        for (const layer of ['#fff', ...layers]) { context.fillStyle = layer; context.fillRect(0, 0, 1, 1); }
        return luminance(context.getImageData(0, 0, 1, 1).data);
      };
      const worst = new Map();
      for (const theme of ['light', 'dark']) {
        document.documentElement.dataset.theme = theme;
        for (const link of document.querySelectorAll('a, button')) for (const part of [link, ...link.querySelectorAll('*')]) {
          const icon = part.matches('i');
          const text = [...part.childNodes].some(node => node.nodeType === Node.TEXT_NODE && node.data.trim());
          if (!(icon || text) || !part.checkVisibility()) continue;
          const behind = [];
          for (let node = part; node; node = node.parentElement) behind.unshift(getComputedStyle(node).backgroundColor);
          const ratio = contrast(painted([...behind, getComputedStyle(part).color]), painted(behind));
          const named = link.closest('[class]');
          const name = '.' + named.classList[0] + (named === link ? '' : ' ' + link.localName) + (icon ? ' (icon)' : '') + ', ' + theme + ' theme';
          if (ratio < (icon ? 3 : 4.5) && !(worst.get(name)?.ratio <= ratio)) worst.set(name, { ratio, needed: icon ? 3 : 4.5 });
        }
      }
      return [...worst].map(([name, { ratio, needed }]) => name + ': contrast is ' + ratio.toFixed(2) + ':1, should be ' + needed + ':1');
    })()`);
    check(`${page} links and buttons are readable under the mouse`, faint);
  }

  // Strongest contrast between the menu icon and the bar behind it, measured on real pixels.
  const faint = [];
  for (const colors of ['light', 'dark']) {
    await browser.screen(390);
    await browser.open(`${base}/`, { theme: colors });
    const png = await browser.capture(await browser.box('.navbar-toggler'));
    const strongest = await browser.run(`(async () => {
      ${CONTRAST}
      const image = await createImageBitmap(await (await fetch('data:image/png;base64,${png}')).blob());
      const context = new OffscreenCanvas(image.width, image.height).getContext('2d');
      context.drawImage(image, 0, 0);
      const { data } = context.getImageData(0, 0, image.width, image.height);
      const bar = luminance(data);
      let strongest = 1;
      for (let i = 0; i < data.length; i += 4) strongest = Math.max(strongest, contrast(luminance(data.slice(i, i + 3)), bar));
      return strongest;
    })()`);
    if (strongest < 3) faint.push(`contrast is ${strongest.toFixed(1)}:1 in the ${colors} theme, needs 3:1`);
  }
  check('phone menu icon is visible in both themes', faint);

  await browser.screen(390);
  await browser.open(`${base}/`, { theme: 'light' });
  await browser.click('.navbar-toggler');
  const opened = await browser.run("document.querySelector('#rxNav').classList.contains('show')");
  await browser.click('#rxNav a[href="#news"]');
  const closed = await browser.run("!document.querySelector('#rxNav').classList.contains('show')");
  check('phone menu opens, then closes after choosing a section', [!opened && 'it does not open', !closed && 'it stays open over the section'].filter(Boolean));

  // Worst case: figures arrive after the jump, in a browser that does not adjust the scroll position itself.
  const lost = [];
  const holdImages = `
    new MutationObserver(records => records.forEach(record => record.addedNodes.forEach(node => {
      if (node.tagName === 'IMG' && node.loading === 'lazy') { node.dataset.held = node.src; node.removeAttribute('src'); node.loading = 'eager'; }
    }))).observe(document, { childList: true, subtree: true });
    addEventListener('DOMContentLoaded', () => { const style = document.createElement('style'); style.textContent = '* { overflow-anchor: none !important }'; document.head.append(style); });`;
  for (const width of [390, 1280]) {
    await browser.screen(width);
    for (const id of await browser.run(`[...document.querySelectorAll('#rxNav a[href^="#"]')].map(link => link.hash.slice(1))`)) {
      await browser.open(`${base}/`, { theme: 'light', before: holdImages, images: false });
      const { title, bar } = await browser.run(`(async () => {
        location.hash = '${id}';
        await new Promise(done => setTimeout(done, 200));
        const held = [...document.querySelectorAll('img[data-held]')];
        await Promise.all(held.map(img => new Promise(done => { img.onload = img.onerror = done; img.src = img.dataset.held; })));
        await new Promise(done => setTimeout(done, 200));
        return { title: document.querySelector('#${id} .rx-eyebrow, #${id} .rx-h').getBoundingClientRect().top, bar: document.querySelector('#navbar').getBoundingClientRect().bottom };
      })()`);
      if (title < bar) lost.push(`#${id} at ${width}px: its heading is hidden behind the navbar`);
      if (title > bar + 120) lost.push(`#${id} at ${width}px: lands ${Math.round(title - bar)}px below the navbar, because something above it moved`);
    }
  }
  check('section links land on their heading', lost);

  const stuck = [];
  await browser.screen(1280);
  await browser.open(`${base}/`, { theme: 'light' });
  for (const [key, code, number, text] of [['Enter', 'Enter', 13, '\r'], [' ', 'Space', 32, ' ']]) {
    const before = await theme();
    await browser.run("document.querySelector('#light-toggle').focus()");
    await browser.press(key, code, number, text);
    if (await theme() === before) stuck.push(`${code} does nothing`);
  }
  check('theme switch works from the keyboard', stuck);

  const wrong = [];
  await browser.run('localStorage.clear()');
  for (const scheme of ['light', 'dark', 'light']) {
    await browser.screen(1280, 850, scheme);
    await browser.open(`${base}/`);
    if (await theme() !== scheme) wrong.push(`shows ${await theme()} when the system is ${scheme} and nothing was chosen`);
  }
  await browser.click('#light-toggle');
  await browser.open(`${base}/research/`);
  if (await theme() !== 'dark') wrong.push('forgets the choice on the next page');
  check("theme follows the system until the visitor chooses", wrong);

  check('no script or loading errors', [...new Set(browser.errors)].filter(error => !/no-such-page|googletagmanager/.test(error)));
  console.log(`\n${failed} failed`);
  return failed === 0;
}

async function shot(browser, base, options) {
  if (!options.out) throw new Error('shot needs --out, for example --out /tmp/page.png');
  const width = Number(options.width);
  await browser.screen(width, Number(options.height), options.theme);
  await browser.open(base + options.path, { theme: options.theme });
  if (options.hover) await browser.hover(options.hover);
  let clip;
  if (options.selector) clip = await browser.box(options.selector, Number(options.pad));
  else if (options.full) clip = { x: 0, y: 0, width, height: await browser.run('document.documentElement.scrollHeight') };
  writeFileSync(options.out, await browser.capture(clip), 'base64');
  console.log(`saved ${options.out}`);
  return true;
}

async function card(browser, options) {
  // Inter comes from Google Fonts so that the export looks the same on every machine.
  const page = `<!DOCTYPE html><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=block">
    <style>body { margin: 0 } svg { display: block }</style>${readFileSync(path.join(ROOT, CARD.svg), 'utf8')}`;
  const server = await serve({ '/assets/img/card.html': page });
  try {
    await browser.screen(CARD.width, CARD.height);
    await browser.open(`${server.base}/assets/img/card.html`);
    const problems = await browser.run(`(() => {
      const ring = [...document.querySelectorAll('circle')].find(circle => (circle.getAttribute('stroke') ?? '').startsWith('url')).getBoundingClientRect();
      const problems = [...document.querySelectorAll('svg text')].filter(text => text.getBoundingClientRect().right > ring.left - 16).map(text => 'too long: ' + text.textContent);
      return document.fonts.check('700 82px Inter') ? problems : [...problems, 'the Inter font did not load'];
    })()`);
    for (const problem of problems) console.log(`FAIL  ${problem}`);
    if (problems.length) return false;
    const out = options.out ?? path.join(ROOT, CARD.png);
    writeFileSync(out, await browser.capture(), 'base64');
    console.log(`saved ${out} (${CARD.width}x${CARD.height})`);
    return true;
  } finally { server.stop(); }
}

const { values: options, positionals: [command] } = parseArgs({
  allowPositionals: true,
  options: {
    live: { type: 'boolean' }, out: { type: 'string' }, path: { type: 'string', default: '/' }, selector: { type: 'string' },
    theme: { type: 'string', default: 'light' }, width: { type: 'string', default: '1280' }, height: { type: 'string', default: '850' },
    pad: { type: 'string', default: '0' }, full: { type: 'boolean' }, hover: { type: 'string' },
  },
});
const commands = { audit, shot, card: (browser, base, values) => card(browser, values) };
if (!commands[command]) {
  console.error(readFileSync(import.meta.filename, 'utf8').split('/*')[1].split('*/')[0].trim());
  process.exit(2);
}
const server = options.live ? { base: LIVE, stop() {} } : await serve();
const browser = await openBrowser();
try {
  process.exitCode = await commands[command](browser, server.base, options) ? 0 : 1;
} catch (error) {
  console.error(`Error: ${error.message}`);
  process.exitCode = 1;
} finally {
  await browser.close();
  server.stop();
}
