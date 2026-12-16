const { chromium } = require('playwright');
const path = require('path');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox']});
  const page = await browser.newPage({viewport:{width:600,height:400}, deviceScaleFactor:2});
  const dir = '/Volumes/SSD/qing/design-previews/效果图V10-new/_source/17-空位图标';
  await page.goto('file://' + path.join(dir, 'seat_icon.html'));
  await page.waitForTimeout(300);
  const el = await page.$('#seat');
  await el.screenshot({path: path.join(dir, 'seat_icon.png'), omitBackground:true});
  await browser.close();
  console.log('done');
})();
