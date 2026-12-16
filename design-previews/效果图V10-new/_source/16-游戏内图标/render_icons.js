const { chromium } = require('playwright');
const path = require('path');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox']});
  const page = await browser.newPage({viewport:{width:1200,height:600}, deviceScaleFactor:2});
  const dir = '/Volumes/SSD/qing/design-previews/效果图V10-new/_source/16-游戏内图标';
  await page.goto('file://' + path.join(dir, 'icons.html'));
  await page.waitForTimeout(300);
  const ids = ['ic-menu','ic-play','ic-cards','ic-headset','ic-list','ic-mic','ic-smile'];
  for(const id of ids){
    const el = await page.$('#'+id);
    await el.screenshot({path: path.join(dir, 'icon_'+id.replace('ic-','')+'.png'), omitBackground:true});
  }
  await browser.close();
  console.log('done');
})();
