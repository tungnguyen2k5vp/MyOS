// Uses the existing Playwright installation; no package/browser download.
const fs = require('node:fs/promises');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const workspace = path.dirname(root);
const pw = require(process.env.PLAYWRIGHT_MODULE || path.join(workspace, 'EnglishFlow/node_modules/playwright'));
const base = process.env.TUNGOS_URL || 'http://127.0.0.1:15173';
const data = process.env.TUNGOS_DATA_ROOT || path.join(workspace, '.tungos-data');
const reviewRoot = process.env.TUNGOS_REVIEW_DIR || path.join(root, '.impeccable/review');
let review;
const routes = ['setup','apps','integrations','search','overview','projects','knowledge','education','career','github','jobs','developer','notifications','automation','productivity','disk','settings'];

(async () => {
  await fs.mkdir(reviewRoot, {recursive:true});
  review = await fs.mkdtemp(path.join(reviewRoot, 'ui-'));
  console.log('Review evidence: '+review);
  const browser = await pw.chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'});
  const evidence = {observed_at:new Date().toISOString(),routes:[],errors:[],hsk:null};
  try {
    const context = await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce'});
    const page = await context.newPage();
    page.setDefaultTimeout(6000);
    page.on('pageerror',error=>evidence.errors.push(error.message));
    await page.goto(base);
    await page.locator('#pairing').fill((await fs.readFile(path.join(data,'pairing-secret.txt'),'utf8')).trim());
    await page.getByRole('button',{name:'Kết nối',exact:true}).click();
    await page.locator('#shell').waitFor({state:'visible'});
    async function route(name) {
      await page.goto(base+'/#'+name);
      await page.locator('#content[aria-busy="false"]').waitFor();
      await page.waitForFunction(()=>document.querySelector('#content').children.length>0);
    }
    for (const name of routes) {
      await route(name);
      const heading = await page.locator('#page-title').innerText();
      assert(heading.length>0);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name+' desktop overflow');
      evidence.routes.push({name,heading,desktop:true});
      await page.screenshot({path:path.join(review,name+'-desktop.png'),fullPage:true});
    }
    await route('overview');
    evidence.overview=await page.evaluate(()=>api('/api/overview'));
    for(const field of ['projects','dirty_projects','configured_apps','running_services','unread_notifications','pending_education','schedules_enabled']) assert(Number.isInteger(evidence.overview.counts[field]),'Real overview count: '+field);
    for(const field of ['projects','services','schedules','runs','backups']) assert(Array.isArray(evidence.overview[field]),'Overview array: '+field);
    assert(Array.isArray(evidence.overview.notifications.items));
    assert(evidence.overview.observed_at,'Overview observation timestamp');
    assert.equal(await page.locator('#content .overview-grid').count(),1,'Overview renders exactly one dashboard');
    assert.equal(await page.locator('#content > .summary-line').count(),1,'Overview renders exactly one summary');
    await page.evaluate(()=>Promise.all([render(),render()]));
    assert.equal(await page.locator('#content .overview-grid').count(),1,'Concurrent renders commit only the newest dashboard');
    assert.equal(await page.locator('#content > .summary-line').count(),1,'Concurrent renders do not duplicate summaries');
    await route('setup');
    const setupText=await page.locator('#content').innerText();
    assert(setupText.includes('Knowledge grant')&&setupText.includes('Career grant'),'Setup exposes actual grant blockers');
    await route('apps');
    const appsText=await page.locator('#content').innerText();assert(!appsText.includes('No executable profile')&&!appsText.includes('No unchanged reviewed service recipe'),'Apps blocker copy is Vietnamese');
    assert((await page.locator('#content').innerText()).includes('AI Knowledge Assistant'),'Application directory contains registered app');
    await page.getByRole('button',{name:'Xem profile',exact:true}).first().click();
    await page.getByRole('button',{name:'Khởi động ứng dụng',exact:true}).waitFor();
    await page.getByRole('button',{name:'Về danh sách ứng dụng',exact:true}).click();
    await route('integrations');
    assert.equal(await page.locator('#integration-project').count(),1,'Integration source project selector');
    assert.equal(await page.locator('#integration-token').getAttribute('type'),'password','Grant field masks input');
    assert.equal(await page.locator('#integration-token').inputValue(),'','No stored grant shown in browser');
    await route('developer');
    for(const heading of ['Dịch vụ được TungOS quản lý','Git và recipe theo dự án','Tiện ích local'])assert.equal(await page.getByRole('heading',{name:heading,exact:true}).count(),1,'Developer section: '+heading);
    await route('notifications');
    assert.equal(await page.locator('#notification-status').count(),1);
    assert.equal(await page.locator('#notification-severity').count(),1);
    await route('automation');
    assert.equal(await page.locator('#workflow-name').count(),1);
    assert.equal(await page.locator('#schedule-action').count(),1);
    await route('productivity');
    assert.equal(await page.locator('#productivity-import-file').count(),1,'Productivity transfer file control');
    assert.equal(await page.locator('#library-search').count(),1);
    assert.equal(await page.locator('#library-kind option').count(),7,'All productivity kinds offered');
    await route('disk');
    const artifactResponse=page.waitForResponse(response=>response.url().endsWith('/api/storage/artifacts'));
    await page.getByRole('button',{name:'Đo artifact đã biết',exact:true}).click();
    const artifactData=await(await artifactResponse).json();assert(Array.isArray(artifactData.groups));assert.equal(typeof artifactData.limited,'boolean');
    await page.getByText(/Chưa xác minh khả năng tái tạo; chỉ cung cấp số đo để bạn đánh giá/).waitFor();
    if(artifactData.limited)assert((await page.locator('#content').innerText()).includes('Đã chạm giới hạn; đây là số đo một phần.'));
    evidence.artifact_storage={limited:artifactData.limited,groups:artifactData.groups.length,duration_seconds:artifactData.duration_seconds,errors:artifactData.errors};
    await page.screenshot({path:path.join(review,'artifact-storage-desktop.png'),fullPage:true});
    await page.setViewportSize({width:390,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'Artifact storage mobile overflow');
    await page.screenshot({path:path.join(review,'artifact-storage-mobile.png'),fullPage:true});await page.setViewportSize({width:1440,height:1000});
    await route('projects');
    await route('search');
    await page.getByRole('heading',{name:'Nhập từ khóa để bắt đầu',exact:true}).waitFor();
    await page.locator('#global-query').fill('EnglishFlow');
    await page.locator('#global-search-form').getByRole('button',{name:'Tìm',exact:true}).click();
    await page.locator('#content .section-top').getByRole('heading',{name:'Dự án',exact:true}).waitFor();
    await page.locator('#content').getByRole('button',{name:'EnglishFlow',exact:true}).click();
    await page.locator('#app-url').waitFor();
    evidence.global_search_project_opened=true;
    await page.locator('#global-query').fill('__tungos_unique_no_search_result_481520__');
    await page.locator('#global-search-form').getByRole('button',{name:'Tìm',exact:true}).click();
    await page.getByRole('heading',{name:'Không có kết quả',exact:true}).waitFor();
    evidence.global_search_empty_and_no_results=true;
    await route('projects');
    evidence.project_count=await page.locator('.project-table tbody tr').count();
    assert(evidence.project_count>=2,'Run discovery/register before checking real integration');
    await page.locator('#project-search').fill('__no_matching_project__');
    await page.getByText('Không có dự án phù hợp. Thử đổi bộ lọc.',{exact:true}).waitFor();
    await page.locator('#project-search').fill('');
    await page.locator('.project-table').waitFor();
    const pathColors=await page.locator('.project-path').first().evaluate(node=>{
      const foreground=getComputedStyle(node).color;
      let background='rgb(255, 255, 255)';
      for(let current=node;current;current=current.parentElement){
        const value=getComputedStyle(current).backgroundColor;
        if(value!=='rgba(0, 0, 0, 0)'&&value!=='transparent'){background=value;break;}
      }
      return {foreground,background};
    });
    const luminance=color=>color.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
    const light=[luminance(pathColors.foreground),luminance(pathColors.background)].sort((a,b)=>a-b);
    evidence.path_contrast=(light[1]+.05)/(light[0]+.05);
    assert(evidence.path_contrast>=4.5,'Project path text contrast');
    await page.screenshot({path:path.join(review,'desktop.png'),fullPage:true});
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:path.join(review,'mobile.png'),fullPage:true});
    await page.locator('#menu').click();
    assert.equal(await page.locator('#menu').getAttribute('aria-expanded'),'true');
    assert.equal(await page.getByRole('button',{name:'Đăng xuất',exact:true}).isVisible(),true);
    await page.locator('#navigation a').last().focus();
    await page.keyboard.press('Tab');
    assert.equal(await page.locator('#logout').evaluate(node=>node===document.activeElement),true);
    await page.screenshot({path:path.join(review,'mobile-navigation.png'),fullPage:true});
    await page.locator('#navigation').getByRole('link',{name:'Học liệu',exact:true}).click();
    await page.locator('.source-table').waitFor();
    for (const name of routes) {
      await route(name);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name+' mobile overflow');
      evidence.routes.find(item=>item.name===name).mobile=true;
      await page.screenshot({path:path.join(review,name+'-mobile.png'),fullPage:true});
    }
    await route('projects');
    await page.getByRole('button',{name:'EnglishFlow',exact:true}).click();
    await page.locator('#app-url').waitFor();
    await page.locator('#app-url').fill('https://example.com/');
    await page.getByRole('button',{name:'Lưu URL',exact:true}).click();
    await page.locator('#notice.error').waitFor();
    assert((await page.locator('#notice').innerText()).includes('127.0.0.1'));
    evidence.invalid_url_rejected=true;
    evidence.mobile_detail_overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
    assert.equal(evidence.mobile_detail_overflow,false);
    await page.screenshot({path:path.join(review,'detail-mobile.png'),fullPage:true});
    const style=await page.evaluate(()=>({small:getComputedStyle(document.querySelector('.brand small')).fontSize,menu:getComputedStyle(document.querySelector('#menu')).minHeight}));
    assert(parseFloat(style.small)>=11);
    assert(parseFloat(style.menu)>=44);
    evidence.mobile_style=style;
    evidence.notifications=await page.evaluate(()=>api('/api/notifications'));
    assert(evidence.notifications.length>=1,'Live harmless schedule must have run');
    if(process.env.HSK_PREVIEW_URL) {
      const hsk=await context.newPage();
      hsk.setDefaultTimeout(8000);
      hsk.on('pageerror',error=>evidence.errors.push('HSK: '+error.message));
      await hsk.goto(process.env.HSK_PREVIEW_URL,{waitUntil:'domcontentloaded'});
      await hsk.getByRole('radio',{name:/Luyện từng câu/}).check();
      await hsk.getByRole('button',{name:'Phát âm thanh',exact:true}).click();
      await hsk.getByText('Âm thanh đã phát thử.',{exact:true}).waitFor();
      await hsk.getByRole('checkbox').check();
      await hsk.getByRole('button',{name:'Bắt đầu làm bài',exact:true}).click();
      await hsk.waitForTimeout(1000);
      const text=await hsk.locator('main').innerText();
      assert(/Nộp bài|Câu hỏi|Trả lời|Kiểm tra đáp án|Tiếp theo/.test(text),'HSK sample must open a working question');
      await hsk.screenshot({path:path.join(review,'hsk-desktop.png'),fullPage:true});
      await hsk.setViewportSize({width:390,height:844});
      await hsk.screenshot({path:path.join(review,'hsk-mobile.png'),fullPage:true});
      evidence.hsk={kind:'existing labeled technical fixture, NOT real approved content',text:text.slice(0,5000),overflow:await hsk.evaluate(()=>document.documentElement.scrollWidth>innerWidth),media:await hsk.evaluate(()=>[...document.querySelectorAll('audio')].map(a=>({source:!!(a.currentSrc||a.src),readyState:a.readyState,error:a.error?.code||null})))};
      assert.equal(evidence.hsk.overflow,false);
    }
    assert.equal(evidence.errors.length,0,'No JavaScript page errors');
    await route('overview');
    await fs.writeFile(path.join(review,process.env.TUNGOS_BROWSER_REPORT||'browser-check.json'),JSON.stringify(evidence,null,2),'utf8');
    console.log(JSON.stringify({review,observed_at:evidence.observed_at,project_count:evidence.project_count,routes:evidence.routes.length,errors:evidence.errors,path_contrast:evidence.path_contrast,mobile_style:evidence.mobile_style,notifications:evidence.notifications.length,hsk:evidence.hsk?'fixture verified':'not rerun'},null,2));
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
