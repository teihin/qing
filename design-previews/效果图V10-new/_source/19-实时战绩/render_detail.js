const { chromium } = require('playwright');
const path = require('path');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox','--allow-file-access-from-files']});
  const page = await browser.newPage({viewport:{width:1500,height:2500}, deviceScaleFactor:1});
  await page.goto('file://' + path.join(__dirname,'detail.html'), {waitUntil:'load'});
  await page.waitForTimeout(600);
  const out = path.resolve(__dirname, '..', '..', '19-实时战绩', '02-战绩细节展示.png');
  await page.screenshot({path: out});
  console.log('saved', out);
  await browser.close();
})();
