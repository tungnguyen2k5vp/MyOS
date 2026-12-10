const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require('../../EnglishFlow/node_modules/playwright');

(async () => {
  const info = JSON.parse(await fs.readFile(process.argv[2], 'utf8'));
  const phase = process.argv[3] || 'after';
  const out = path.join(info.artifact, phase);
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({headless: true, executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe'});
  const report = {fixture: true, phase, images: [], checks: [], errors: []};
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 900}, reducedMotion: 'reduce'});
    page.on('pageerror', error => report.errors.push(error.message));
    await page.goto(info.base);
    await page.locator('#pairing').fill((await fs.readFile(path.join(info.data, 'pairing-secret.txt'), 'utf8')).trim());
    await page.locator('#login-form button').click();
    await page.locator('#shell').waitFor({state: 'visible'});
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({width, height: width === 1440 ? 900 : 844});
      for (const route of ['overview', 'apps', 'education', 'knowledge', 'developer', 'github']) {
        await page.goto(info.base + '/#' + route);
        await page.locator('#content[aria-busy=false]').waitFor();
        await page.waitForFunction(() => document.querySelector('#content').children.length > 0);
        const scroll = await page.evaluate(async () => {
          const positions = [];
          for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * .8) {
            scrollTo(0, y);
            positions.push(scrollY);
            await new Promise(resolve => requestAnimationFrame(resolve));
          }
          scrollTo(0, document.documentElement.scrollHeight);
          return {positions, height: document.documentElement.scrollHeight, viewportHeight: innerHeight, bottomY: scrollY, reachedBottom: scrollY + innerHeight >= document.documentElement.scrollHeight - 2, overflow: document.documentElement.scrollWidth > innerWidth};
        });
        assert(scroll.reachedBottom, route + ' bottom');
        if (phase === 'after') assert(!scroll.overflow, route + ' ' + width + ' overflow');
        await page.evaluate(() => scrollTo(0, 0));
        const imagePath = path.join(out, route + '-' + width + '.png');
        await page.screenshot({path: imagePath, fullPage: true});
        report.images.push({route, width, height: width === 1440 ? 900 : 844, path: imagePath, observedAt: new Date().toISOString(), scope: 'isolated fixture', scroll});
      }
    }
    if (phase === 'after') {
      await page.goto(info.base+'/#education?tab=queue');
      await page.getByRole('button',{name:/^Xem và duyệt /}).first().click();
      await page.locator('#education-review-title').waitFor();
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:width===1440?900:844});
        if(width<900)await page.getByRole('button',{name:'Nội dung',exact:true}).click();
        await page.evaluate(()=>scrollTo(0,0));
        const action=await page.getByRole('button',{name:'Mở phiếu duyệt',exact:true}).boundingBox();
        const reading=await page.locator('#education-reading-title').boundingBox();
        assert(action.y+action.height<(width===1440?900:844),'Review action in first viewport');
        assert(reading.y<(width===1440?900:844),'Review content in first viewport');
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
        const imagePath=path.join(out,'review-'+width+'.png');
        await page.screenshot({path:imagePath,fullPage:true});
        report.images.push({route:'education review',width,height:width===1440?900:844,path:imagePath,observedAt:new Date().toISOString(),scope:'isolated fixture'});
      }
      await page.getByRole('button',{name:'Mở phiếu duyệt',exact:true}).click();
      await page.getByRole('button',{name:'Lưu quyết định',exact:true}).click();
      await page.locator('#education-reviewer[aria-invalid=true]').waitFor();
      const validationPath=path.join(out,'review-inline-error-320.png');
      await page.screenshot({path:validationPath,fullPage:true});
      report.images.push({route:'education review inline validation',width:320,height:844,path:validationPath,observedAt:new Date().toISOString(),scope:'isolated fixture'});
      report.checks.push('Review title, primary action and first content at 1440/390/320, empty submit shows inline errors');
      await page.setViewportSize({width: 390, height: 844});
      await page.goto(info.base + '/#overview');
      await page.locator('#content[aria-busy=false]').waitFor();
      await page.locator('#menu').focus();
      await page.keyboard.press('Enter');
      await page.locator('#navigation-drawer[open]').waitFor();
      assert(await page.locator('#navigation-drawer').evaluate(dialog => dialog.contains(document.activeElement)));
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#menu').evaluate(control => control === document.activeElement), true);
      await page.locator('#menu').click();
      await page.locator('#navigation-drawer [data-page=apps]').click();
      await page.locator('#content[aria-busy=false]').waitFor();
      assert.equal(await page.locator('#navigation-drawer[open]').count(), 0);
      assert.equal(await page.locator('#main').evaluate(control => control === document.activeElement), true);
      const opener = page.getByRole('button', {name: 'Lệnh nhanh · Ctrl+K', exact: true});
      await opener.focus();
      await page.keyboard.press('Control+k');
      await page.locator('.command-palette[open]').waitFor();
      await page.keyboard.press('ArrowDown');
      assert.equal(await page.evaluate(() => document.activeElement.getAttribute('role')), 'option');
      await page.keyboard.press('Escape');
      assert.equal(await opener.evaluate(control => control === document.activeElement), true);
      assert.equal(await page.locator('#scan').isVisible(), false);
      assert.equal(await page.locator('#global-connected-field').isVisible(), false);
      await page.goto(info.base + '/#projects');
      await page.locator('#content[aria-busy=false]').waitFor();
      assert.equal(await page.locator('#scan').isVisible(), true);
      await page.evaluate(() => notice('Fixture success'));
      await page.getByRole('button', {name: 'Đóng thông báo', exact: true}).click();
      assert.equal(await page.locator('#notice').isVisible(), false);
      report.checks.push('Drawer keyboard/Escape/focus, navigation focus, palette keyboard/return focus, route-specific scan/search, dismissible notice');
      const contrast = await page.evaluate(() => {
        const rgb = hex => hex.replace('#', '').match(/../g).map(value => parseInt(value, 16) / 255).map(value => value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4);
        const luminance = hex => rgb(hex).reduce((sum, value, i) => sum + value * [.2126, .7152, .0722][i], 0);
        const pairs = [['#203553', '#f4f6f9'], ['#56677e', '#ffffff'], ['#65768c', '#ffffff'], ['#ffffff', '#285b9c'], ['#405773', '#eaf0f7'], ['#a43337', '#fae9e9']];
        return pairs.map(([foreground, background]) => {const a = luminance(foreground), b = luminance(background); return {foreground, background, ratio: (Math.max(a, b) + .05) / (Math.min(a, b) + .05)};});
      });
      assert(contrast.every(pair => pair.ratio >= 4.5), JSON.stringify(contrast));
      report.contrast = contrast;
      await page.setViewportSize({width:1440,height:900});
      for(const route of ['projects','setup','integrations','career','jobs','notifications','automation','productivity','disk','settings','search?q=fixture']){
        await page.goto(info.base+'/#'+route);
        await page.locator('#content[aria-busy=false]').waitFor();
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,route+' desktop overflow');
      }
      await page.setViewportSize({width:320,height:844});
      for(const route of ['projects','setup','integrations','career','jobs','notifications','automation','productivity','disk','settings','search?q=fixture']){
        await page.goto(info.base+'/#'+route);
        await page.locator('#content[aria-busy=false]').waitFor();
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,route+' 320 overflow');
      }
      report.checks.push('17 routes at desktop and 320px without document overflow');
      await page.goto(info.base+'/#search?q=fixture');
      await page.getByRole('button',{name:'Fixture ghi chú UX',exact:true}).waitFor();
      await page.reload();
      await page.getByRole('button',{name:'Fixture ghi chú UX',exact:true}).waitFor();
      report.checks.push('Same-session search reload returns results with a fresh request generation');
      for(let turn=0;turn<2;turn++){
        if(turn)await page.reload();
        await page.locator('#content[aria-busy=false]').waitFor();
        await page.keyboard.press('Control+k');
        await page.locator('#palette-query').fill('Fixture ghi chú UX');
        await page.getByRole('option',{name:/^Fixture ghi chú UX/}).waitFor();
        await page.keyboard.press('Escape');
      }
      await page.goto(info.base+'/#notifications?severity=error');
      await page.locator('#notification-severity').waitFor();
      assert.equal(await page.locator('#notification-severity').inputValue(),'error');
      const oldSeverity=await page.locator('#notification-severity').elementHandle();
      await page.locator('#notification-severity').selectOption('warning');
      await oldSeverity.waitForElementState('hidden');
      assert.equal(await page.locator('#notification-severity').inputValue(),'warning');
      report.checks.push('Palette search survives reload and deep-linked notification filter remains editable');
      let releaseOld;
      const oldResponse=new Promise(resolve=>{releaseOld=resolve;});
      await page.route('**/api/projects',async route=>{
        await oldResponse;
        await route.fulfill({status:500,json:{error:'Late fixture project failure'}});
      },{times:1});
      const oldRequest=page.waitForRequest(request=>new URL(request.url()).pathname==='/api/projects');
      await page.evaluate(()=>{location.hash='projects';});
      await oldRequest;
      await page.evaluate(()=>{location.hash='github';});
      await page.getByRole('heading',{name:'Repository đang theo dõi',exact:true}).waitFor();
      releaseOld();
      await page.waitForTimeout(150);
      assert.equal(await page.locator('#main').getAttribute('data-page'),'github');
      assert.equal(await page.getByRole('heading',{name:'Không tải được dữ liệu',exact:true}).count(),0);
      await page.route('**/api/developer/transform',route=>route.fulfill({status:403,json:{error:'Feature permission fixture',code:'FORBIDDEN'}}));
      await page.evaluate(()=>api('/api/developer/transform',{tool:'environment'}).catch(()=>null));
      assert(await page.locator('#shell').isVisible(),'Feature permission failure must preserve valid session');
      await page.unroute('**/api/developer/transform');
      report.checks.push('Late navigation failure cannot overwrite the new route and feature permission error preserves valid local session');
    }
    assert.deepEqual(report.errors, []);
    report.status = 'PASS';
  } finally {
    await browser.close();
    await fs.writeFile(path.join(out, report.status === 'PASS' ? 'manifest.json' : 'failure-' + Date.now() + '.json'), JSON.stringify(report, null, 2));
  }
  console.log(JSON.stringify({phase, images: report.images.length, errors: report.errors.length, out}));
})().catch(error => {console.error(error); process.exitCode = 1;});
