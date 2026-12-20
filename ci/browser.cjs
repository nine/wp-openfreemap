const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright-core');

const [mapUrl, mapFreeUrl] = process.argv.slice(2);
const origin = new URL(mapUrl).origin;
const plugin = '/wp-content/plugins/wp-openfreemap/';
const mapLibre = `${plugin}vendor/maplibre-gl/`;

async function openPage(context, url) {
  const page = await context.newPage();
  const requests = [];
  const errors = [];
  page.on('request', request => requests.push(new URL(request.url()).pathname));
  page.on('pageerror', error => errors.push(error.message));
  const response = await page.goto(url);
  assert.ok(response?.ok(), `WordPress did not serve ${url}: ${response?.status()}`);
  return { page, requests, errors };
}

async function main() {
  const browser = await chromium.launch({
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  try {
    const context = await browser.newContext({ serviceWorkers: 'block' });
    const blocked = [];
    let styleRequests = 0;
    await context.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) {
        blocked.push(url.href);
        await route.abort();
      } else if (url.pathname === `${plugin}vendor/openfreemap/styles/bright`) {
        styleRequests += 1;
        await route.fulfill({ path: path.join(__dirname, 'style.json'), contentType: 'application/json' });
      } else {
        await route.continue();
      }
    });

    const map = await openPage(context, mapUrl);
    const container = map.page.locator('.openfreemap');
    const canvas = container.locator('canvas.maplibregl-canvas');
    const marker = container.locator('.maplibregl-marker');
    const popup = container.locator('.maplibregl-popup-content').getByText('Local test popup');
    await Promise.all([canvas, marker, popup].map(element => element.waitFor({ state: 'visible' })));

    // Sample a corner away from the marker and controls. A visible but unpainted
    // WebGL canvas would still pass the DOM assertions above.
    const screenshot = await canvas.screenshot({ scale: 'css' });
    const rgb = await map.page.evaluate(async base64 => {
      const image = new Image();
      image.src = `data:image/png;base64,${base64}`;
      await image.decode();
      const sample = document.createElement('canvas').getContext('2d');
      sample.drawImage(image, 0, 0);
      return [...sample.getImageData(25, 25, 1, 1).data].slice(0, 3);
    }, screenshot.toString('base64'));
    assert.deepEqual(rgb, [54, 117, 121], 'The local style should paint the map background');
    assert.ok(styleRequests > 0, 'Expected a request for the local style fixture');
    for (const asset of [
      `${plugin}assets/loader.js`, `${plugin}assets/openfreemap.js`,
      `${mapLibre}maplibre-gl.mjs`, `${mapLibre}maplibre-gl.css`,
    ]) {
      assert.ok(map.requests.includes(asset), `Missing request for ${asset}`);
    }
    assert.deepEqual(map.errors, [], 'Unexpected JavaScript errors on the map page');

    const mapFree = await openPage(context, mapFreeUrl);
    await mapFree.page.getByText('This page contains no map.').waitFor();
    assert.equal(await mapFree.page.locator('.openfreemap').count(), 0);
    assert.deepEqual(mapFree.requests.filter(url => url.startsWith(mapLibre)), [],
      'The map-free page must not fetch MapLibre JS or CSS');
    assert.deepEqual(mapFree.errors, [], 'Unexpected JavaScript errors on the map-free page');
    assert.deepEqual(blocked, [], 'Pages attempted to use resources outside WordPress');
    console.log('Chromium: map painted, marker and popup visible, and no MapLibre requests on the map-free page.');
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
