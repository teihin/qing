const { chromium } = require('playwright');
const path = require('path');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox']});
  const page = await browser.newPage({viewport:{width:750,height:1310}, deviceScaleFactor:2});
  const dir = '/Volumes/SSD/qing/design-previews/效果图V10-new/_source/18-桌面元素重设计';
  await page.goto('file://' + path.join(dir, 'detail.html'));
  await page.waitForTimeout(500);
  await page.screenshot({path: '/Volumes/SSD/qing/design-previews/效果图V10-new/18-桌面元素重设计/02-元素细节展示.png'});
  await browser.close();
  console.log('detail done');
})();
