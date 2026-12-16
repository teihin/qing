const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox','--allow-file-access-from-files']});
  const dir = __dirname;
  const html = 'file://' + path.join(dir, 'record.html');
  // 1) full in-game mockup 750x1624
  const p1 = await browser.newPage({viewport:{width:750,height:1624}, deviceScaleFactor:1});
  await p1.goto(html, {waitUntil:'load'});
  await p1.waitForTimeout(600);
  const outDir = path.resolve(dir, '..', '..', '19-实时战绩');
  fs.mkdirSync(outDir, {recursive:true});
  await p1.screenshot({path: path.join(outDir, '01-实时战绩-实机效果.png')});
  await p1.close();
  // 2) panel only @2x
  const p2 = await browser.newPage({viewport:{width:582,height:1500}, deviceScaleFactor:2});
  await p2.goto(html + '?only=1', {waitUntil:'load'});
  await p2.waitForTimeout(600);
  await p2.screenshot({path: path.join(dir, 'panel.png'), omitBackground:true});
  await p2.close();
  console.log('done');
  await browser.close();
})();
