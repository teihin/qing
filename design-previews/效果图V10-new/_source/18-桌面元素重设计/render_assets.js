const { chromium } = require('playwright');
const path = require('path');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox','--allow-file-access-from-files']});
  const page = await browser.newPage({viewport:{width:800,height:400}, deviceScaleFactor:2});
  const dir = '/Volumes/SSD/qing/design-previews/效果图V10-new/_source/18-桌面元素重设计';
  const jobs = [
    ['capsule.html','capsule_bg.png'],
    ['chip.html','bf_chip.png'],
    ['logo.html','dijiuhwang_logo.png'],
  ];
  for(const [html,png] of jobs){
    await page.goto('file://' + path.join(dir, html));
    await page.waitForTimeout(500);
    const el = await page.$('.box');
    await el.screenshot({path: path.join(dir, png), omitBackground:true});
    console.log('rendered', png);
  }
  await browser.close();
})();