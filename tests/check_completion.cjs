const fs=require('node:fs/promises'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),pw=require(path.join(root,'../EnglishFlow/node_modules/playwright'));
(async()=>{
 const base=process.env.TUNGOS_URL,out=process.env.TUNGOS_COMPLETION_ARTIFACT;
 assert(base&&out,'Isolated fixture environment required');
 const browser=await pw.chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'}),errors=[],report={fixture:true,views:[],errors};
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce'}),page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(8000);
  await page.goto(base);await page.locator('#pairing').fill((await fs.readFile(path.join(process.env.TUNGOS_DATA_ROOT,'pairing-secret.txt'),'utf8')).trim());await page.getByRole('button',{name:'Kết nối',exact:true}).click();await page.locator('#shell').waitFor({state:'visible'});
  async function route(name){await page.goto(base+'/#'+name);await page.locator('#content[aria-busy=false]').waitFor();await page.waitForFunction(()=>document.querySelector('#content').children.length>0);}
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:1000});
   for(const name of ['overview','projects','apps','setup','integrations','knowledge','education','career','github','jobs','developer','notifications','automation','productivity','disk','settings','search?q=fixture']){
    await route(name);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,width+':'+name);assert(await page.locator('#page-title').innerText());
   }
   await route('settings');
   await page.getByText('Tạo bản sao lưu metadata',{exact:true}).click();
   const backupForm=page.locator('form').filter({has:page.getByRole('button',{name:'Tạo bản sao lưu',exact:true})});
   const includeExports=backupForm.getByRole('checkbox',{name:'Kèm tệp gói học liệu đã xuất'});
   assert.equal(await includeExports.isChecked(),false);
   if(width===390)await includeExports.check();
   await backupForm.screenshot({path:path.join(out,'backup-'+width+'.png')});
   const backupResponse=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/backup'&&response.request().method()==='POST');
   await backupForm.getByRole('button',{name:'Tạo bản sao lưu',exact:true}).click();
   const backup=await (await backupResponse).json();
   assert.equal(backup.exports.included,width===390);
   assert.equal(Object.values(backup.integrity).filter(value=>value==='ok').length,3);
   await page.getByText('Chi tiết bản sao lưu',{exact:true}).first().click();
   await page.getByText(backup.path,{exact:true}).waitFor();
   await route('developer');await page.getByRole('tab',{name:'Tiện ích',exact:true}).click();await page.locator('#tool-kind').selectOption('json');await page.locator('#tool-text').fill('{"vi":"Việt"}');await page.getByRole('button',{name:'Xử lý local',exact:true}).click();await page.getByText('"vi": "Việt"',{exact:false}).waitFor();await page.screenshot({path:path.join(out,'tools-'+width+'.png'),fullPage:true});
   await route('apps');
   const english=page.locator('.list-row').filter({has:page.getByRole('heading',{name:'EnglishFlow',exact:true})});
   await english.getByRole('button',{name:'Xem profile',exact:true}).click();
   const selection=page.locator('#app-start-service');
   await selection.waitFor();
   if(await selection.locator('option[value=frontend]').count()){
    await selection.selectOption('frontend');const oldSelection=await selection.elementHandle();
    await page.getByRole('button',{name:'Lưu cấu hình khởi động',exact:true}).click();
    await oldSelection.waitForElementState('hidden');
    await page.waitForFunction(()=>document.querySelector('#content').innerText.includes('Đã lưu:'));
    assert.equal(await selection.inputValue(),'frontend');
   }else assert(await page.getByRole('button',{name:'Lưu cấu hình khởi động',exact:true}).isDisabled(),'Unverified frontend must remain disabled');
   assert.equal((await page.evaluate(()=>api('/api/runs'))).length,0,'Startup configuration did not start a service');
   await page.getByRole('button',{name:'Xem kế hoạch khởi động',exact:true}).click();await page.getByRole('heading',{name:'Kiểm tra trước khi chạy',exact:true}).waitFor();await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:path.join(out,'startup-wizard-'+width+'.png'),fullPage:true});
   await route('education');assert.equal(await page.getByText(/batch mẫu 32 câu/).count(),0);
   await page.locator('#education-tab-sources').click();
   await page.getByRole('columnheader',{name:'Quyền sử dụng',exact:true}).waitFor();
   await page.locator('.source-table').screenshot({path:path.join(out,'education-rights-'+width+'.png')});
   await page.locator('#education-tab-queue').click();
   await page.getByRole('button',{name:/^Xem và duyệt /}).first().click();
   await page.getByRole('heading',{name:'Nội dung chuẩn hoá',exact:true}).waitFor();
   assert.equal(await page.getByRole('heading',{name:'Nguồn và quyền sử dụng',exact:true,includeHidden:true}).count(),1);
   await page.screenshot({path:path.join(out,'review-'+width+'.png'),fullPage:true});
   const previous=await page.locator('#education-review-title').innerText();
   await page.locator('#main').focus();await page.keyboard.press('Alt+ArrowRight');
   await page.waitForFunction(value=>document.querySelector('#education-review-title')?.textContent!==value,previous);
   await route('search?q=fixture&entity_type=note&tag=fixture');await page.getByRole('button',{name:'Fixture ghi chú',exact:true}).waitFor();assert.equal(await page.getByRole('button',{name:'Fixture prompt',exact:true}).count(),0);
   const opener=page.getByRole('button',{name:'Lệnh nhanh · Ctrl+K',exact:true});await opener.focus();await page.keyboard.press('Control+k');await page.locator('dialog[open]').waitFor();await page.locator('#palette-query').fill('Fixture ghi chú');await page.getByRole('option',{name:/Fixture ghi chú/}).waitFor();await page.keyboard.press('ArrowDown');assert.equal(await page.evaluate(()=>document.activeElement.getAttribute('role')),'option');await page.screenshot({path:path.join(out,'palette-'+width+'.png'),fullPage:true});await page.keyboard.press('Escape');assert.equal(await page.locator('dialog[open]').count(),0);assert.equal(await opener.evaluate(e=>e===document.activeElement),true);
   report.views.push({width,routes:17,toolkit:true,backupScopePersisted:true,reviewNavigation:true,semanticFilter:true,paletteKeyboardFocus:true,overflow:false});
  }
  await page.setViewportSize({width:320,height:844});
  const narrow=['overview','projects','apps','setup','integrations','knowledge','education','career','github','jobs','developer','notifications','automation','productivity','disk','settings','search?q=fixture'];
  for(const name of narrow){
   await route(name);
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'320:'+name);
   if(name==='education'){
    await page.locator('#education-tab-sources').click();
    await page.getByRole('columnheader',{name:'Quyền sử dụng',exact:true}).waitFor();
    assert(await page.locator('.source-table').evaluate(table=>table.scrollWidth<=table.parentElement.clientWidth));
   }
  }
  report.narrowRoutes=narrow.length;
  // A delayed obsolete response cannot overwrite a later search render.
  await page.route('**/api/search?*',async route=>{if(new URL(route.request().url()).searchParams.get('q')==='old-slow')await new Promise(r=>setTimeout(r,600));await route.continue();});
  await page.goto(base+'/#search?q=old-slow');await page.waitForTimeout(100);await page.evaluate(()=>{location.hash='search?q=fixture';});await page.getByRole('button',{name:'Fixture ghi chú',exact:true}).waitFor();await page.waitForTimeout(800);assert.equal(await page.locator('#global-query').inputValue(),'fixture');report.rapidSearchGuard=true;
  assert.deepEqual(errors,[]);await fs.writeFile(path.join(out,'browser.json'),JSON.stringify(report,null,2));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
