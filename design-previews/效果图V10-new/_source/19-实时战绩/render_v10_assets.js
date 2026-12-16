const { chromium } = require('playwright');
const path = require('path');
(async()=>{
  const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
  const browser = await chromium.launch({headless:true, executablePath: exe, args:['--no-sandbox','--allow-file-access-from-files']});
  const dir = __dirname;
  // bg from record.html?only=1&bg=1
  const p0 = await browser.newPage({viewport:{width:582,height:1500}, deviceScaleFactor:2});
  await p0.goto('file://' + path.join(dir,'record.html') + '?only=1&bg=1', {waitUntil:'load'});
  await p0.evaluate(()=>{document.documentElement.style.background='transparent';document.body.style.background='transparent';});
  await p0.waitForTimeout(500);
  await p0.screenshot({path: path.join(dir,'record_bg_v10.png'), omitBackground:true});
  await p0.close();
  const page = await browser.newPage({viewport:{width:800,height:700}, deviceScaleFactor:2});
  await page.goto('file://' + path.join(dir,'parts.html'), {waitUntil:'load'});
  await page.waitForTimeout(600);
  const jobs = [
    ['#s_header','record_title_v10.png'],
    ['#s_thead','record_thead_v10.png'],
    ['#s_rowlive','record_row_live_v10.png'],
    ['#s_rowsold','record_row_sold_v10.png'],
    ['#s_watch','record_watch_v10.png'],
    ['#s_toggle','record_toggle_track_v10.png'],
    ['#s_knob','record_toggle_knob_v10.png'],
    ['#s_close','record_close_v10.png'],
    ['#s_cuotitle','record_cuo_title_v10.png'],
    ['#s_cuoline','record_cuo_line_v10.png'],
  ];
  for (const [sel, out] of jobs){
    await page.evaluate((s)=>{ document.querySelectorAll('.shot').forEach(e=>{ e.style.visibility = (e.matches(s) ? 'visible' : 'hidden'); }); }, sel);
    await page.waitForTimeout(60);
    const el = await page.$(sel);
    await el.screenshot({path: path.join(dir,out), omitBackground:true});
    console.log('rendered', out);
  }
  await browser.close();
})();
