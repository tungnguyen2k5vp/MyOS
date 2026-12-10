'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const labels = {not_configured:'Chưa cấu hình',not_checked:'Chưa kiểm tra',ready:'HTTP sẵn sàng',auth_required:'Cần đăng nhập',degraded:'Cần kiểm tra',unreachable:'Không kết nối',error:'Có lỗi',rate_limited:'Giới hạn API',queued:'Đang chờ',running:'Đang chạy',succeeded:'Thành công',failed:'Thất bại',cancelled:'Đã hủy',interrupted:'Bị gián đoạn',not_started:'Chưa quét',completed:'Đã đo',bounded:'Đã chạm giới hạn'};
const errorMessages={APPROVAL_REQUIRES_VALIDATION_ANSWER_AND_RIGHTS:'Cần kiểm tra cấu trúc, xác minh đáp án và quyền sử dụng trước khi phê duyệt.',REVIEW_VERSION_CONFLICT:'Câu hỏi đã thay đổi. Mở lại nội dung mới nhất trước khi duyệt.',STAGING_VERSION_CONFLICT:'Nội dung đã thay đổi. Tải lại và so sánh trước khi sửa.',REVIEWER_DECISION_AND_NOTE_REQUIRED:'Nhập tên người duyệt, quyết định và nhận xét có căn cứ.',INVALID_EXPORT_SELECTION:'Chọn các câu đã được duyệt; đề EnglishFlow cần đủ câu trong cùng đề.',EXPORT_REVIEW_OR_SOURCE_VERSION_CHANGED:'Nguồn hoặc kết quả duyệt đã thay đổi. Xem lại nội dung trước khi xuất.',TARGET_PREVIEW_CHANGED:'Dữ liệu đích đã thay đổi. Tạo preview mới trước khi nhập.'};
const pages = {developer:['Công cụ phát triển','Git, kiểm tra đã duyệt và dịch vụ local.'],notifications:['Thông báo','Các sự kiện vận hành và mục cần chú ý.'],automation:['Tự động hóa','Lịch chạy, workflow đã duyệt và kết quả thực tế.'],productivity:['Thư viện cá nhân','Ghi chú, công việc, bookmark, prompt và đoạn mã lưu trên máy.'],overview:['Không gian làm việc','Dự án và công cụ của bạn, tại một nơi.'],projects:['Dự án','Danh mục từ workspace, giữ nguyên từng ứng dụng.'],knowledge:['Tài liệu','Kết nối kho tri thức và mở nguồn trong ứng dụng đang quản lý.'],education:['Học liệu','Nguồn học, quyền sử dụng và tình trạng tích hợp.'],career:['Nghề nghiệp','CV, việc làm và luyện phỏng vấn qua ứng dụng hiện có.'],github:['GitHub Radar','Theo dõi repository bằng metadata và thời điểm quan sát thật.'],jobs:['Tác vụ','Kiểm tra đã duyệt, lịch chạy và lịch sử trên máy.'],disk:['Dung lượng','Đo trong dự án đã đăng ký. Chỉ phân tích, giữ nguyên dữ liệu.'],settings:['Cài đặt','Workspace, vùng dữ liệu và vận hành TungOS.']};
pages.search=['Tìm kiếm','Tìm dữ liệu do TungOS đang quản lý trên máy.'];
pages.apps=['Ứng dụng','Profile chạy đã duyệt, dependency và trạng thái dịch vụ do TungOS quản lý.'];
pages.integrations=['Kết nối ứng dụng','Quyền truy cập được cấp trong ứng dụng nguồn, giới hạn theo tài khoản và capability.'];
pages.setup=['Thiết lập','Việc cần làm, nguyên nhân và nơi cấu hình để sử dụng từng module.'];
let csrf = '', projects = [], settings = {}, currentPage = 'overview', currentProject = null, currentRun = null, diskId = null, pollTimer = null, filter = {query:'',group:'',state:''},navigationRevision=0;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key,value] of Object.entries(attrs)) {
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) if (child !== null && child !== undefined) node.append(typeof child === 'string' ? document.createTextNode(child) : child);
  return node;
}
const button = (text, action, cls = 'secondary') => el('button',{type:'button',class:cls,text,onclick:()=>act(action)});
const badge = value => el('span',{class:'badge '+value,text:labels[value] || value});
function time(value) { try { return value ? new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short',timeZone:settings.timezone || 'Asia/Ho_Chi_Minh'}).format(new Date(value)) : 'Chưa ghi nhận'; } catch { return 'Chưa ghi nhận'; } }
function bytes(value) { if (!Number.isFinite(value)) return '—'; const index = value ? Math.min(4,Math.floor(Math.log(value)/Math.log(1024))) : 0; return (value/1024**index).toLocaleString('vi-VN',{maximumFractionDigits:1})+' '+['B','KiB','MiB','GiB','TiB'][index]; }
async function api(path, body, options={}) {
  const response = await fetch(path,{method:body === undefined ? 'GET':'POST',headers:body === undefined ? {} : {'Content-Type':'application/json','X-TungOS-CSRF':csrf},body:body === undefined ? undefined:JSON.stringify(body),credentials:'same-origin',signal:options.signal});
  const value = await response.json();
  if (!response.ok) {
    if(response.status === 403 && !path.endsWith('/session') && !options.signal?.aborted){
      const session=await fetch('/api/session',{credentials:'same-origin',signal:options.signal});
      if(session.status===403)showLogin();
    }
    const error=new Error(errorMessages[value.error] || value.error || 'Không thực hiện được. Thử lại.');
    error.status=response.status;error.code=value.error;error.details=value;
    throw error;
  }
  return value;
}
let noticeTimer;
function notice(text, error = false) {
  clearTimeout(noticeTimer);
  const target=$('#notice');target.replaceChildren(el('span',{text}),button('Đóng thông báo',()=>{target.hidden=true;},'quiet'));
  target.className='notice'+(error?' error':'');target.hidden=false;target.setAttribute('role',error?'alert':'status');
  if(!error)noticeTimer=setTimeout(()=>{target.hidden=true;},7000);
}
async function act(action) { try { await action(); } catch(error) { if(error.name!=='AbortError')notice(error.message,true); } }
function showLogin() {
  ++navigationRevision;++renderRevision;searchAbort?.abort();
  document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());
  $('#shell').hidden=true;$('#login').hidden=false;clearInterval(pollTimer);
}
function link(text,url,cls='') { return el('a',{href:url,target:'_blank',rel:'noopener noreferrer',class:cls,text}); }
function option(value,text){return el('option',{value,text});}
function field(title,input){return el('div',{class:'field'},el('label',{for:input.id,text:title}),input);}
function empty(title,description,action=null){return el('section',{class:'surface empty'},el('h2',{text:title}),el('p',{text:description}),action);}
function statusOf(project){return project.root_status==='missing'?'unreachable':project.health.status;}
function appAction(project) { return project.app_url ? link('Mở liên kết',project.app_url,'button-link') : button('Cấu hình URL',()=>showProject(project.id),'quiet'); }

async function loadBase(revision=navigationRevision) {
  const base=await Promise.all([api('/api/projects'),api('/api/settings')]);
  if(revision===navigationRevision)[projects,settings]=base;
}
async function navigate() {
  const navigation=++navigationRevision;
  searchAbort?.abort();
  ++renderRevision;
  clearInterval(pollTimer);currentProject=null;currentRun=null;
  currentPage=location.hash.slice(1).split('?')[0] || 'overview';if(!pages[currentPage])currentPage='overview';
  $('#page-title').textContent=pages[currentPage][0];$('#page-description').textContent=pages[currentPage][1];
  $('#main').dataset.page=currentPage;
  document.title=pages[currentPage][0]+' | TungOS';
  for(const nav of document.querySelectorAll('[data-page]')) { if(nav.dataset.page===currentPage) nav.setAttribute('aria-current','page');else nav.removeAttribute('aria-current'); }
  const fromDrawer=$('#navigation-drawer')?.open;
  if(fromDrawer)$('#navigation-drawer').close();
  for(const group of document.querySelectorAll('.nav-group'))if(group.querySelector('[aria-current=page]'))group.open=true;
  $('#scan').hidden=!['projects','setup'].includes(currentPage);
  $('#preview').hidden=!['projects','setup'].includes(currentPage)||!$('#preview').childElementCount;
  $('#global-connected-field').hidden=currentPage!=='search';
  $('#notice').hidden=true;
  $('#content').setAttribute('aria-busy','true');
  try {
    $('#content').replaceChildren(el('p',{class:'muted',role:'status',text:'Đang tải dữ liệu…'}));
    await loadBase(navigation);
    if(navigation!==navigationRevision||$('#shell').hidden)return;
    await render();
    if(navigation===navigationRevision&&fromDrawer)$('#main').focus();
  }catch(error){
    if(navigation===navigationRevision&&error.name!=='AbortError'){
      $('#content').replaceChildren(empty('Không tải được dữ liệu',error.message,button('Thử lại',navigate,'primary')));
      throw error;
    }
  }finally{if(navigation===navigationRevision)$('#content').setAttribute('aria-busy','false');}
}
let renderRevision=0;
async function render() {
  clearInterval(pollTimer);
  const revision=++renderRevision,page=currentPage,content=el('div');
  const renderer={developer:renderDeveloper,overview:renderOverview,projects:renderProjects,notifications:renderNotifications,automation:renderAutomation,productivity:renderProductivity,knowledge:renderIntegrations,career:renderIntegrations,education:renderEducation,github:renderGithub,jobs:renderJobs,disk:renderDisk,settings:renderSettings}[currentPage];
  await ({search:renderSearch,apps:renderApps,integrations:renderIntegrationsCenter,setup:renderSetup}[page]||renderer)(content);
  if(page==='disk')await renderStorageFacts(content);
  if(page==='settings')await renderSettingsFacts(content);
  if(page==='productivity')renderProductivityTransfer(content);
  if(page==='automation')await renderAutomationTemplates(content);
  if(revision===renderRevision){
    $('#content').replaceChildren(...content.childNodes);
    if(page==='education'&&!new URLSearchParams(location.hash.split('?')[1]).has('item')&&educationReturn){
      const target=educationReturn;educationReturn=null;
      window.scrollTo(0,target.scroll||0);document.getElementById(target.focus)?.focus({preventScroll:true});
    }
  }
}

function downloadText(text,name,type){
  const object=URL.createObjectURL(new Blob([text],{type})),download=el('a',{href:object,download:name});download.click();setTimeout(()=>URL.revokeObjectURL(object),30000);
}

let toolkitMode='json';
const toolDrafts=new Map();
function renderToolkit(content){
  const tools={json:'Định dạng / kiểm tra JSON',csv:'Xem CSV','json-to-csv':'JSON sang CSV','csv-to-json':'CSV sang JSON',diff:'So sánh văn bản',markdown:'Xem Markdown an toàn','base64-encode':'Mã hoá Base64','base64-decode':'Giải mã Base64','url-encode':'URL encode','url-decode':'URL decode','url-parse':'Phân tích URL',uuid:'Tạo UUID',timestamp:'Đổi timestamp',checksum:'SHA-256 văn bản',color:'Màu HEX sang RGB/HSL',regex:'Regex có timeout',environment:'Runtime trên máy'};
  const tool=el('select',{id:'tool-kind'},...Object.entries(tools).map(([key,name])=>option(key,name)));
  const inputs=el('div',{class:'entry-form'}), actions=el('div',{class:'toolbar'}), error=el('p',{id:'tool-error',class:'error',role:'alert',hidden:''}),output=el('section',{'aria-live':'polite'});
  const run=el('button',{type:'submit',class:'primary',text:'Xử lý local'});
  const clear=button('Xóa bản nháp này',()=>{toolDrafts.delete(toolkitMode);showInputs();tool.focus();},'quiet');
  const form=el('form',{class:'surface form-block entry-form'},field('Công cụ',tool),inputs,error,actions,output);
  actions.append(run,clear);
  let controls={},inputRevision=0;
  function clearError(){
    error.hidden=true;error.textContent='';
    for(const control of Object.values(controls))control.removeAttribute('aria-invalid');
  }
  function showInputs(){
    inputRevision++;clearError();output.replaceChildren();inputs.replaceChildren();controls={};
    const mode=toolkitMode,draft=toolDrafts.get(mode)||{};
    function add(key,label,attributes){
      const control=el(key==='pattern'?'input':'textarea',{id:'tool-'+key,autocomplete:'off',spellcheck:'false','aria-describedby':'tool-error',...attributes});
      control.value=draft[key]||'';
      control.addEventListener('input',()=>{
        inputRevision++;draft[key]=control.value;toolDrafts.set(mode,draft);clearError();
        output.replaceChildren();
      });
      controls[key]=control;
      return field(label,control);
    }
    if(mode==='regex'){
      inputs.append(add('pattern','Biểu thức regex',{maxlength:'300','aria-describedby':'regex-hint tool-error'}),el('p',{id:'regex-hint',class:'small muted',text:'Có thể đặt cờ ở đầu biểu thức, ví dụ (?im). Giới hạn 0,8 giây, 100 kết quả.'}),add('text','Văn bản mẫu',{rows:'5',maxlength:'8000'}));
    }else if(mode==='diff'){
      inputs.append(add('text','Văn bản trước',{rows:'6',maxlength:'30000'}),add('other','Văn bản sau',{rows:'6',maxlength:'30000'}));
    }else if(!['environment','uuid'].includes(mode)){
      inputs.append(add('text',mode==='json'||mode==='json-to-csv'?'Nội dung JSON':'Nội dung',{rows:'7',maxlength:'30000'}));
    }
    clear.hidden=!Object.keys(controls).length;
  }
  tool.value=toolkitMode;
  tool.addEventListener('change',()=>{toolkitMode=tool.value;showInputs();});
  showInputs();
  form.addEventListener('submit',async event=>{
    event.preventDefault();
    clearError();output.replaceChildren();
    const mode=toolkitMode,active=controls,text=active.text?.value||'',other=active.other?.value||'',pattern=active.pattern?.value||'';
    const submittedRevision=inputRevision,isCurrent=()=>submittedRevision===inputRevision;
    let invalidField;
    run.disabled=true;tool.disabled=true;
    try{
      if(mode==='json'||mode==='json-to-csv'){
        try{JSON.parse(text);}
        catch(parseError){
          invalidField=active.text;
          const location=/\(line (\d+) column (\d+)\)$/i.exec(parseError.message);
          const position=/ at position (\d+)(?: \(line \d+ column \d+\))?$/i.exec(parseError.message);
          const lines=position?text.slice(0,Number(position[1])).split('\n'):null;
          const point=location?' tại dòng '+location[1]+', cột '+location[2]:lines?' tại dòng '+lines.length+', cột '+(lines.at(-1).length+1):'';
          throw new Error('Cú pháp JSON không hợp lệ'+point+'. Kiểm tra dấu phẩy, dấu ngoặc và dấu nháy kép.');
        }
      }
      if(mode==='markdown'){
        const preview=el('article');
        let code=false;
        for(const line of text.split('\n').slice(0,1000)){
          if(line.startsWith('```')){code=!code;continue;}
          const heading=!code&&/^(#{1,3})\s+(.*)$/.exec(line);
          preview.append(el(code?'pre':heading?'h'+(heading[1].length+1):'p',{class:'saved-content',text:heading?heading[2]:line||' '}));
        }
        output.append(preview,el('p',{class:'muted small',text:'Preview hỗ trợ tiêu đề, đoạn và code. HTML và tài nguyên từ xa chỉ là văn bản.'}));
        return;
      }
      const result=await api('/api/developer/transform',{tool:mode,text,other,pattern});
      if(!isCurrent())return;
      if(mode==='csv'){
        output.append(el('div',{class:'table-scroll',role:'region',tabindex:'0','aria-label':'Kết quả CSV'},el('table',{},el('tbody',{},...result.result.slice(0,100).map(row=>el('tr',{},...row.map(cell=>el('td',{text:cell}))))))));
      }else output.append(el('pre',{class:'saved-content',text:typeof result.result==='string'?(mode==='diff'&&!result.result?'Hai văn bản giống nhau.':result.result):JSON.stringify(result.result,null,2)}));
    }catch(failure){
      if(!isCurrent())return;
      [invalidField||active.pattern||active.text].filter(Boolean).forEach(control=>control.setAttribute('aria-invalid','true'));
      error.textContent=failure.message;error.hidden=false;
    }finally{run.disabled=false;tool.disabled=false;}
  });
  const file=el('input',{id:'tool-checksum-file',type:'file','aria-describedby':'tool-checksum-result'}),digest=el('p',{id:'tool-checksum-result',class:'path',role:'status'});
  file.addEventListener('change',async()=>{
    const selected=file.files[0];
    digest.textContent='';
    if(!selected)return;
    try{
      if(selected.size>10*1024**2)throw new Error('File vượt 10 MiB. Chọn file nhỏ hơn.');
      const value=await crypto.subtle.digest('SHA-256',await selected.arrayBuffer());
      if(file.files[0]===selected)digest.textContent=selected.name+': '+[...new Uint8Array(value)].map(n=>n.toString(16).padStart(2,'0')).join('');
    }catch(failure){if(file.files[0]===selected)digest.textContent=failure.message;}
  });
  content.append(el('div',{class:'section-top'},el('h2',{text:'Tiện ích local'})),form,el('details',{class:'surface form-block'},el('summary',{text:'Tính SHA-256 của file'}),field('File tối đa 10 MiB',file),digest));
}

async function renderEntityLinks(content,reference){
  const items=await api('/api/links?'+new URLSearchParams({entity_id:reference.entity_id})),integrations=await api('/api/integrations');
  const source=el('select',{id:'link-source'},option('core','TungOS local'),...integrations.map(i=>option(i.id,i.application_type+' · '+i.base_url))),type=el('select',{id:'link-type'}),identity=el('input',{id:'link-entity',required:'',maxlength:'100'}),version=el('input',{id:'link-version',type:'number',min:'1',max:'100000'}),output=el('div',{'aria-live':'polite'});
  function types(){const integration=integrations.find(i=>i.id===source.value),values=integration?(integration.application_type==='knowledge'?['document']:['job','profile','history']):['project','note','project_note','prompt','todo','repository','workflow','run','notification','education_source','exam_pack'];type.replaceChildren(...values.map(v=>option(v,v)));version.disabled=!integration;}
  source.addEventListener('change',types);types();
  content.append(el('div',{class:'section-top'},el('h2',{text:'Liên kết liên quan'})),items.length?el('div',{class:'surface'},...items.map(item=>{const other=item.from.entity_id===reference.entity_id?item.to:item.from;return el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:other.source+' · '+other.type}),el('p',{class:'path',text:other.entity_id}),el('p',{text:'Phạm vi: '+other.owner_id})),button('Kiểm tra quyền và tồn tại',async()=>{const check=await api('/api/links/'+item.id+'/resolve');output.replaceChildren(el('pre',{class:'surface form-block saved-content',text:JSON.stringify(check,null,2)}));},'quiet'));})):el('p',{class:'muted',text:'Chưa có liên kết. Chỉ lưu reference, dữ liệu gốc ở ứng dụng nguồn.'}),el('details',{class:'surface form-block'},el('summary',{text:'Thêm liên kết có phạm vi'}),el('form',{class:'entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{const integration=integrations.find(i=>i.id===source.value);await api('/api/links',{from:reference,to:{source:integration?.application_type||'core',type:type.value,entity_id:identity.value,...(integration?{integration_id:integration.id}:{}),...(integration&&version.value?{version:Number(version.value)}:{})}});if(reference.type==='project')await showProject(reference.entity_id);else await showProductivity(await api('/api/productivity/'+reference.entity_id));notice('Đã lưu liên kết; quyền được kiểm tra lại khi mở.');});}},field('Nguồn đã kết nối',source),field('Loại đối tượng đích',type),field('ID trong ứng dụng nguồn',identity),field('Phiên bản (nếu cần)',version),el('button',{type:'submit',class:'secondary',text:'Lưu liên kết'}))),output);
}

function renderProductivityTransfer(content){
  const file=el('input',{id:'productivity-import-file',type:'file',accept:'.json,application/json'}),preview=el('section',{'aria-live':'polite'});
  content.append(el('div',{class:'section-top'},el('h2',{text:'Nhập và xuất thư viện'})),el('div',{class:'surface form-block entry-form'},el('p',{text:'Xuất theo bộ lọc hiện tại, tối đa 50 mục trong 60 KiB. File nhập được xem trước, kiểm tra trùng và xung đột; dữ liệu mới được tạo với ID mới.'}),el('div',{class:'toolbar'},button('Xuất JSON',async()=>{const pack=await api('/api/productivity/export?'+new URLSearchParams(libraryFilter));downloadText(JSON.stringify(pack),'tungos-library.json','application/json');notice(pack.limited?'Đã xuất một phần thư viện trong giới hạn 50 mục; chọn bộ lọc hẹp hơn để xuất đủ.':'Đã xuất dữ liệu phù hợp bộ lọc.');}),button('Xuất Markdown',async()=>{const pack=await api('/api/productivity/export-markdown?'+new URLSearchParams(libraryFilter));downloadText(pack.text,'tungos-notes.md','text/markdown');})),field('Chọn file JSON để xem trước',file),preview));
  file.addEventListener('change',()=>act(async()=>{
    preview.replaceChildren();const selected=file.files[0];if(!selected)return;if(selected.size>61440)throw new Error('File nhập vượt giới hạn 60 KiB.');
    const pack=JSON.parse(await selected.text()),result=await api('/api/productivity/import-preview',{pack});
    preview.append(el('pre',{class:'saved-content',text:JSON.stringify(result,null,2)}));
    if(!result.blocked)preview.append(button('Nhập các mục mới theo preview',async()=>{const receipt=await api('/api/productivity/import',{pack,expected_preview_hash:result.preview_hash});await render();notice('Đã lưu biên nhận nhập: '+receipt.id);},'primary'));
    else preview.append(el('p',{class:'error',text:'Có xung đột. So sánh phiên bản trong file với thư viện hiện tại trước khi nhập lại.'}));
  }));
}

async function renderSetup(content){
  const data=await api('/api/setup');
  const states={READY:'Sẵn sàng',OPTIONAL:'Tùy chọn',USER_ACTION_REQUIRED:'Cần thao tác',GRANT_REQUIRED:'Cần cấp quyền',NEEDS_REVIEW:'Chờ duyệt',BLOCKED_RIGHTS:'Chưa đủ quyền sử dụng',NOT_CONFIGURED:'Chưa cấu hình',OFFLINE:'Không kết nối',ERROR:'Có lỗi'};
  const actions={'Ứng dụng':'Xem cấu hình ứng dụng','Knowledge grant':'Quản lý quyền tài liệu','Career grant':'Quản lý quyền nghề nghiệp','Education review':'Mở hàng chờ duyệt','Nguồn hạn chế quyền':'Xem quyền học liệu','EnglishFlow import':'Mở học liệu','Interview Practice':'Xem profile Interview Practice'};
  const destinations={'Education review':'education?tab=queue&status=NEEDS_REVIEW','Nguồn hạn chế quyền':'education?tab=queue&status=BLOCKED_RIGHTS','EnglishFlow import':'education?tab=export'};
  const titles={'Knowledge grant':'Quyền kho tài liệu','Career grant':'Quyền VietCareer','Education review':'Duyệt học liệu','EnglishFlow import':'Nhập học liệu vào EnglishFlow',Backup:'Sao lưu metadata',Automation:'Tự động hóa',Storage:'Dung lượng','AI provider':'Nhà cung cấp AI'};
  const list=(title,checks)=>checks.length?el('section',{},el('div',{class:'section-top'},el('h2',{text:title})),el('div',{class:'surface'},...checks.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:titles[item.name]||item.name}),el('p',{text:item.required_action||item.reason}),el('details',{},el('summary',{text:'Chi tiết kiểm tra'}),el('p',{text:time(item.last_checked)+' · '+item.impact}))),el('div',{class:'row-actions'},el('span',{class:'badge '+(item.state==='READY'?'ready':item.state==='OPTIONAL'?'':'degraded'),text:states[item.state]||'Cần kiểm tra'}),actions[item.name]?el('a',{href:'#'+(destinations[item.name]||item.page),text:actions[item.name]}):null))))):null;
  content.append(el('p',{class:'reading',text:'Core hoạt động ngay. Các mục dưới đây cho biết ứng dụng và quyền nào cần thiết lập.'}));
  content.append(list('Việc cần làm',data.checks.filter(item=>!['READY','OPTIONAL'].includes(item.state))),list('Đã sẵn sàng',data.checks.filter(item=>item.state==='READY')),list('Tùy chọn',data.checks.filter(item=>item.state==='OPTIONAL')));
  content.append(el('p',{class:'info-note'},link('Hướng dẫn thiết lập','/docs/setup')));
}

async function renderApps(content){
  const data=await api('/api/apps');
  const details=await Promise.all(data.profiles.map(async profile=>{
    const operation=data.operations.find(item=>item.project_id===profile.project_id);
    if(!profile.services.length)return {profile,state:{status:'stopped',services:[]},operation};
    try{return {...await api('/api/apps/'+encodeURIComponent(profile.project_id)),operation};}
    catch(error){return {profile,state:{status:'unknown',services:[]},operation,error:error.message};}
  }));
  const group=el('select',{id:'apps-group'},...Object.entries({'':'Tất cả ứng dụng',developer:'Developer Workspace',english:'English Learning Workspace',chinese:'Chinese Learning Workspace',career:'Career Workspace',knowledge:'Knowledge Workspace'}).map(([key,name])=>option(key,name))),area=el('div');
  const groups={developer:['TungOS','LensHub','DX-OS'],english:['EnglishFlow'],chinese:['LuyenThiHSK','HocTiengTrungApp'],career:['VietCareer AI','Interview Practice','Resume-Matcher'],knowledge:['AI Knowledge Assistant']};
  const params=new URLSearchParams(location.hash.split('?')[1]||'');
  const needsSetup=params.get('needs_setup')==='true';
  function update(){
    const items=details.filter(({profile})=>(!group.value||groups[group.value].includes(projects.find(p=>p.id===profile.project_id)?.root.split(/[\\/]/).at(-1)))&&(!needsSetup||profile.approval!=='VERIFIED'));
    area.replaceChildren(items.length?el('div',{class:'surface app-launcher'},...items.map(item=>{
      const {profile,state}=item,project=projects.find(p=>p.id===profile.project_id),status=appRuntime(item);
      return el('article',{class:'list-row'},el('div',{class:'row-main'},el('h2',{text:profile.name}),el('p',{text:profile.scope}),badge(status.label),status.reason?el('p',{text:status.reason}):null,profile.blockers.length?el('details',{},el('summary',{text:'Phạm vi & điều kiện'}),...profile.blockers.map(blocker=>el('p',{text:blocker.service+' · '+blocker.reason}))):null),el('div',{class:'row-actions'},appPrimary(item,()=>render()),button('Xem profile',()=>showApp(profile.project_id),'quiet')));
    })):empty('Không có ứng dụng trong bộ lọc này','Chọn nhóm khác hoặc xem danh sách dự án đã đăng ký.',el('a',{href:'#projects',text:'Xem dự án'})));
  }
  group.addEventListener('change',update);content.append(el('div',{class:'toolbar'},field('Nhóm công việc',group),button('Kiểm tra trạng thái',render,'quiet')),area);update();
  content.append(el('p',{class:'info-note',text:'Trạng thái lấy từ tiến trình TungOS quản lý. Phạm vi kiểm tra được ghi theo từng service; frontend truy cập được chỉ xác nhận phần frontend. Liên kết đã lưu dùng phiên và dữ liệu của ứng dụng nguồn.'}));
  if(details.some(item=>appRuntime(item).pending))pollTimer=setInterval(()=>{if(currentPage==='apps')act(render);},1800);
  if(data.operations.length)content.append(el('div',{class:'section-top'},el('h2',{text:'Lịch sử điều phối'})),el('div',{class:'surface'},...data.operations.slice(0,10).map(operation=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:projects.find(p=>p.id===operation.project_id)?.name||operation.project_id}),el('p',{text:operation.action+' · '+time(operation.started_at)}),operation.error?el('p',{class:'error',text:operation.error}):null),badge(operation.status)))));
}

function appRuntime({profile,state,operation,error}){
  const pending=operation?.status==='running';
  const ready=profile.services.find(service=>service.url&&state.services.some(item=>item.id===service.id&&item.run?.status==='running'&&item.run.service_status==='healthy'));
  if(error||state.status==='unknown')return {label:'Chưa kiểm tra',reason:error||'Làm mới để kiểm tra tiến trình được quản lý.'};
  if(pending||state.status==='starting')return {label:pending&&operation.action==='stop'?'Đang dừng':'Đang khởi động',pending:true};
  if(state.status==='unhealthy')return {label:'Cần kiểm tra',reason:'Mở profile để xem kết quả kiểm tra và log dịch vụ.'};
  if(ready)return {label:'Đang chạy',url:ready.url};
  if(operation?.status==='failed')return {label:'Khởi động thất bại',reason:operation.error||'Mở profile và log để xem nguyên nhân.',start:profile.approval==='VERIFIED'};
  if(profile.approval==='VERIFIED'&&profile.services.length)return {label:'Đã dừng',start:true};
  return {label:'Chưa cấu hình',reason:'Hoàn tất cấu hình và kiểm tra profile để khởi động từ TungOS.'};
}

function appPrimary(data,refresh){
  const state=appRuntime(data),id=data.profile.project_id;
  if(state.url)return link('Mở ứng dụng',state.url,'button-link');
  if(state.pending){const pending=button(state.label+'…',()=>{},'secondary');pending.disabled=true;return pending;}
  if(state.start){
    const start=el('button',{type:'button',class:'primary',text:state.label==='Khởi động thất bại'?'Thử khởi động lại':'Khởi động',onclick:()=>act(async()=>{
      start.disabled=true;start.textContent='Đang khởi động…';
      try{await api('/api/apps/'+id+'/start',{});await refresh();}finally{start.disabled=false;}
    })});
    return start;
  }
  const project=projects.find(item=>item.id===id);
  if(!data.profile.services.length&&project?.app_url)return link('Mở liên kết',project.app_url,'button-link');
  return button(state.label==='Cần kiểm tra'?'Xem lỗi':'Thiết lập',()=>showApp(id),'primary');
}

async function showApp(id){
  const revision=++renderRevision,page=currentPage;clearInterval(pollTimer);
  const [data,index]=await Promise.all([api('/api/apps/'+id),api('/api/apps')]),profile=data.profile;
  if(revision!==renderRevision||currentPage!==page)return;
  data.operation=index.operations.find(item=>item.project_id===id);
  const panel=el('section',{},button('Về danh sách ứng dụng',render,'quiet'),el('div',{class:'section-top'},el('h2',{text:profile.name}),el('span',{text:profile.approval})),el('p',{class:'reading',text:profile.scope}));
  const operation=async(action)=>{panel.inert=true;try{await api('/api/apps/'+id+'/'+action,{});if(!panel.isConnected||currentPage!==page)return;await showApp(id);notice('Đã nhận yêu cầu '+({start:'khởi động',stop:'dừng',restart:'khởi động lại'}[action])+'. Chỉ áp dụng process do TungOS sở hữu.');}finally{panel.inert=false;}};
  const runtime=appRuntime(data),busy=runtime.pending;
  const start=appPrimary(data,()=>{if(panel.isConnected&&currentPage===page)return showApp(id);});
  const selection=el('select',{id:'app-start-service'},option('all','Toàn bộ service trong profile này'),...profile.services.map(service=>option(service.id,service.name)));selection.value=data.preference?.service_id||'all';
  const saveSelection=button('Lưu cấu hình khởi động',async()=>{panel.inert=true;panel.setAttribute('aria-busy','true');try{await api('/api/apps/'+id+'/configure',{service_id:selection.value});if(!panel.isConnected||currentPage!==page)return;await showApp(id);notice('Đã lưu lựa chọn và fingerprint. Chưa khởi động ứng dụng.');}finally{panel.inert=false;panel.removeAttribute('aria-busy');}});saveSelection.disabled=profile.approval!=='VERIFIED';
  panel.append(el('div',{class:'surface form-block'},field('Service khởi động (kèm dependency cần thiết)',selection),saveSelection,el('p',{class:'muted',text:data.preference?'Đã lưu: '+time(data.preference.saved_at):'Chưa có lựa chọn riêng; runtime/database riêng được cấu hình bằng công cụ local đã duyệt.'})));
  const stop=button('Dừng ứng dụng',()=>operation('stop'),'quiet danger'),restart=button('Khởi động lại',()=>operation('restart'),'quiet');
  const owned=data.state.services.some(item=>item.owned&&['queued','running'].includes(item.run?.status));
  stop.disabled=busy||!owned;restart.disabled=busy||!owned||profile.approval!=='VERIFIED';
  panel.insertBefore(el('div',{class:'toolbar app-runtime-actions'},start,badge(runtime.label),stop,restart,button('Làm mới',()=>showApp(id),'quiet')),panel.children[1]);
  if(data.operation?.status==='failed')panel.append(el('p',{class:'error',role:'alert',text:data.operation.error||'Tác vụ khởi động chưa hoàn tất. Xem log trước khi thử lại.'}));
  const plan=el('section',{'aria-live':'polite'});panel.append(button('Xem kế hoạch khởi động',async()=>{const value=await api('/api/apps/'+id+'/plan');plan.replaceChildren(el('div',{class:'surface form-block'},el('h3',{text:'Kiểm tra trước khi chạy'}),el('p',{text:'Thứ tự: '+(value.order.join(' → ')||'Chưa có recipe được duyệt')+' · '+time(value.observed_at)}),...value.checks.map(check=>el('p',{text:check.service_id+': runtime '+(check.runtime_exists?'đã có':'còn thiếu')+' · port '+check.port+' '+check.port_state+' · dependency '+(check.dependencies.join(', ')||'không có')})),el('p',{text:'Lệnh và profile do hệ thống kiểm tra; lưu cấu hình có credential/đường dẫn chỉ thực hiện từ công cụ local đã duyệt.'}),link('Hướng dẫn thiết lập','/docs/setup')));},'secondary'),plan);
  for(const blocker of profile.blockers)panel.append(el('p',{class:'info-note',text:blocker.service+' · '+blocker.status+': '+blocker.reason}));
  for(const service of profile.services){
    const current=data.state.services.find(item=>item.id===service.id),run=current?.run;
    panel.append(el('div',{class:'section-top'},el('h2',{text:service.name})),el('div',{class:'surface form-block'},el('p',{text:({healthy:'Kiểm tra đạt',starting:'Đang khởi động',unhealthy:'Kiểm tra chưa đạt',failed:'Có lỗi',unknown:'Chưa kiểm tra'}[run?.service_status]||'Chưa khởi động')}),el('p',{text:service.readiness.scope}),el('details',{},el('summary',{text:'Chi tiết kỹ thuật'}),el('p',{class:'path',text:service.working_directory}),el('p',{text:'Port '+service.expected_port+' · Timeout '+service.startup_timeout+' giây'}),el('p',{text:'Dependency: '+(service.dependencies.join(', ')||'Không có trong profile này')}),el('pre',{class:'saved-content',text:JSON.stringify(service,null,2)})),run?el('div',{class:'toolbar'},button('Xem log',()=>showRun(run.id),'quiet'),run.status==='running'&&run.service_status==='healthy'&&service.url?link('Mở ứng dụng',service.url):null):null));
  }
  if(revision!==renderRevision||currentPage!==page)return;
  $('#content').replaceChildren(panel);
  if(busy)pollTimer=setInterval(()=>{if(currentPage==='apps'&&panel.isConnected)act(()=>showApp(id));},1800);
}

const integrationLabels={CONNECTED:'Đã kết nối',REVOKED:'Quyền đã bị thu hồi',EXPIRED:'Hết hạn',AUTH_REQUIRED:'Cần kết nối lại',DISCONNECTED:'Đã ngắt kết nối',UNAVAILABLE:'Không kết nối được nguồn',MISCONFIGURED:'Cần kiểm tra cấu hình',GRANT_REQUIRED:'Cần cấp thêm quyền',BUSY:'Nguồn đang bận',CANCELLED:'Đã hủy',READY:'Sẵn sàng'};
const inactiveIntegrationStates=['REVOKED','EXPIRED','AUTH_REQUIRED','DISCONNECTED'];
const integrationGrantUrl=item=>item.base_url+(item.application_type==='career'?'/integrations/tungos':'/#integrations');

async function renderIntegrationsCenter(content,applicationType=''){
  const integrations=(await api('/api/integrations')).filter(item=>!applicationType||item.application_type===applicationType);
  const eligible=projects.filter(project=>['AI Knowledge Assistant','VietCareer AI'].includes(project.root.split(/[\\/]/).at(-1)));
  const manage=()=>el('a',{href:'#integrations',text:'Quản lý kết nối'});
  if(!applicationType&&eligible.length){
    const project=el('select',{id:'integration-project'},...eligible.map(item=>option(item.id,item.name))),url=el('input',{id:'integration-url',type:'url',required:'',placeholder:'http://127.0.0.1:15186'}),token=el('input',{id:'integration-token',type:'password',required:'',autocomplete:'off',maxlength:'512'});
    const preflight=el('section',{'aria-live':'polite'});
    const form=el('form',{class:'entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{try{await api('/api/integrations',{project_id:project.value,base_url:url.value,token:token.value});await render();notice('Đã kết nối bằng quyền đã được ứng dụng nguồn xác minh.');}finally{token.value='';}});}},field('Ứng dụng nguồn',project),field('Địa chỉ ứng dụng trên máy',url),el('div',{class:'toolbar'},button('Kiểm tra ứng dụng nguồn',async()=>{if(!url.reportValidity())return;const result=await api('/api/integrations/preflight',{project_id:project.value,base_url:url.value});preflight.replaceChildren(el('h3',{text:integrationLabels[result.state]||'Cần kiểm tra'}),el('p',{text:result.error||'Đăng nhập tại nguồn để chọn quyền.'}),el('p',{text:'Kiểm tra lúc '+time(result.checked_at)}),result.grant_url?link('Mở trang cấp quyền',result.grant_url):null,result.documentation?link('Hướng dẫn nâng cấp',result.documentation):null);},'secondary')),preflight,field('Mã cấp quyền dùng một lần',token),el('button',{type:'submit',class:'primary',text:'Kết nối'}));
    content.append(el('details',{class:'surface form-block',...(!integrations.length?{open:''}:{})},el('summary',{text:'Thêm kết nối'}),el('p',{class:'info-note',text:'Lấy mã trong tài khoản ở ứng dụng nguồn. TungOS mã hóa mã trên tài khoản Windows hiện tại và loại trừ khỏi bản sao lưu.'}),form));
  }
  if(!integrations.length){content.append(empty('Chưa cấp quyền kết nối',applicationType?'Kết nối tài khoản nguồn để tìm trong dữ liệu đã cấp quyền.':'Mở ứng dụng nguồn và cấp quyền đọc cần thiết.',applicationType?el('a',{href:'#integrations',class:'button-link',text:'Kết nối để bắt đầu'}):null));return;}
  for(const item of integrations){
    const name=item.application_type==='career'?'VietCareer':'Knowledge Assistant';
    const details=el('section'),statusLabel=el('span');
    const setState=state=>{statusLabel.textContent=integrationLabels[state]||'Cần kiểm tra';statusLabel.className='badge '+(state==='CONNECTED'?'ready':'degraded');};
    setState(item.state);
    const status=el('div',{class:'toolbar'},el('strong',{text:name}),statusLabel,applicationType?manage():el('a',{href:item.application_type==='career'?'#career':'#knowledge',text:item.application_type==='career'?'Mở Nghề nghiệp':'Mở Tài liệu'}));
    if(!applicationType){
      const verify=button('Kiểm tra kết nối',async()=>{details.replaceChildren();const result=await api('/api/integrations/'+item.id+'/test',{});await render();notice('Trạng thái kết nối: '+(integrationLabels[result.state]||'Cần kiểm tra'),result.state!=='CONNECTED');});
      content.append(el('section',{class:'surface form-block'},status,el('p',{text:'Quyền hết hạn lúc '+time(item.expires_at)+' · Kiểm tra thành công gần nhất '+time(item.last_success_at)}),
        item.last_error?el('p',{class:'error',text:item.last_error}):null,
        el('div',{class:'toolbar'},verify,link('Cấp/thu hồi quyền tại nguồn',integrationGrantUrl(item))),
        el('details',{},el('summary',{text:'Phạm vi quyền và thao tác khác'}),el('p',{class:'path',text:item.granted_capabilities.join(', ')||'Chưa cấp quyền'}),
          button('Xem metadata được cấp quyền',async()=>{details.replaceChildren();const result=await api('/api/integrations/'+item.id+'/metadata');setState(result.state);if(result.state!=='CONNECTED'||!result.data)throw new Error(result.error||'Chưa đọc được metadata. Thử kiểm tra lại.');details.replaceChildren(el('pre',{class:'saved-content',text:JSON.stringify(result.data,null,2)}));},'quiet'),
          button('Ngắt kết nối tại TungOS',async()=>{details.replaceChildren();await api('/api/integrations/'+item.id+'/disconnect',{});await render();},'quiet'),details)));
      continue;
    }
    const blocked=state=>empty('Không đọc được nguồn',inactiveIntegrationStates.includes(state)?'Mở ứng dụng nguồn để cấp lại quyền rồi kết nối bằng mã mới.':'Kiểm tra quyền đang cấp hoặc thử lại khi nguồn sẵn sàng.',inactiveIntegrationStates.includes(state)?link('Mở trang cấp quyền',integrationGrantUrl(item),'button-link'):manage());
    if(inactiveIntegrationStates.includes(item.state)){content.append(status,blocked(item.state));continue;}
    if(!item.granted_capabilities.includes(applicationType+'.search')){content.append(status,blocked('GRANT_REQUIRED'));continue;}
    const query=el('input',{id:'knowledge-query-'+item.id,type:'search',required:'',maxlength:'200'});
    const knowledge=item.application_type==='knowledge',collection=el('select',{id:'knowledge-collection-'+item.id,disabled:''},option('','Mọi bộ sưu tập')),documentFilter=el('select',{id:'knowledge-document-'+item.id,disabled:''},option('','Mọi tài liệu'));
    const limit=el('select',{id:'knowledge-limit-'+item.id},...[1,10,20,50].map(value=>option(value,String(value))));limit.value='20';
    let offset=0,generation=0,controller=null;
    const cancel=button('Hủy tìm kiếm',()=>{controller?.abort();++generation;submit.disabled=false;cancel.disabled=true;pager.hidden=true;details.replaceChildren(el('p',{role:'status',text:'Đã hủy lượt tìm; kết quả cũ không được dùng.'}));},'quiet');cancel.disabled=true;
    const previous=button('Trang trước',()=>runSearch(Math.max(0,offset-Number(limit.value))),'quiet'),next=button('Trang sau',()=>runSearch(offset+Number(limit.value)),'quiet');previous.disabled=true;next.disabled=true;
    const submit=el('button',{type:'submit',class:'primary',text:knowledge?'Tìm tài liệu':'Tìm hồ sơ và việc làm'});
    const form=el('form',{class:'surface inline-form',onsubmit:event=>{event.preventDefault();act(()=>runSearch(0));}},field(knowledge?'Từ khóa tài liệu':'Từ khóa JD, hồ sơ hoặc lịch sử',query),submit,cancel);
    const pager=el('div',{class:'toolbar',hidden:''},previous,next);
    const isCurrent=current=>current===generation&&form.isConnected;
    const clearFilters=()=>{
      collection.replaceChildren(option('','Mọi bộ sưu tập'));collection.disabled=true;
      documentFilter.replaceChildren(option('','Mọi tài liệu'));documentFilter.disabled=true;
    };
    const fail=(state,error)=>{
      invalidate();
      setState(state);
      details.replaceChildren(error&&!inactiveIntegrationStates.includes(state)&&state!=='GRANT_REQUIRED'?empty('Không đọc được nguồn',error,manage()):blocked(state));
      if(state==='GRANT_REQUIRED'||inactiveIntegrationStates.includes(state))clearFilters();
      form.hidden=inactiveIntegrationStates.includes(state);
    };
    const invalidate=()=>{controller?.abort();++generation;offset=0;submit.disabled=false;cancel.disabled=true;previous.disabled=true;next.disabled=true;pager.hidden=true;details.replaceChildren(el('p',{role:'status',text:'Chọn Tìm để đọc lại nguồn.'}));};
    for(const input of [query,collection,documentFilter,limit])input.addEventListener(input===query?'input':'change',invalidate);
    const lifetime=new AbortController();
    window.addEventListener('hashchange',()=>lifetime.abort(),{once:true,signal:lifetime.signal});
    window.addEventListener('focus',()=>{
      if(!form.isConnected){lifetime.abort();return;}
      if(form.hidden||(!details.querySelector('.list-row')&&collection.disabled&&cancel.disabled))return;
      invalidate();clearFilters();controller=new AbortController();const current=generation;
      submit.disabled=true;
      statusLabel.className='badge';statusLabel.textContent='Đang kiểm tra quyền';
      details.replaceChildren(el('p',{role:'status',text:'Đang xác minh quyền ở ứng dụng nguồn…'}));
      act(async()=>{
        try{
          const result=await api('/api/integrations/'+item.id+'/test',{}, {signal:controller.signal});
          if(!isCurrent(current))return;
          if(result.state!=='CONNECTED'||!result.data){fail(result.state==='CONNECTED'?'BUSY':result.state,result.error);return;}
          if(!result.data.grant?.capabilities?.includes(applicationType+'.search')){fail('GRANT_REQUIRED');return;}
          setState(result.state);details.replaceChildren(el('p',{role:'status',text:'Đã kiểm tra quyền. Chọn Tìm để đọc lại nguồn.'}));
        }catch(error){if(isCurrent(current)&&error.name!=='AbortError')fail('UNAVAILABLE',error.message);}
        finally{if(isCurrent(current))submit.disabled=false;}
      });
    },{signal:lifetime.signal});
    async function runSearch(requestedOffset){
      controller?.abort();controller=new AbortController();const current=++generation;offset=requestedOffset;submit.disabled=true;cancel.disabled=false;previous.disabled=true;next.disabled=true;
      details.replaceChildren(el('p',{role:'status',text:'Đang tìm trong dữ liệu được cấp quyền…'}));
      const params=new URLSearchParams({q:query.value,limit:knowledge?limit.value:'20'});
      if(knowledge){params.set('offset',String(offset));params.set('status','active');if(collection.value)params.set('collection_id',collection.value);if(documentFilter.value)params.set('document_id',documentFilter.value);}
      try{
        const result=await api('/api/integrations/'+item.id+'/search?'+params,undefined,{signal:controller.signal});
        if(!isCurrent(current))return;
        if(result.state!=='CONNECTED'||!Array.isArray(result.data?.items)){fail(result.state==='CONNECTED'?'BUSY':result.state,result.error);return;}
        setState(result.state);
        const data=result.data,total=Number.isInteger(data.total)?data.total:data.items.length;
        const summary=el('p',{class:'info-note',role:'status',text:knowledge?(data.items.length+' kết quả trên trang · '+total+' kết quả trong giới hạn nguồn · phiên bản hiện hành'+(data.partial?' · Nguồn đã chạm giới hạn, chưa bao phủ hết.':'')):data.items.length+' kết quả theo quyền đã cấp'});
        details.replaceChildren(summary,data.items.length?el('div',{class:'surface'},...data.items.map(hit=>knowledge?knowledgeResult(item,hit,controller.signal,()=>isCurrent(current),fail):el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:hit.title}),el('p',{class:'saved-content',text:hit.snippet}),el('p',{text:({job:'Việc làm',profile:'Hồ sơ',history:'Lịch sử'})[hit.kind]||hit.kind})),link('Mở VietCareer',item.base_url)))):empty('Không có kết quả','Thử từ khóa khác trong phạm vi đã cấp quyền.'));
        pager.hidden=!knowledge||total<=Number(limit.value);
        previous.disabled=!knowledge||offset===0;next.disabled=!knowledge||offset+data.items.length>=total||offset+Number(limit.value)>1000;
      }catch(error){if(error.name!=='AbortError'&&current===generation&&form.isConnected)details.replaceChildren(empty('Không đọc được nguồn',error.message));}
      finally{if(current===generation){submit.disabled=false;cancel.disabled=true;}}
    }
    if(knowledge){
      const load=button('Lấy bộ lọc từ nguồn',async()=>{
        invalidate();controller=new AbortController();const current=generation;load.disabled=true;cancel.disabled=false;
        details.replaceChildren(el('p',{role:'status',text:'Đang đọc bộ lọc từ nguồn…'}));
        try{const result=await api('/api/integrations/'+item.id+'/metadata',undefined,{signal:controller.signal});if(!isCurrent(current))return;if(result.state!=='CONNECTED'||!result.data){fail(result.state==='CONNECTED'?'BUSY':result.state,result.error);return;}setState(result.state);
          collection.replaceChildren(option('','Mọi bộ sưu tập'),...result.data.collections.map(value=>option(value.id,value.name)));
          documentFilter.replaceChildren(option('','Mọi tài liệu'),...result.data.documents.map(value=>option(value.id,value.name+' · '+(value.activeVersion?'v'+value.activeVersion:'Chưa active'))));collection.disabled=false;documentFilter.disabled=false;
          details.replaceChildren(el('p',{role:'status',text:'Đã tải bộ lọc. Chọn bộ lọc và tìm trong phiên bản hiện hành.'}));
        }catch(error){if(error.name!=='AbortError'&&current===generation&&form.isConnected)details.replaceChildren(empty('Không tải được bộ lọc',error.message));}finally{load.disabled=false;if(current===generation)cancel.disabled=true;}
      },'quiet');
      const hasMetadata=item.granted_capabilities.includes('knowledge.document.metadata.read');
      form.append(el('details',{class:'search-filters'},el('summary',{text:'Bộ lọc và số kết quả mỗi trang'}),el('div',{class:'toolbar'},hasMetadata?load:el('p',{class:'field-note',text:'Cấp quyền metadata để lọc theo bộ sưu tập hoặc tài liệu.'}),field('Bộ sưu tập',collection),field('Tài liệu',documentFilter),field('Kết quả mỗi trang',limit))));
    }
    content.append(el('section',{},form,status,details,pager));
  }
}

function knowledgeResult(integration,hit,signal,isCurrent,onScopeError){
  const source=hit.source||{},actions=el('div',{class:'row-actions'},link('Mở Knowledge Assistant',integration.base_url+'/#library'));
  if(integration.granted_capabilities.includes('knowledge.document.source.read'))actions.append(button('Mở đúng nguồn',async()=>{
    try{
      const response=await fetch('/api/integrations/'+integration.id+'/original?'+new URLSearchParams({document_id:source.document,version:source.version}),{credentials:'same-origin',signal});
      if(!isCurrent())return;
      if(!response.ok)throw new Error('Không đọc được nguồn. Kiểm tra lại quyền truy cập.');
      if((response.headers.get('content-type')||'').includes('application/json')){
        const error=await response.json();
        if(!isCurrent())return;
        if(inactiveIntegrationStates.includes(error.state)||error.state==='GRANT_REQUIRED'){onScopeError(error.state);return;}
        throw new Error(error.error||integrationLabels[error.state]||'Nguồn không còn khả dụng.');
      }
      const blob=await response.blob();
      if(!isCurrent())return;
      const object=URL.createObjectURL(blob),download=el('a',{href:object,download:source.name||'knowledge-source'});download.click();setTimeout(()=>URL.revokeObjectURL(object),30000);
    }catch(error){if(isCurrent())throw error;}
  },'quiet'));
  return el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:source.name||'Tài liệu'}),el('p',{class:'saved-content',text:source.text||''}),el('p',{text:'Phiên bản '+(source.version||'Chưa có')+' · '+(source.page?'Trang '+source.page:'Dòng '+source.firstLine+'–'+source.lastLine)})),actions);
}

let searchAbort=null,searchGeneration=0;

function setupPalette(){
  let generation=0,controller=null,timer=null,returnFocus=null;
  const input=el('input',{id:'palette-query',type:'search',maxlength:'200',autocomplete:'off',role:'combobox','aria-controls':'palette-results','aria-expanded':'true',placeholder:'Tìm module, project, ghi chú…'}),results=el('div',{id:'palette-results',role:'listbox','aria-label':'Lệnh và kết quả'}),status=el('p',{class:'muted',role:'status'});
  const dialog=el('dialog',{class:'command-palette','aria-labelledby':'palette-title'},el('div',{class:'section-top'},el('h2',{id:'palette-title',text:'Lệnh nhanh'}),button('Đóng',()=>dialog.close(),'quiet')),field('Tìm lệnh hoặc dữ liệu local',input),status,results);
  document.body.append(dialog);
  function choose(title,action){return el('button',{type:'button',role:'option','aria-selected':'false',class:'palette-option',text:title,onclick:()=>{dialog.close();act(action);}});}
  async function update(){
    controller?.abort();controller=new AbortController();generation=Math.max(generation+1,Math.floor((performance.timeOrigin+performance.now())*1000));
    const current=generation,needle=input.value.trim().toLocaleLowerCase('vi');
    const actions=Object.entries(pages).filter(([,value])=>!needle||value[0].toLocaleLowerCase('vi').includes(needle)).slice(0,12).map(([page,value])=>choose('Mở '+value[0],()=>{location.hash=page;}));
    if(!needle||'ghi nhanh'.includes(needle))actions.unshift(choose('Ghi nhanh vào thư viện',()=>showProductivity()));
    for(const p of projects.filter(p=>p.app_url&&(!needle||p.name.toLocaleLowerCase('vi').includes(needle))).slice(0,5))actions.push(choose('Mở ứng dụng '+p.name,()=>{const opened=window.open(p.app_url,'_blank','noopener,noreferrer');if(opened)opened.opener=null;}));
    results.replaceChildren(...actions);status.textContent=needle?'Đang tìm dữ liệu local…':'Chọn module hoặc nhập từ khóa. Phím lên/xuống để chọn, Enter để mở, Escape để đóng.';
    if(!needle)return;
    try{
      const data=await api('/api/search?'+new URLSearchParams({q:input.value.trim(),channel:'palette',generation:current}),undefined,{signal:controller.signal});
      if(current!==generation||!dialog.open||data.cancelled)return;
      for(const item of data.items.slice(0,12))results.append(choose(item.title+' · '+(pages[item.page]?.[0]||item.kind),async()=>{if(item.page==='projects')return showProject(item.id);if(item.page==='productivity')return showProductivity(await api('/api/productivity/'+encodeURIComponent(item.id)));if(item.page==='jobs')return showRun(item.id);location.hash=item.page;}));
      actions.push(choose('Tìm tài liệu trong nguồn đã cấp quyền',()=>{location.hash='search?'+new URLSearchParams({q:input.value.trim(),connected:true});}));
      results.append(actions.at(-1));status.textContent=data.items.length+' kết quả local. Mở tìm tài liệu để kiểm tra quyền tại nguồn.';
    }catch(error){if(error.name!=='AbortError')status.textContent=error.message;}
  }
  input.addEventListener('input',()=>{clearTimeout(timer);controller?.abort();++generation;timer=setTimeout(()=>act(update),180);});
  dialog.addEventListener('keydown',event=>{const options=[...results.querySelectorAll('[role=option]')];if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();const index=options.indexOf(document.activeElement),next=(index+(event.key==='ArrowDown'?1:-1)+options.length)%options.length;options.forEach((o,i)=>o.setAttribute('aria-selected',String(i===next)));options[next]?.focus();}else if(event.key==='Home'&&event.target!==input){event.preventDefault();options[0]?.focus();}});
  dialog.addEventListener('close',()=>{controller?.abort();clearTimeout(timer);++generation;returnFocus?.focus();});
  function open(){if($('#shell').hidden)return;returnFocus=document.activeElement;input.value='';dialog.showModal();input.focus();act(update);}
  document.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();if(dialog.open)dialog.close();else open();}});
  const trigger=button('Lệnh nhanh · Ctrl+K',open,'quiet palette-trigger');
  trigger.setAttribute('aria-label','Lệnh nhanh · Ctrl+K');
  trigger.replaceChildren(el('span',{class:'palette-desktop',text:'Lệnh nhanh · Ctrl+K'}),el('span',{class:'palette-mobile',text:'Tìm kiếm'}));
  $('.topbar').append(trigger);
}
setupPalette();

async function renderSearch(content){
  const params=new URLSearchParams(location.hash.split('?')[1]||''),query=params.get('q')?.trim()||'';
  $('#global-query').value=query;
  $('#global-connected').checked=params.get('connected')==='true';
  content.append(el('p',{class:'reading',text:'Tìm trong project, tác vụ, repository, nguồn học liệu và thư viện cá nhân. Tài liệu và JD của ứng dụng khác cần adapter được cấp quyền riêng.'}));
  const filters={project_id:el('select',{id:'search-project'},option('','Mọi dự án'),...projects.map(p=>option(p.id,p.name))),entity_type:el('select',{id:'search-type'},...['','project','note','prompt','todo','run','repository','education_source','document','job','profile','history'].map(v=>option(v,v||'Mọi loại'))),source:el('select',{id:'search-source'},...['','core','knowledge','career'].map(v=>option(v,v||'Mọi nguồn'))),tag:el('input',{id:'search-tag',maxlength:'32'}),status:el('input',{id:'search-status',maxlength:'100'}),after:el('input',{id:'search-after',type:'date'}),before:el('input',{id:'search-before',type:'date'})};
  const names={project_id:'Dự án',entity_type:'Loại đối tượng',source:'Nguồn',tag:'Tag chính xác',status:'Trạng thái chính xác',after:'Từ ngày',before:'Đến ngày'};
  for(const [key,input] of Object.entries(filters))input.value=params.get(key)||'';
  content.append(el('details',{class:'surface form-block'},el('summary',{text:'Bộ lọc tìm kiếm'}),el('form',{class:'form-grid',onsubmit:event=>{event.preventDefault();for(const [key,input] of Object.entries(filters)){if(input.value)params.set(key,input.value);else params.delete(key);}location.hash='search?'+params;}},...Object.entries(filters).map(([key,input])=>field(names[key],input)),el('button',{type:'submit',class:'secondary',text:'Áp dụng bộ lọc'})),el('p',{class:'muted',text:'Tag, trạng thái và khoảng ngày áp dụng cho dữ liệu TungOS. Chọn Knowledge hoặc Career cần bật tìm trong nguồn đã cấp quyền.'})));
  if(!query){content.append(empty('Nhập từ khóa để bắt đầu','Tìm bằng tên, nội dung ghi chú hoặc tag đã lưu trong TungOS.'));return;}
  searchAbort?.abort();searchAbort=new AbortController();searchGeneration=Math.max(searchGeneration+1,Math.floor((performance.timeOrigin+performance.now())*1000));
  const generation=searchGeneration;
  params.set('generation',generation);params.set('channel','global');
  const data=await api('/api/search?'+params,undefined,{signal:searchAbort.signal});
  if(generation!==searchGeneration||data.cancelled)return;
  const results=el('section',{'aria-label':'K?t qu? t?m ki?m'});content.append(results);
  if(params.get('connected')==='true'){
    const lifetime=new AbortController();
    window.addEventListener('hashchange',()=>lifetime.abort(),{once:true,signal:lifetime.signal});
    window.addEventListener('focus',()=>{
      lifetime.abort();
      if(!results.isConnected)return;
      results.replaceChildren(el('p',{role:'status',text:'?ang ki?m tra l?i ngu?n ?? c?p quy?n?'}));
      act(render);
    },{signal:lifetime.signal});
  }
  if(data.sources?.length)results.append(el('div',{class:'surface form-block'},...data.sources.map(source=>el('p',{text:'Nguồn đã cấp quyền: '+(integrationLabels[source.state]||'Cần kiểm tra')+(source.error?' · '+source.error:'')}))));
  results.append(el('p',{class:'info-note',text:data.items.length+' kết quả'+(data.limited?' · Đã đạt giới hạn; thử từ khóa cụ thể hơn.':'.')}));
  if(!data.items.length){results.append(empty('Không có kết quả','Thử từ khóa khác hoặc thêm dữ liệu vào thư viện cá nhân.'));return;}
  for(const page of ['projects','productivity','jobs','github','education','knowledge','career']){
    const items=data.items.filter(item=>item.page===page);if(!items.length)continue;
    results.append(el('div',{class:'section-top'},el('h2',{text:pages[page][0]})),el('div',{class:'surface'},...items.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},button(item.title,async()=>{
      if(page==='projects')return showProject(item.id);
      if(page==='jobs')return showRun(item.id);
      if(page==='productivity')return showProductivity(await api('/api/productivity/'+encodeURIComponent(item.id)));
      if(page==='knowledge'||page==='career'){location.hash=page;return;}
      location.hash=page;
    },'project-link'),el('p',{class:'saved-content',text:item.snippet}))))));
  }
}

async function renderStorageFacts(content){
  const [overview,history]=await Promise.all([api('/api/disk/overview'),api('/api/disk/history')]);
  content.append(el('div',{class:'section-top'},el('h2',{text:'Dung lượng các ổ chứa workspace'})),el('div',{class:'surface'},...overview.volumes.map(volume=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:volume.root}),el('p',{text:volume.error?'Chưa đo được dung lượng ổ đĩa.':'Toàn ổ · Đã dùng '+bytes(volume.used)+' · Còn trống '+bytes(volume.free)+' / '+bytes(volume.total)}),el('p',{text:'Quan sát lúc '+time(volume.observed_at)}))))));
  content.append(el('div',{class:'section-top'},el('h2',{text:'Lịch sử phân tích'})));
  content.append(history.length?el('div',{class:'surface'},...history.slice(0,20).map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:projects.find(p=>p.id===item.project_id)?.name||item.project_id}),el('p',{text:time(item.finished_at||item.created_at)+' · '+diskMeasurement(item)}),el('p',{text:item.delta_bytes===null?item.comparison_note:'Chênh lệch so với '+time(item.baseline_at)+' là '+(item.delta_bytes<0?'−':'+')+bytes(Math.abs(item.delta_bytes))})),el('div',{class:'row-actions'},badge(item.status),button('Xem kết quả',()=>{diskId=item.id;return render();},'quiet'))))):empty('Chưa có lượt phân tích','Chọn một dự án đã đăng ký để bắt đầu đo.'));
  if(overview.known_cache_paths.length){
    const paths=overview.known_cache_paths.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:item.variable}),el('p',{class:'path',text:item.path}),el('p',{text:'Chưa đo dung lượng · '+(item.scope==='inside_granted_workspace'?'Trong workspace được cấp':'Ngoài phạm vi được cấp')}))));
    content.append(el('div',{class:'section-top'},el('h2',{text:'Vị trí cache đã cấu hình'})),el('div',{class:'surface'},...paths));
  }
  content.append(el('p',{class:'info-note',text:'Phân loại source, dependency, build và cache là quan sát theo đường dẫn. Cần xác minh khả năng tái tạo trước khi quyết định xử lý dữ liệu.'}));
  const artifacts=el('section',{'aria-live':'polite'});
  content.append(el('div',{class:'section-top'},el('h2',{text:'Artifact của TungOS'}),button('Đo artifact đã biết',async()=>{artifacts.replaceChildren(el('p',{role:'status',text:'Đang đọc kích thước file, tối đa 3 giây hoặc 50.000 mục…'}));const data=await api('/api/storage/artifacts');artifacts.replaceChildren(el('p',{class:'info-note',text:data.scope+(data.limited?' Đã chạm giới hạn; đây là số đo một phần.':'')}),el('div',{class:'surface'},...data.groups.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{class:'path',text:item.path}),el('p',{text:bytes(item.logical_bytes)+' · '+item.files+' file'+(item.limited?' · Chưa quét đủ':'')}))))),el('p',{class:'info-note',text:data.duration_seconds+' giây · '+data.errors+' lỗi đọc · '+data.skipped_links+' liên kết bỏ qua. Chưa xác minh khả năng tái tạo; chỉ cung cấp số đo để bạn đánh giá.'}));})),artifacts);
  const storage=el('section',{'aria-live':'polite'});content.append(el('div',{class:'toolbar'},button('Lập đề xuất xem xét artifact',async()=>{const value=await api('/api/storage/cleanup-proposal');storage.replaceChildren(el('p',{class:'info-note',text:'Đề xuất chỉ để xem xét. Giữ nguyên mọi dữ liệu và artifact incident; không có nút thực thi xoá.'}),el('div',{class:'surface'},...value.candidates.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{class:'path',text:item.path}),el('p',{text:bytes(item.logical_bytes)+' · Chủ sở hữu: '+item.owner}),el('p',{text:'Thay đổi: '+time(item.modified_at)+' · Tái tạo: '+item.reproducibility+' · Đang dùng: '+item.in_use}),el('p',{text:'Rủi ro: '+item.risk}))))));}),button('Xem cache từ cấu hình runtime',async()=>{const value=await api('/api/storage/caches');storage.replaceChildren(el('p',{class:'info-note',text:'Chỉ đọc đường dẫn cấu hình, không quét cache ngoài phạm vi hoặc nội dung credential/chat.'}),cacheReport(value));}),button('Xem profile backup ứng dụng',async()=>{const value=await api('/api/storage/app-backups');storage.replaceChildren(el('p',{class:'info-note',text:'Backup core không bao gồm toàn bộ ứng dụng. Profile mô tả phương thức và quyền cần có; dữ liệu cá nhân cần phạm vi riêng.'}),backupProfilesReport(value));})),storage);
}

function cacheReport(value){
  return el('div',{class:'surface form-block entry-form cache-report'},el('p',{text:'Đường dẫn từ môi trường: '+value.paths.length+'. Chưa đo dung lượng hoặc đọc nội dung cache.'}),...value.paths.map(item=>el('p',{class:'path',text:item.variable+': '+item.path+' · '+item.scope})),el('h3',{text:'Đường dẫn mặc định chưa xác minh'}),...value.default_candidates.map(item=>el('p',{class:'path',text:item.tool+': '+item.path+' · Ngoài phạm vi, chưa quét'})),el('h3',{text:'File cấu hình trong workspace'}),...(value.workspace_config_metadata.length?value.workspace_config_metadata.map(item=>el('p',{class:'path',text:item.path+' · '+bytes(item.bytes)+' · Chỉ metadata, không đọc nội dung'})):[el('p',{text:'Chưa tìm thấy file cấu hình trong phạm vi giới hạn.'})]),el('h3',{text:'Thiết lập chính thức để chuyển cache sang D'}),...value.migration_proposals.map(item=>el('p',{class:'path',text:item.tool+': '+item.official_setting+' → '+item.suggested_root+' · Chưa áp dụng'})),el('p',{text:'Xác minh cấu hình của công cụ và dữ liệu đang dùng trước khi thay đổi. Báo cáo này không đổi thiết lập toàn máy.'}));
}

function backupProfilesReport(value){
  const descriptions={knowledge:'PostgreSQL: logical dump vào đích mới; tài liệu gốc/uploads cần phạm vi riêng.',career:'PostgreSQL: logical dump vào đích mới; CV và uploads cần phạm vi riêng.',english:'Xuất tiến độ học từ chức năng backup của EnglishFlow. IndexedDB sách, pack và media cần bước xuất riêng.',hsk:'SQLite backup API cho nội dung, lần làm bài và kết quả. Media tách riêng; không kèm phiên đăng nhập.',interview:'SQL Server: COPY_ONLY + CHECKSUM; kiểm tra rồi restore vào database MỚI, không sao chép file DB đang dùng.'};
  const rows=value.map(item=>{
    const details=el('details',{},el('summary',{text:'Chi tiết kỹ thuật: version, restore, quyền và dữ liệu loại trừ'}),el('pre',{class:'saved-content',text:JSON.stringify(item,null,2)}));
    const guidance = item.tooling_status === 'NATIVE_PATH_CONFIGURATION_REQUIRED'
      ? 'Đã kiểm tra pg_dump và pg_restore 18.7 với DB thử. Khi chạy backup, chọn đường dẫn công cụ, database đã được cấp quyền và thư mục đích mới.'
      : 'Chọn ứng dụng và nguồn dữ liệu thuộc quyền của bạn, rồi chọn đích mới.';
    const main=el('div',{class:'row-main'},el('h3',{text:item.name}),el('p',{text:'Profile hướng dẫn · Chưa backup dữ liệu cá nhân'}),el('p',{text:descriptions[item.id]||item.method}),el('p',{text:'Database: '+item.database+' · Dung lượng ước tính: '+(Number.isFinite(item.estimated_bytes)?bytes(item.estimated_bytes):'Chưa đo')}),el('p',{text:guidance}),details);
    return el('article',{class:'list-row'},main);
  });
  return el('div',{class:'surface'},...rows);
}

async function renderSettingsFacts(content){
  const [health,backups]=await Promise.all([api('/api/health'),api('/api/backups')]);
  const backupRow=item=>{
    const results=Object.entries(item.integrity||{}),passed=results.length>0&&results.every(([,value])=>value==='ok');
    return el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:time(item.created_at)}),el('p',{text:bytes(item.bytes)}),el('details',{},el('summary',{text:'Chi tiết bản sao lưu'}),el('p',{class:'path saved-content',text:item.path}),el('p',{text:results.map(([name,status])=>name+' · '+status).join(' / ')}),button('Sao chép đường dẫn',()=>navigator.clipboard.writeText(item.path),'quiet'),link('Hướng dẫn khôi phục','/docs/setup'))),el('span',{class:'badge '+(passed?'ready':'degraded'),text:passed?'Đã kiểm tra tính toàn vẹn':'Cần xem chi tiết'}));
  };
  content.append(el('div',{class:'section-top'},el('h2',{text:'Bản sao lưu gần nhất'})),
    backups.length?el('div',{class:'surface'},backupRow(backups[0])):el('p',{class:'reading',text:'Chưa có bản sao lưu metadata.'}),
    backups.length>1?el('details',{class:'surface version-row'},el('summary',{text:'Lịch sử sao lưu ('+Math.min(backups.length-1,19)+')'}),...backups.slice(1,20).map(backupRow)):null,
    el('p',{class:'info-note',text:'Khôi phục vào thư mục mới bằng scripts/restore.py.'}));
  const status=el('div',{class:'surface'},...[
    ['Core',health.core.status==='up'?'Đang chạy':'Cần kiểm tra'],
    ['Cơ sở dữ liệu',health.database.status==='ready'?'Kết nối SQLite hoạt động':'Cần kiểm tra kết nối'],
    ['Tác vụ',health.runner.active+' đang chờ hoặc đang chạy'],
    ['Bộ lập lịch',health.scheduler.enabled?(health.scheduler.running?'Đang hoạt động':'Chưa khởi động'):'Đã tạm dừng'],
    ['AI trong TungOS','Chưa cấu hình; ứng dụng liên kết quản lý provider riêng']
  ].map(([title,text])=>el('article',{class:'list-row'},el('h3',{text:title}),el('span',{text}))));
  const enabled=el('input',{id:'scheduler-enabled',type:'checkbox'});enabled.checked=settings.scheduler_settings?.enabled!==false;
  const scheduler=el('form',{class:'entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{settings=await api('/api/settings',{scheduler_settings:{enabled:enabled.checked}});await render();notice('Đã lưu trạng thái bộ lập lịch.');});}},el('div',{class:'checkbox-row'},el('label',{},enabled,'Cho phép chạy lịch tự động')),el('button',{type:'submit',class:'secondary',text:'Lưu trạng thái lịch'}));
  content.append(el('div',{class:'section-top'},el('h2',{text:'Hệ thống'})),el('details',{class:'surface form-block'},el('summary',{text:'Trạng thái và bộ lập lịch'}),status,scheduler));
}

function renderProjects(content) {
  const last=projects.map(p=>p.observed_at).sort().at(-1);
  content.append(el('div',{class:'summary-line'},el('span',{},el('strong',{text:projects.length}),'dự án đã đăng ký'),el('span',{},el('strong',{text:projects.filter(p=>p.git.dirty).length}),'có thay đổi local'),el('span',{},el('strong',{text:projects.filter(p=>p.app_url).length}),'đã có URL'),el('span',{class:'last-scan',text:'Quét gần nhất: '+time(last)})));
  content.append(el('div',{class:'workspace-path'},el('strong',{text:'Workspace'}),el('span',{class:'path',text:settings.workspace_roots.join(' · ')})));
  if(!projects.length) { content.append(empty('Bắt đầu từ workspace của bạn','Quét để xem trước danh sách dự án. Chỉ đăng ký sau khi bạn xem kết quả.',button('Quét workspace',scan,'primary')));return; }
  const search=el('input',{id:'project-search',type:'search',placeholder:'Tìm tên, stack hoặc đường dẫn…','aria-label':'Tìm dự án',value:filter.query});
  const group=el('select',{id:'group-filter','aria-label':'Lọc nhóm'},option('','Tất cả nhóm'),...[...new Set(projects.map(p=>p.group))].sort().map(g=>option(g,g)));group.value=filter.group;
  const state=el('select',{id:'state-filter','aria-label':'Lọc trạng thái'},option('','Tất cả trạng thái'),...['not_configured','not_checked','ready','auth_required','degraded','unreachable'].map(s=>option(s,labels[s])));state.value=filter.state;
  const count=el('span',{class:'result-count'}), tableArea=el('div',{class:'surface table-scroll'});
  const update=()=>{filter={query:search.value,group:group.value,state:state.value};const found=projects.filter(p=>(!filter.group||p.group===filter.group)&&(!filter.state||statusOf(p)===filter.state)&&[p.name,p.root,...p.stack].join(' ').toLocaleLowerCase('vi').includes(filter.query.toLocaleLowerCase('vi')));count.textContent=found.length+' kết quả';tableArea.replaceChildren(found.length?projectTable(found):el('div',{class:'empty'},el('p',{text:'Không có dự án phù hợp. Thử đổi bộ lọc.'})));};
  search.addEventListener('input',update);group.addEventListener('change',update);state.addEventListener('change',update);
  content.append(el('div',{class:'toolbar'},search,group,state,count),tableArea,el('p',{class:'info-note',text:'Trạng thái URL là kết quả kiểm tra HTTP. Git, dữ liệu và worker được xác minh riêng; ứng dụng chưa chạy được giữ đúng trạng thái.'}));update();
}
function projectTable(items){return el('table',{class:'project-table'},el('thead',{},el('tr',{},el('th',{scope:'col',text:'Dự án'}),el('th',{scope:'col',class:'stack-column',text:'Công nghệ'}),el('th',{scope:'col',class:'group-column',text:'Nhóm'}),el('th',{scope:'col',class:'state-column',text:'Trạng thái'}))),el('tbody',{},...items.map(project=>el('tr',{},el('td',{class:'project-cell'},el('button',{class:'project-link',text:project.name,onclick:()=>act(()=>showProject(project.id))}),el('div',{class:'project-path path',title:project.root,text:project.root})),el('td',{class:'stack-column'},el('div',{class:'tags'},...project.stack.map(s=>el('span',{class:'tag',text:s})))),el('td',{class:'group-column small muted',text:project.group}),el('td',{class:'state-column'},badge(statusOf(project)),el('span',{class:'git-note',text:project.git.available?(project.git.branch||'detached')+(project.git.dirty?' · Có sửa local':' · Git sạch'):'Không có Git state'}))))));}

async function showProject(id) {
  const revision=++renderRevision;
  currentProject=id;clearInterval(pollTimer);const project=await api('/api/projects/'+id),content=$('#content');
  const recipes=await api('/api/projects/'+id+'/recipes');
  const details=el('section',{class:'project-detail'});
  details.append(button('Về danh sách',()=>{currentProject=null;return render();},'quiet'),el('div',{class:'detail-heading'},el('h2',{text:project.name}),appActionForDetail(project)));
  const facts=el('dl',{},el('dt',{text:'Thư mục'}),el('dd',{class:'path',text:project.root}),el('dt',{text:'Công nghệ'}),el('dd',{text:project.stack.join(', ')}),el('dt',{text:'Quét lúc'}),el('dd',{text:time(project.observed_at)}),el('dt',{text:'Manifest'}),el('dd',{class:'path',text:project.manifests.join(', ')||'Không tìm thấy ở phạm vi quét'}));
  const git=el('div',{},el('h3',{text:'Git đang quan sát'}),badge(project.git.dirty?'degraded':project.git.available?'succeeded':'not_checked'),el('p',{class:'field-note',text:project.git.available?(project.git.branch||'Detached HEAD')+' · '+(project.git.commit||'').slice(0,12):'Chưa có dữ liệu Git hợp lệ.'}),button('Cập nhật Git',async()=>{await api('/api/projects/'+id+'/git',{});return showProject(id);},'quiet'));
  if(project.remote) git.append(link('Xem repository',project.remote));
  details.append(el('div',{class:'surface detail-summary'},el('div',{},el('h3',{text:'Thông tin dự án'}),facts),git));
  const url=el('input',{id:'app-url',type:'url',placeholder:'http://127.0.0.1:5173',value:project.app_url});
  const config=el('form',{class:'surface form-block',onsubmit:event=>{event.preventDefault();act(async()=>{await api('/api/projects/'+id+'/configure',{app_url:url.value});await loadBase();await showProject(id);notice('Đã lưu URL. Kiểm tra kết nối để ghi nhận trạng thái.');});}},el('h3',{text:'Kết nối ứng dụng'}),el('div',{class:'form-grid'},field('URL local đã đăng ký',url),el('button',{class:'primary',type:'submit',text:'Lưu URL'})),el('p',{class:'field-note',text:'Chọn URL đúng từ hướng dẫn chạy của ứng dụng. TungOS giữ riêng phiên đăng nhập và không tự chạy migration.'}),el('div',{class:'facts'},badge(project.health.status),el('span',{text:'Kiểm tra lúc: '+time(project.health.observed_at)})),button('Kiểm tra kết nối',async()=>{await api('/api/projects/'+id+'/health',{});await showProject(id);},'secondary'));
  details.append(el('div',{class:'section-top'},el('h2',{text:'Mở và vận hành'})),config);
  const recipe=el('select',{id:'recipe','aria-label':'Chọn kiểm tra đã duyệt'},...recipes.map(r=>option(r.id,r.label)));
  details.append(el('div',{class:'section-top'},el('h2',{text:'Kiểm tra dự án'})),el('div',{class:'surface form-block'},el('p',{class:'reading',text:'Chỉ chạy các kiểm tra đã duyệt bên dưới. Script ứng dụng được phát hiện trong manifest cần rà soát trước khi đưa vào runner.'}),recipes.length?el('div',{class:'form-grid'},recipe,button('Chạy kiểm tra',async()=>{const run=await api('/api/projects/'+id+(recipes.find(r=>r.id===recipe.value)?.kind==='service'?'/services':'/run'),{recipe_id:recipe.value});location.hash='jobs';notice('Đã tạo tác vụ '+run.id.slice(0,8));},'primary')):el('p',{class:'muted',text:'Chưa có recipe phù hợp cho dự án này.'}),button('Xuất ngữ cảnh cho Codex',async()=>{const data=await api('/api/projects/'+id+'/context');const text=el('textarea',{'aria-label':'Ngữ cảnh dự án',readonly:'',rows:'7'});text.value=data.text;details.append(el('div',{class:'section-top'},el('h2',{text:'Ngữ cảnh dự án'})),text);text.focus();},'quiet')));
  await renderEntityLinks(details,{source:'core',type:'project',entity_id:id});
  await renderDeveloperProject(details,project);
  if(revision===renderRevision)content.replaceChildren(details);
}
function appActionForDetail(project){return project.app_url?link('Mở ứng dụng',project.app_url,'button-link'):badge('not_configured');}
function integrationList(items){return el('div',{class:'surface'},...items.map(p=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:p.name}),el('p',{text:p.stack.join(' · ')}),el('p',{},badge(statusOf(p)))),el('div',{class:'row-actions'},button('Chi tiết',()=>showProject(p.id),'quiet'),appAction(p)))));}
async function renderIntegrations(content){
  const isKnowledge=currentPage==='knowledge';
  await renderIntegrationsCenter(content,isKnowledge?'knowledge':'career');
  const items=projects.filter(project=>project.group===(isKnowledge?'Tài liệu':'Nghề nghiệp'));
  if(!items.length)return;
  if(isKnowledge){
    content.append(el('details',{class:'surface form-block'},el('summary',{text:'Mở ứng dụng kho tài liệu'}),integrationList(items)));
    return;
  }
  const tasks={'VietCareer AI':'Hồ sơ và việc làm','Resume-Matcher':'So khớp CV với mô tả công việc','Interview Practice':'Luyện phỏng vấn'};
  content.append(el('div',{class:'section-top'},el('h2',{text:'Công việc trong ứng dụng nguồn'})),el('div',{class:'surface'},...items.map(project=>{
    const title=tasks[project.root.split(/[\\/]/).at(-1)]||project.name;
    return el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:title}),el('p',{text:project.name})),project.app_url?link('Mở '+project.name,project.app_url):el('a',{href:'#apps',text:'Xem cấu hình ứng dụng'}));
  })));
}
async function renderEducationSources(content){
  const [data,catalog,sources]=await Promise.all([api('/api/education'),api('/api/education/catalog'),api('/api/education/sources')]);
  const source=el('select',{id:'education-catalog',required:''},option('','Chọn nguồn'),...catalog.map(s=>option(s.catalog_id,s.name))),feedback=el('div',{'aria-live':'polite'});
  const sourceError=(target,raw)=>target.replaceChildren(el('p',{class:'error',role:'alert',text:educationError(raw)}),educationDiagnostics(raw));
  const register=el('button',{type:'submit',class:'primary',text:'Đăng ký nguồn'});
  content.append(el('div',{class:'section-top'},el('h2',{text:'Đăng ký nguồn'})),el('form',{class:'surface inline-form',onsubmit:async event=>{
    event.preventDefault();if(register.disabled)return;register.disabled=true;feedback.replaceChildren();
    try{await api('/api/education/sources',{catalog_id:source.value});await render();notice('Đã đăng ký phiên bản nguồn. Chọn Đưa vào hàng chờ để đọc các câu.');}catch(error){sourceError(feedback,error.message);}finally{register.disabled=false;}
  }},field('Nguồn trong danh mục',source),register),feedback);
  content.append(el('div',{class:'section-top'},el('h2',{text:'Nguồn đã đăng ký'})),sources.length?el('div',{class:'surface'},...sources.map(s=>{
    const status=el('div',{'aria-live':'polite'}),stage=el('button',{type:'button',class:'secondary',text:'Đưa vào hàng chờ',onclick:async()=>{
      if(stage.disabled)return;stage.disabled=true;status.replaceChildren();
      try{
        const result=await api('/api/education/stage',{source_id:s.id});
        if(result.error){sourceError(status,result.error);return;}
        educationTab='queue';educationVersion=s.version_id;educationOffset=0;await render();notice('Đã đọc nguồn vào hàng chờ.');
      }catch(error){sourceError(status,error.message);}finally{stage.disabled=false;}
    }});
    if(s.error)sourceError(status,s.error);
    return el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:s.name}),el('p',{text:[educationState(s.processing_status),s.license,educationState(s.rightsStatus)].filter(Boolean).join(' · ')}),status),stage);
  })):empty('Chưa đăng ký nguồn nào','Chọn nguồn có sẵn trong danh mục để bắt đầu.'));
  const apps=projects.filter(p=>data.apps.some(a=>a.name===p.name));
  content.append(el('div',{class:'section-top'},el('h2',{text:'Nguồn đã phát hiện'})),el('p',{class:'reading',text:'Số mục đọc từ tệp trong workspace. Xem trạng thái kiểm duyệt và quyền của từng phiên bản trong hàng chờ.'}));
  if(apps.length)content.append(integrationList(apps));
  if(data.sources.length)content.append(el('div',{class:'surface table-scroll'},el('table',{class:'source-table'},el('thead',{},el('tr',{},...['Nguồn','Số mục','Quyền sử dụng'].map(text=>el('th',{scope:'col',text})))),el('tbody',{},...data.sources.map(item=>el('tr',{class:'source-row'},el('td',{},el('strong',{text:item.name}),el('p',{class:'path muted',text:item.path})),el('td',{text:item.count.toLocaleString('vi-VN')}),el('td',{text:item.rights})))))));
  const warnings=new Map();
  for(const raw of data.warnings){
    const message=educationError(raw),details=warnings.get(message)||[];
    if(message!==raw)details.push(raw);warnings.set(message,details);
  }
  if(warnings.size)content.append(el('ul',{class:'bullet-list'},...[...warnings].map(([message,details])=>el('li',{},el('p',{text:message}),details.length?educationDiagnostics(details.join('\n')):null))));
}
let githubAddUrl='',githubAddOpen=false;
async function renderGithubTracked(content){
  const input=el('input',{id:'github-url',type:'url',required:'',maxlength:'400',value:githubAddUrl,placeholder:'https://github.com/owner/repository','aria-describedby':'github-add-error'});
  const error=el('p',{id:'github-add-error',class:'error',role:'alert',hidden:''});
  const submit=el('button',{class:'primary',type:'submit',text:'Lưu theo dõi'});
  const add=el('details',{class:'surface form-block'},el('summary',{text:'Thêm repository'}),el('form',{class:'entry-form',onsubmit:async event=>{
    event.preventDefault();submit.disabled=true;error.hidden=true;input.removeAttribute('aria-invalid');
    try{
      const repo=await api('/api/github',{url:input.value});
      githubAddUrl='';githubAddOpen=false;
      if(currentPage==='github'){await render();$('#github-tracked-title')?.focus();notice(repo.status==='ready'?'Đã thêm repository và tải metadata.':'Đã thêm repository. Xem trạng thái metadata trong danh sách.');}
    }catch(failure){error.textContent=failure.message;error.hidden=false;input.setAttribute('aria-invalid','true');}
    finally{submit.disabled=false;}
  }},field('URL repository',input),error,submit));
  add.open=githubAddOpen;
  add.addEventListener('toggle',()=>{if(add.isConnected)githubAddOpen=add.open;});
  input.addEventListener('input',()=>{githubAddUrl=input.value;error.hidden=true;input.removeAttribute('aria-invalid');});
  content.append(el('div',{class:'section-top'},el('h2',{id:'github-tracked-title',tabindex:'-1',text:'Repository đang theo dõi'})));
  const items=await api('/api/github');
  if(!items.length)content.append(empty('Chưa theo dõi repository nào','Thêm URL GitHub để bắt đầu theo dõi.'));
  else content.append(el('div',{class:'surface'},...items.map(repo=>{
    const metadata=repo.metadata||{},state=repo.status||'not_checked',observed=repo.snapshots?.at(-1)?.observed_at;
    const refresh=el('button',{type:'button',class:'secondary',text:'Cập nhật metadata'}),result=el('p',{class:'error',role:'alert'});
    refresh.addEventListener('click',async()=>{
      refresh.disabled=true;result.textContent='';
      try{await api('/api/github/'+encodeURIComponent(repo.id)+'/refresh',{});if(currentPage==='github')await render();}
      catch(failure){result.textContent=failure.message;}
      finally{refresh.disabled=false;}
    });
    return el('article',{class:'list-row'},el('div',{class:'row-main'},
      el('h3',{},link(metadata.full_name||repo.owner+'/'+repo.repo,repo.url)),
      el('p',{text:metadata.description||repo.description||(repo.metadata?'Chưa có mô tả từ GitHub.':'Chưa tải metadata.')}),
      el('div',{class:'facts'},
        el('span',{text:'Sao '+(metadata.stargazers_count??repo.stars??'Chưa có dữ liệu')}),
        el('span',{text:'Giấy phép '+(metadata.license?.spdx_id||repo.license||'Chưa xác định')}),
        el('span',{text:'Quan sát metadata '+time(observed)})),
      el('p',{text:'Kiểm tra API '+time(repo.checked_at)}),
      el('p',{class:repo.error?'error small':'small muted',text:repo.error||repo.growth_note||'Chưa đủ lịch sử để tính tăng trưởng.'}),result),
      el('div',{class:'row-actions'},state==='ready'?el('span',{class:'badge ready',text:'Đã tải metadata'}):badge(state),refresh));
  })));
  content.append(add);
  return items;
}


async function renderJobs(content){const runs=await api('/api/runs');content.append(el('div',{class:'section-top'},el('h2',{text:'Lịch sử kiểm tra'}),button('Làm mới',()=>render(),'quiet')));if(!runs.length)content.append(empty('Chưa chạy kiểm tra nào','Vào chi tiết dự án, chọn một recipe đã duyệt để bắt đầu.',button('Xem dự án',()=>{location.hash='projects';},'primary')));else content.append(el('div',{class:'surface'},...runs.slice(0,30).map(run=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:run.recipe_id}),el('p',{class:'path',text:run.project_root}),el('p',{text:time(run.created_at)+(run.exit_code===null?'':' · Exit '+run.exit_code)})),el('div',{class:'row-actions'},badge(run.status),button('Xem log',()=>showRun(run.id),'quiet'))))));content.append(el('p',{class:'info-note'},el('a',{href:'#automation',text:'Qu?n l? workflow v? l?ch ch?y'})));if(runs.some(r=>['running','queued'].includes(r.status)))pollTimer=setInterval(()=>{if(!currentRun)act(()=>render());},2500);}
async function showRun(id){const revision=++renderRevision;currentRun=id;clearInterval(pollTimer);const run=await api('/api/runs/'+id);if(revision!==renderRevision)return;const panel=el('section',{},button('Về lịch sử',()=>{currentRun=null;return render();},'quiet'),el('div',{class:'detail-heading'},el('h2',{text:run.recipe_id}),badge(run.status)),el('p',{class:'reading path',text:run.project_root}),el('div',{class:'facts'},el('span',{text:'Tạo: '+time(run.created_at)}),el('span',{text:'Kết thúc: '+time(run.finished_at)}),el('span',{text:'Exit: '+(run.exit_code??'Chưa có')})),el('pre',{class:'log',text:run.log||'Chưa có log.'}));if(run.error)panel.append(el('p',{class:'error status-text',text:run.error}));if(['queued','running'].includes(run.status)){panel.append(button('Hủy tác vụ',async()=>{await api('/api/runs/'+id+'/cancel',{});return showRun(id);},'secondary'));pollTimer=setInterval(()=>act(()=>showRun(id)),2000);}$('#content').replaceChildren(panel);}
async function renderSchedules(content){
  const [schedules,repositories,workflows]=await Promise.all([api('/api/schedules'),api('/api/github'),api('/api/workflows')]);
  content.append(el('div',{class:'section-top'},el('h2',{text:'Lịch tự động'})));
  const action=el('select',{id:'schedule-action'},option('health','Kiểm tra URL ứng dụng'),option('github_refresh','Cập nhật GitHub'),option('workflow','Workflow đã lưu'));
  const target=el('select',{id:'schedule-target',required:''}),type=el('select',{id:'schedule-type'},option('interval','Theo khoảng thời gian'),option('once','Một lần'),option('daily','Hằng ngày'),option('weekly','Hằng tuần'));
  const interval=el('input',{id:'schedule-minutes',type:'number',min:'1',max:'525600',value:'60'}),at=el('input',{id:'schedule-time',type:'time',value:'09:00'}),runAt=el('input',{id:'schedule-run-at',type:'datetime-local'}),weekday=el('select',{id:'schedule-weekday'},...['Thứ hai','Thứ ba','Thứ tư','Thứ năm','Thứ sáu','Thứ bảy','Chủ nhật'].map((name,index)=>option(index,name)));
  const enabled=el('input',{id:'schedule-enabled',type:'checkbox'}),preview=el('section',{'aria-live':'polite'});
  const updateTarget=()=>{const options=action.value==='health'?projects.filter(p=>p.app_url).map(p=>option(p.id,p.name)):action.value==='workflow'?workflows.map(w=>option(w.id,w.name)):repositories.map(r=>option(r.id,r.metadata?.full_name||r.id));target.replaceChildren(...(options.length?options:[option('','Chưa có đích phù hợp')]));};action.addEventListener('change',updateTarget);updateTarget();
  const timing=[field('Chu kỳ (phút)',interval),field('Giờ chạy theo múi giờ đã chọn',at),field('Ngày giờ chạy một lần',runAt),field('Ngày trong tuần',weekday)];
  const updateTiming=()=>{timing[0].hidden=type.value!=='interval';timing[1].hidden=!['daily','weekly'].includes(type.value);timing[2].hidden=type.value!=='once';timing[3].hidden=type.value!=='weekly';};type.addEventListener('change',updateTiming);updateTiming();
  const body=()=>({action:action.value,target_id:target.value,type:type.value,timezone:settings.timezone,enabled:enabled.checked,...(type.value==='interval'?{interval_seconds:Number(interval.value)*60}:type.value==='once'?{run_at:runAt.value+(settings.timezone==='UTC'?'+00:00':'+07:00')}:{at:at.value,...(type.value==='weekly'?{weekday:Number(weekday.value)}:{})})});
  const selectedLabel=select=>select.selectedOptions[0]?.textContent||'Chưa chọn';
  const summary=el('p',{class:'field-note'});let previewRevision=0;
  const updateSummary=()=>{
    const when={interval:'Mỗi '+interval.value+' phút',once:runAt.value?runAt.value.replace('T',' '):'Chưa chọn ngày giờ',daily:'Hằng ngày lúc '+at.value,weekly:selectedLabel(weekday)+' lúc '+at.value}[type.value];
    summary.textContent=[selectedLabel(action),selectedLabel(target),when+' ('+settings.timezone+')',enabled.checked?'Bật khi lưu':'Tắt khi lưu'].join(' · ');
    preview.replaceChildren();
    ++previewRevision;
  };
  const form=el('form',{class:'inline-form',oninput:updateSummary,onchange:updateSummary,onsubmit:event=>{
    event.preventDefault();if(form.inert)return;form.inert=true;
    act(async()=>{try{await api('/api/schedules',body());if(!form.isConnected)return;await render();notice(enabled.checked?'Đã lưu và bật lịch theo lựa chọn.':'Đã lưu lịch ở trạng thái tắt.');}finally{form.inert=false;}});
  }},field('Công việc',action),field('Đích đã đăng ký',target),field('Kiểu lịch',type),...timing,el('label',{class:'search-source'},enabled,'Bật lịch sau khi lưu'),button('Xem giờ chạy tiếp theo',async()=>{const revision=++previewRevision,value=await api('/api/schedules/preview',body());if(revision===previewRevision)preview.replaceChildren(el('p',{class:'info-note',text:'Tiếp theo '+time(value.next_run_at)+' · '+(value.timezone||settings.timezone)}));},'secondary'),el('button',{class:'primary',type:'submit',text:'Tạo lịch'}));
  updateSummary();
  content.append(el('details',{class:'surface form-block',...(currentPage==='jobs'?{open:''}:{})},el('summary',{text:'Thêm lịch chạy'}),form,summary,preview,el('p',{class:'info-note',text:'Lịch mới mặc định tắt. Khi TungOS dừng, lịch không chạy. Sau khi khởi động lại, hệ thống chỉ xử lý một lượt đã lỡ.'})));
  if(schedules.length)content.append(el('div',{class:'surface'},...schedules.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:item.name||item.action}),el('p',{text:(item.type||'interval')+' · Tiếp theo: '+time(item.next_run_at)+' · Gần nhất: '+time(item.last_run_at)}),item.last_error?el('p',{class:'error',text:item.last_error}):null),el('div',{class:'row-actions'},el('span',{class:'small muted',text:item.enabled?'Đang bật':'Đã tắt'}),button(item.enabled?'Tắt lịch':'Bật lịch',async()=>{await api('/api/schedules/'+item.id+'/toggle',{enabled:!item.enabled});await render();},'quiet'))))));
}
function diskMeasurement(result){
  const measured=result.status==='succeeded'||((result.file_count??result.files)>0&&Number.isFinite(result.logical_bytes));
  if(!measured)return 'Chưa có số đo';
  const complete=result.status==='succeeded'&&!result.truncated&&!result.errors;
  return (complete?'Đã đo trong phạm vi dự án':'Đã đo một phần')+' · '+bytes(result.logical_bytes);
}
async function renderDisk(content){
  const target=el('select',{id:'disk-project',required:''},option('','Chọn một dự án'),...projects.map(p=>option(p.id,p.name)));
  const submit=el('button',{class:'primary',type:'submit',text:'Phân tích dung lượng'});
  content.append(el('form',{class:'surface inline-form',onsubmit:event=>{event.preventDefault();if(submit.disabled)return;act(async()=>{submit.disabled=true;try{const scan=await api('/api/disk',{project_id:target.value});diskId=scan.id;if(currentPage==='disk')await render();}finally{submit.disabled=false;}});}},field('Phạm vi được đo',target),submit),el('p',{class:'info-note',text:'Đo kích thước logic trong dự án, tối đa 50.000 tệp hoặc 30 giây. Bỏ qua liên kết đến đường dẫn khác.'}));
  if(!diskId)return;
  const result=await api('/api/disk/'+diskId),project=projects.find(item=>item.id===result.project_id),active=['queued','running'].includes(result.status);
  if(project)target.value=project.id;
  const panel=el('div',{class:'surface'},el('div',{class:'progress-line'},badge(result.status),el('p',{text:diskMeasurement(result)}),active?button('Hủy phân tích',async()=>{await api('/api/disk/'+result.id+'/cancel',{});await render();},'quiet'):null));
  panel.append(el('div',{class:'form-block'},el('h3',{text:project?.name||'Dự án của lượt quét'}),el('p',{text:'Bắt đầu '+time(result.created_at)+' · Kết thúc '+time(result.finished_at)}),project?el('details',{},el('summary',{text:'Đường dẫn được đo'}),el('p',{class:'path saved-content',text:project.root})):null,result.errors?el('p',{text:result.errors+' lỗi đọc'}):null));
  const groups=Object.entries(result.categories||result.groups||{}).filter(([,value])=>(typeof value==='number'?value:value.bytes)>0);
  if(groups.length)panel.append(el('div',{class:'form-block'},el('h3',{text:'Theo loại dữ liệu đã đo'}),el('div',{class:'facts'},...groups.map(([name,value])=>el('span',{},el('strong',{text:({source:'Mã nguồn',dependency:'Thư viện',build:'Bản dựng',cache:'Cache',data:'Dữ liệu',log:'Log',other:'Khác'}[name]||name)+' · '}),bytes(typeof value==='number'?value:value.bytes))))));
  const files=result.largest_files||result.top_files||[];
  if(files.length)panel.append(el('div',{class:'table-scroll',tabindex:'0',role:'region','aria-label':'Tệp lớn đã đo'},el('table',{},el('thead',{},el('tr',{},el('th',{scope:'col',text:'Tệp lớn đã đo'}),el('th',{scope:'col',text:'Kích thước logic'}))),el('tbody',{},...files.map(file=>el('tr',{},el('td',{class:'path saved-content',text:file.path}),el('td',{text:bytes(file.logical_bytes)})))))));
  content.append(el('div',{class:'section-top'},el('h2',{text:'Kết quả phân tích'})),panel);
  if(result.error)content.append(el('p',{class:'error status-text',text:result.error}));
  if(active)pollTimer=setInterval(()=>act(render),1500);
}
function renderSettings(content){
  const timezone=el('select',{id:'timezone'},option('Asia/Ho_Chi_Minh','Việt Nam (UTC+7)'),option('Asia/Bangkok','Bangkok (UTC+7)'),option('UTC','UTC'));timezone.value=settings.timezone;
  content.append(el('div',{class:'section-top'},el('h2',{text:'Chung'})),el('form',{class:'surface inline-form',onsubmit:event=>{event.preventDefault();act(async()=>{settings=await api('/api/settings',{timezone:timezone.value});await render();notice('Đã lưu cài đặt.');});}},field('Múi giờ hiển thị',timezone),el('button',{class:'primary',type:'submit',text:'Lưu cài đặt'})));
  content.append(el('details',{class:'surface version-row'},el('summary',{text:'Đường dẫn workspace và dữ liệu'}),el('h3',{text:'Workspace được cấp'}),el('p',{class:'path saved-content',text:settings.workspace_roots.join('\n')}),el('p',{text:'Thay workspace bằng tham số --workspace khi khởi động.'}),el('h3',{text:'Thư mục dữ liệu'}),el('p',{class:'path saved-content',text:settings.data_root}),el('p',{text:'Chọn thư mục dữ liệu riêng bằng tham số -DataRoot khi khởi động.'})));
  const exports=el('input',{id:'backup-exports',type:'checkbox'});
  const submit=el('button',{type:'submit',class:'secondary',text:'Tạo bản sao lưu'});
  const backupForm=el('form',{class:'surface form-block entry-form',onsubmit:event=>{
    event.preventDefault();
    if(submit.disabled)return;
    act(async()=>{
      submit.disabled=true;
      try{
        const backup=await api('/api/backup',{include_exports:exports.checked});
        if(currentPage==='settings')await render();
        const missing=backup.exports.missingIds.length;
        notice('Đã tạo bản sao lưu: '+backup.path+(missing?' · Thiếu '+missing+' tệp gói học liệu.':''));
      }finally{submit.disabled=false;}
    });
  }},el('p',{class:'reading',text:'Sao lưu SQLite và cấu hình TungOS. DB, uploads, CV và tài liệu gốc do từng ứng dụng sao lưu riêng. Thông tin đăng nhập được loại trừ. Lịch tự động tạm dừng khi khôi phục.'}),
  el('div',{class:'checkbox-row'},el('label',{},exports,'Kèm tệp gói học liệu đã xuất')),el('div',{},submit));
  content.append(el('div',{class:'section-top'},el('h2',{text:'Dữ liệu và sao lưu'})),el('details',{class:'surface form-block'},el('summary',{text:'Tạo bản sao lưu metadata'}),backupForm));
}

async function scan(){const action=$('#scan');action.disabled=true;action.textContent='Đang quét…';const preview=$('#preview');preview.hidden=false;preview.replaceChildren(el('h2',{text:'Đang đọc metadata workspace'}),el('p',{text:'Bỏ qua dependency, cache và dữ liệu lớn. Không chạy script ứng dụng.'}));try{let result=await api('/api/discovery',{});while(result.status==='running'){await new Promise(resolve=>setTimeout(resolve,650));result=await api('/api/discovery');}if(result.status!=='succeeded')throw new Error(result.error||'Không quét được workspace.');preview.replaceChildren(el('h2',{text:'Tìm thấy '+result.projects.length+' dự án'}),el('p',{text:'Xem danh sách trước khi lưu vào registry. Các dữ liệu và thay đổi local được giữ nguyên.'}),el('details',{},el('summary',{text:'Xem tên và đường dẫn'}),el('ul',{},...result.projects.map(p=>el('li',{},el('strong',{text:p.name+' '}),el('span',{class:'path',text:p.root}))))),button('Đăng ký danh sách này',async()=>{projects=await api('/api/discovery/register',{preview_id:result.id});preview.hidden=true;await render();notice('Đã lưu '+projects.length+' dự án. Quét lại giữ nguyên ID.');},'primary'),button('Đóng preview',()=>{preview.hidden=true;},'quiet'));}finally{action.disabled=false;action.textContent='Quét workspace';}}

function setupNavigation(){
  const nav=$('#navigation'),rail=$('.rail'),shell=$('#shell');
  const groups=[['Không gian',['overview','projects','apps']],['Học tập & công việc',['knowledge','education','career','productivity']],['Công cụ',['developer','github','jobs','automation','notifications']],['Hệ thống',['integrations','setup','disk','settings']]];
  for(const [name,routes] of groups){
    const links=routes.map(route=>nav.querySelector('[data-page="'+route+'"]'));
    nav.append(el('details',{class:'nav-group',open:''},el('summary',{text:name}),el('div',{},...links)));
  }
  const drawer=el('dialog',{id:'navigation-drawer',class:'navigation-drawer','aria-labelledby':'navigation-title'},el('div',{class:'drawer-heading'},el('h2',{id:'navigation-title',text:'Điều hướng'}),button('Đóng điều hướng',()=>drawer.close(),'quiet')));
  document.body.append(drawer);
  drawer.addEventListener('close',()=>{shell.prepend(rail);$('#menu').setAttribute('aria-expanded','false');});
  $('#menu').addEventListener('click',()=>{drawer.append(rail);drawer.showModal();$('#menu').setAttribute('aria-expanded','true');nav.querySelector('[aria-current=page]')?.focus();});
  nav.addEventListener('click',event=>{if(event.target.closest('a')&&drawer.open){drawer.close();$('#main').focus();}});
  matchMedia('(min-width:761px)').addEventListener('change',event=>{if(event.matches&&drawer.open)drawer.close();});
}
setupNavigation();
$('#scan').addEventListener('click',()=>act(scan));
$('#global-search-form').addEventListener('submit',event=>{event.preventDefault();const params=new URLSearchParams(currentPage==='search'?location.hash.split('?')[1]||'':'');params.set('q',$('#global-query').value.trim());params.set('connected',String($('#global-connected').checked));const hash='#search?'+params;if(location.hash===hash)act(navigate);else location.hash=hash;});
$('#logout').addEventListener('click',()=>act(async()=>{await api('/api/session/logout',{});showLogin();}));
$('#login-form').addEventListener('submit',event=>{event.preventDefault();login($('#pairing').value);});
async function login(secret){try{const session=await api('/api/session',{pairing_secret:secret});csrf=session.csrf;$('#pairing').value='';$('#login').hidden=true;$('#shell').hidden=false;await navigate();}catch(error){$('#login-error').textContent=error.message;showLogin();}}
window.addEventListener('hashchange',()=>{if(!$('#shell').hidden)act(navigate);});
(async()=>{const fragment=new URLSearchParams(location.hash.slice(1));const pairing=fragment.get('pair');if(pairing){history.replaceState(null,'',location.pathname+'#overview');return login(pairing);}try{csrf=(await api('/api/session')).csrf;$('#login').hidden=true;$('#shell').hidden=false;await navigate();}catch{showLogin();}})();
async function renderOverview(content){
  const [data,apps,failed]=await Promise.all([api('/api/overview'),api('/api/apps'),api('/api/notifications/inbox?severity=error&page_size=5')]);
  const counts=data.counts,unconfigured=apps.profiles.filter(item=>item.approval!=='VERIFIED').length;
  const attention=[
    [data.education.NEEDS_REVIEW||0,'Học liệu chờ duyệt','Kiểm tra nội dung, đáp án và quyền trước khi xuất.','#education?tab=queue&status=NEEDS_REVIEW'],
    [data.education.BLOCKED_RIGHTS||0,'Học liệu cần xác minh quyền','Mở nguồn và bằng chứng quyền sử dụng.','#education?tab=queue&status=BLOCKED_RIGHTS'],
    [unconfigured,'Ứng dụng cần thiết lập','Hoàn tất profile và điều kiện khởi động.','#apps?needs_setup=true'],
    [failed.total,'Sự kiện lỗi cần xem','Xem tác vụ và thông tin khắc phục đã ghi nhận.','#notifications?severity=error']
  ].filter(([value])=>value>0);
  content.append(el('div',{class:'section-top'},el('h2',{text:'Việc cần xử lý'}),el('a',{href:'#education?tab=queue',class:'button-link',text:'Mở hàng chờ'})));
  content.append(attention.length?el('div',{class:'surface attention-list'},...attention.map(([value,title,description,href])=>el('article',{class:'list-row'},el('strong',{class:'attention-value',text:value.toLocaleString('vi-VN')}),el('div',{class:'row-main'},el('h3',{text:title}),el('p',{text:description})),el('a',{href,text:'Xử lý','aria-label':'Xử lý '+title.toLocaleLowerCase('vi')})))):empty('Các việc cần chú ý đã được xử lý','Mở ứng dụng hoặc chọn một công việc trong thư viện.',el('a',{href:'#apps',class:'button-link',text:'Mở ứng dụng'})));
  const board=el('div',{class:'overview-grid'});
  const recent=el('section',{},el('div',{class:'section-top'},el('h2',{text:'Dự án gần đây'}),el('a',{href:'#projects',text:'Xem tất cả'})));
  recent.append(data.projects.length?el('div',{class:'surface'},...data.projects.slice(0,4).map(project=>el('article',{class:'list-row'},el('div',{class:'row-main'},button(project.name,()=>showProject(project.id),'project-link'),el('p',{text:project.group})),badge(statusOf(project))))):empty('Đăng ký dự án đầu tiên','Xem trước danh sách workspace tại Dự án.',el('a',{href:'#projects',text:'Đến Dự án'})));
  const todos=el('section',{},el('div',{class:'section-top'},el('h2',{text:'Công việc đang mở'}),el('a',{href:'#productivity?kind=todo',text:'Xem thư viện'})));
  todos.append(data.todos?.length?el('div',{class:'surface'},...data.todos.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},button(item.title,async()=>showProductivity(await api('/api/productivity/'+encodeURIComponent(item.id))),'project-link'),el('p',{text:({todo:'Chưa bắt đầu',in_progress:'Đang làm',done:'Hoàn thành'}[item.status]||'Chưa bắt đầu')+(item.due_date?' · Hạn '+item.due_date:'')}))))):empty('Chưa có công việc đang mở','Tạo ghi chú, công việc hoặc prompt trong thư viện.',el('a',{href:'#productivity',text:'Mở thư viện'})));
  board.append(recent,todos);content.append(board);
  const activity=groupNotifications(data.notifications.items);
  content.append(el('details',{class:'activity-summary'},el('summary',{text:'Hoạt động gần đây · '+counts.unread_notifications+' thông báo chưa đọc'}),el('div',{class:'surface'},...activity.map(({item,count})=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:item.message||item.action}),el('p',{text:time(item.created_at)+(count>1?' · '+count+' cập nhật tương tự':'')})),badge(item.status||item.severity)))),el('a',{href:'#notifications',text:'Xem lịch sử chi tiết'})),el('p',{class:'info-note',text:counts.projects+' dự án · '+counts.running_services+' dịch vụ đang chạy · Quan sát '+time(data.observed_at)}));
}

function groupNotifications(items){
  const grouped=new Map();
  for(const item of items){
    const success=item.status==='succeeded'||(item.severity==='info'&&item.status==='ready');
    const key=success?[item.project_id,item.schedule_id||item.workflow_id||item.recipe_id||item.action||item.message,item.status].join('|'):item.id;
    if(grouped.has(key)){const group=grouped.get(key);group.count++;group.items.push(item);}
    else grouped.set(key,{item,count:1,items:[item]});
  }
  return [...grouped.values()];
}
let notificationFilter={unread:false,severity:'',project_id:'',page:1},notificationLocation='';
async function renderNotifications(content){
  const params=new URLSearchParams(location.hash.split('?')[1]||'');
  if(notificationLocation!==location.hash){notificationLocation=location.hash;notificationFilter.severity=params.get('severity')||'';notificationFilter.page=1;}
  const query=new URLSearchParams({...notificationFilter,page_size:20});const data=await api('/api/notifications/inbox?'+query);
  const unread=el('select',{id:'notification-status'},option('false','Tất cả thông báo'),option('true','Chưa đọc'));unread.value=String(notificationFilter.unread);
  const severity=el('select',{id:'notification-severity'},option('','Mọi mức độ'),option('info','Thông tin'),option('warning','Cảnh báo'),option('error','Lỗi'));severity.value=notificationFilter.severity;
  const project=el('select',{id:'notification-project'},option('','Mọi dự án'),...projects.map(p=>option(p.id,p.name)));project.value=notificationFilter.project_id;
  for(const [input,key] of [[unread,'unread'],[severity,'severity'],[project,'project_id']])input.addEventListener('change',()=>act(()=>{notificationFilter[key]=key==='unread'?input.value==='true':input.value;notificationFilter.page=1;return render();}));
  content.append(el('div',{class:'toolbar'},field('Trạng thái',unread),field('Mức độ',severity),field('Dự án',project),el('span',{class:'result-count',text:data.total+' thông báo · '+data.unread_count+' chưa đọc'})));
  if(!data.items.length)content.append(empty('Không có thông báo phù hợp','Thử đổi bộ lọc hoặc quay lại sau khi có tác vụ mới.'));
  else content.append(el('div',{class:'surface'},...groupNotifications(data.items).map(({item,count,items})=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:item.message||item.action||'Sự kiện vận hành'}),el('p',{text:time(item.created_at)+' · '+(item.read?'Đã đọc':'Chưa đọc')+(count>1?' · '+count+' cập nhật tương tự trên trang này':'' )}),count>1?el('details',{},el('summary',{text:'Xem từng cập nhật'}),...items.map(other=>el('p',{},time(other.created_at)+' · '+(other.read?'Đã đọc':'Chưa đọc'),button(other.read?'Đánh dấu chưa đọc':'Đánh dấu đã đọc',async()=>{await api('/api/notifications/'+encodeURIComponent(other.id)+'/read',{read:!other.read});await render();},'quiet')))):null),el('div',{class:'row-actions'},badge(item.status||item.severity),count===1?button(item.read?'Đánh dấu chưa đọc':'Đánh dấu đã đọc',async()=>{await api('/api/notifications/'+encodeURIComponent(item.id)+'/read',{read:!item.read});await render();},'quiet'):null)))));
  const previous=button('Trang trước',()=>{notificationFilter.page--;return render();}),next=button('Trang sau',()=>{notificationFilter.page++;return render();});previous.disabled=data.page<=1;next.disabled=data.page*data.page_size>=data.total;content.append(el('div',{class:'section-top'},previous,el('span',{text:'Trang '+data.page}),next));
  if(data.limited)content.append(el('p',{class:'info-note',text:'Danh sách giới hạn trong các sự kiện gần nhất được lưu trên máy.'}));
}
const contentKinds={note:'Ghi chú',project_note:'Ghi chú dự án',todo:'Công việc',bookmark:'Bookmark',prompt:'Prompt',snippet:'Đoạn mã'};
let libraryFilter={kind:'',q:'',project_id:''};
const libraryDrafts=new Map();
async function renderProductivity(content){
  const kind=el('select',{id:'library-kind'},option('','Mọi loại'),...Object.entries(contentKinds).map(([key,label])=>option(key,label)));kind.value=libraryFilter.kind;
  const search=el('input',{id:'library-search',type:'search',maxlength:'200',placeholder:'Tìm tiêu đề, nội dung hoặc tag…',value:libraryFilter.q});
  const project=el('select',{id:'library-project'},option('','Mọi dự án'),...projects.map(p=>option(p.id,p.name)));project.value=libraryFilter.project_id;
  content.append(el('form',{class:'toolbar',onsubmit:event=>{event.preventDefault();libraryFilter={kind:kind.value,q:search.value,project_id:project.value};act(render);}},field('Tìm nội dung',search),field('Loại',kind),field('Dự án',project),el('button',{type:'submit',class:'secondary',text:'Tìm'}),button('Tạo nội dung',()=>showProductivity(), 'primary')));
  const items=await api('/api/productivity?'+new URLSearchParams(libraryFilter));
  content.append(items.length?el('div',{class:'surface'},...items.map(item=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:item.title}),el('p',{text:contentKinds[item.kind]+(item.kind==='todo'?(item.done?' · Hoàn thành':' · Chưa hoàn thành'):'')+' · Phiên bản '+item.version}),el('p',{text:(item.tags||[]).join(' · ')||'Chưa có tag'})),button('Mở nội dung',()=>showProductivity(item),'quiet')))):empty('Chưa có nội dung phù hợp','Tạo ghi chú, công việc hoặc lưu nội dung để tìm lại tại đây.'));
}
async function showProductivity(item=null){
  const revision=++renderRevision;
  clearInterval(pollTimer);
  if(item)item=await api('/api/productivity/'+item.id);
  const draftKey=item?.id||'new',draft=libraryDrafts.get(draftKey)||{...item,tags:(item?.tags||[]).join(', ')};
  let expectedVersion=draft.version;
  const kind=el('select',{id:'entry-kind'},...Object.entries(contentKinds).map(([key,label])=>option(key,label)));kind.value=draft.kind||'note';
  const title=el('input',{id:'entry-title',required:'',maxlength:'160',value:draft.title||''}),body=el('textarea',{id:'entry-content',maxlength:'16000',rows:'10'});body.value=draft.content||'';
  const url=el('input',{id:'entry-url',type:'url',maxlength:'2048',value:draft.url||'',placeholder:'https://…'}),tags=el('input',{id:'entry-tags',value:draft.tags,placeholder:'Phân cách bằng dấu phẩy'}),project=el('select',{id:'entry-project'},option('','Không gắn dự án'),...projects.map(p=>option(p.id,p.name)));project.value=draft.project_id||'';
  const favorite=el('input',{id:'entry-favorite',type:'checkbox'});favorite.checked=!!draft.favorite;
  const priority=el('select',{id:'entry-priority'},option('low','Thấp'),option('normal','Bình thường'),option('high','Cao'),option('urgent','Khẩn')),due=el('input',{id:'entry-due',type:'date'}),todoStatus=el('select',{id:'entry-status'},option('todo','Chưa làm'),option('in_progress','Đang làm'),option('done','Hoàn thành'));priority.value=draft.priority||'normal';due.value=draft.due_date||'';todoStatus.value=draft.status||(draft.done?'done':'todo');
  const todoFields=el('div',{class:'form-grid'},field('Ưu tiên công việc',priority),field('Hạn công việc',due),field('Trạng thái công việc',todoStatus)),urlField=field('URL (nếu có)',url),bodyField=field('Nội dung',body);
  const updateFields=()=>{
    todoFields.hidden=kind.value!=='todo';
    urlField.hidden=kind.value==='prompt';
    url.disabled=urlField.hidden;
    $('label',bodyField).textContent=kind.value==='prompt'?'Nội dung prompt':'Nội dung';
  };
  kind.addEventListener('change',updateFields);updateFields();
  const readDraft=()=>({kind:kind.value,title:title.value,content:body.value,url:url.value,tags:tags.value,project_id:project.value||null,favorite:favorite.checked,done:kind.value==='todo'?todoStatus.value==='done':!!item?.done,priority:priority.value,due_date:due.value||null,status:todoStatus.value,version:expectedVersion});
  const save=el('button',{class:'primary',type:'submit',text:'Lưu nội dung'});
  const problem=el('div',{'aria-live':'polite'});
  const form=el('form',{class:'surface form-block entry-form',oninput:()=>libraryDrafts.set(draftKey,readDraft()),onchange:()=>libraryDrafts.set(draftKey,readDraft()),onsubmit:event=>{
    event.preventDefault();
    if(save.disabled)return;
    act(async()=>{
      save.disabled=true;form.inert=true;problem.replaceChildren();
      const submittedDraft=libraryDrafts.get(draftKey);
      try{
        const {version,status,priority,due_date,...input}=readDraft();
        const saved=await api('/api/productivity'+(item?'/'+item.id:''),{...input,tags:input.tags.split(',').map(tag=>tag.trim()).filter(Boolean),...(kind.value==='todo'?{status,priority,due_date}:{}),...(item?{expected_version:version}:{})});
        if(libraryDrafts.get(draftKey)===submittedDraft)libraryDrafts.delete(draftKey);
        if(revision===renderRevision)await showProductivity(saved);
        notice('Đã lưu phiên bản '+saved.version+'.');
      }catch(error){
        problem.replaceChildren(el('p',{class:'error',text:error.message}));
        const latest=item?await api('/api/productivity/'+item.id).catch(()=>null):null;
        if(latest&&latest.version!==expectedVersion){
          problem.append(el('details',{open:''},el('summary',{text:'Bản đang lưu, phiên bản '+latest.version}),el('h3',{text:latest.title}),el('pre',{class:'saved-content',text:latest.content}),button('Giữ bản nháp và dùng phiên bản mới để lưu',()=>{expectedVersion=latest.version;libraryDrafts.set(draftKey,readDraft());problem.replaceChildren(el('p',{text:'Đã giữ bản nháp. Chọn Lưu nội dung nếu muốn áp dụng thay đổi.'}));},'quiet')));
        }
        throw error;
      }finally{save.disabled=false;form.inert=false;}
    });
  }},field('Loại nội dung',kind),field('Tiêu đề',title),bodyField,urlField,field('Dự án',project),field('Tag',tags),todoFields,el('div',{class:'checkbox-row'},el('label',{},favorite,'Yêu thích')),problem,el('div',{class:'toolbar'},save,button('Bỏ bản nháp',()=>{libraryDrafts.delete(draftKey);return showProductivity(item);},'quiet')));
  const panel=el('section',{},button('Về thư viện',render,'quiet'),el('div',{class:'section-top'},el('h2',{text:item?'Chỉnh sửa nội dung':'Tạo nội dung'})),form);
  if(item){const versions=await api('/api/productivity/'+item.id+'/versions');panel.append(el('div',{class:'section-top'},el('h2',{text:'Lịch sử phiên bản'})),el('div',{class:'surface'},...versions.map(v=>el('details',{class:'version-row'},el('summary',{text:'Phiên bản '+v.version+' · '+time(v.updated_at)}),el('h3',{text:v.title}),el('pre',{class:'saved-content',text:v.content||'Không có nội dung.'})))));}
  if(item?.kind==='prompt'){const names=[...new Set([...item.content.matchAll(/\{\{([A-Za-z_][A-Za-z0-9_]{0,31})\}\}/g)].map(m=>m[1]))],inputs=names.map(name=>el('input',{id:'prompt-var-'+name,autocomplete:'off',maxlength:'2000'})),preview=el('pre',{class:'saved-content',role:'status'});panel.append(el('div',{class:'section-top'},el('h2',{text:'Điền biến prompt'})),el('form',{class:'surface form-block entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{const result=await api('/api/productivity/'+item.id+'/render',{variables:Object.fromEntries(names.map((name,i)=>[name,inputs[i].value]))});preview.textContent=result.text;});}},el('p',{text:'Dùng {{ten_bien}} trong nội dung. Giá trị điền chỉ dùng để preview, không được lưu.'}),...names.map((name,i)=>field(name,inputs[i])),el('button',{type:'submit',class:'secondary',text:'Xem prompt đã điền'}),preview));}
  if(item)await renderEntityLinks(panel,{source:'core',type:item.kind,entity_id:item.id});
  if(revision===renderRevision){$('#content').replaceChildren(panel);title.focus();}
}
async function renderAutomation(content){
  const [workflows,runs,scheduleRuns]=await Promise.all([api('/api/workflows'),api('/api/workflow-runs'),api('/api/schedule-runs')]);
  content.append(el('div',{class:'section-top'},el('h2',{text:'Workflow đã lưu'})));
  content.append(workflows.length?el('div',{class:'surface'},...workflows.map(w=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:w.name}),el('p',{text:w.steps.length+' bước'})),button('Chạy workflow',async()=>{await api('/api/workflows/'+w.id+'/run',{});await render();notice('Đã đưa workflow vào hàng chờ.');},'secondary')))):el('p',{class:'reading',text:'Chưa có workflow. Lưu một mẫu để bắt đầu.'}));
  const custom=el('details',{class:'surface form-block'},el('summary',{text:'Tạo workflow tùy chỉnh'}));
  const customForm=el('div');
  await renderWorkflowForm(customForm);
  custom.append(customForm.querySelector('form'));content.append(custom);
  await renderSchedules(content);
  const history=el('section');
  const showRuns=(scheduleHistory,workflowHistory)=>{
    history.replaceChildren(...[['Lượt chạy lịch',scheduleHistory],['Lượt chạy workflow',workflowHistory]].map(([title,items])=>el('details',{class:'surface version-row',...(items.some(r=>['queued','running','cancelling'].includes(r.status))?{open:''}:{})},el('summary',{text:title+' ('+items.length+')'}),...items.slice(0,20).map(r=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:workflows.find(w=>w.id===r.workflow_id)?.name||r.action||'Lượt chạy'}),el('p',{text:time(r.started_at||r.created_at)}),r.error?el('p',{class:'error',text:r.error}):null),badge(r.status),['running','cancelling'].includes(r.status)&&r.workflow_id?button('Yêu cầu hủy workflow',async()=>{await api('/api/workflow-runs/'+r.id+'/cancel',{});await refresh();notice('Đã ghi yêu cầu hủy. Các bước đã hoàn thành được giữ lại.');},'quiet'):null)))));
  };
  const refresh=async()=>{
    const [scheduleHistory,workflowHistory]=await Promise.all([api('/api/schedule-runs'),api('/api/workflow-runs')]);
    if(history.isConnected)showRuns(scheduleHistory,workflowHistory);
  };
  showRuns(scheduleRuns,runs);
  content.append(el('div',{class:'section-top'},el('h2',{text:'Lịch sử tự động hóa'}),button('Làm mới lịch sử',refresh,'quiet')),history);
}
async function renderAutomationTemplates(content){
  const [templates,repos,sources]=await Promise.all([api('/api/workflow-templates'),api('/api/github'),api('/api/education/sources')]);
  const choice=el('select',{id:'workflow-template',required:''},option('','Chọn một mẫu'),...templates.map(item=>option(item.id,item.name))),target=el('select',{id:'workflow-template-target',required:''}),effects=el('p',{role:'status'}),permissions=el('p',{class:'path'}),save=el('button',{type:'submit',class:'primary',text:'Lưu workflow từ mẫu'});
  const parameters=el('div',{class:'entry-form',hidden:''},field('Nguồn đã đăng ký',target),effects,el('details',{},el('summary',{text:'Phạm vi quyền'}),permissions),save);
  function summarize(){
    const item=templates.find(item=>item.id===choice.value);
    if(!item)return;
    effects.textContent=item.status==='READY'?[item.name,target.selectedOptions[0]?.textContent||'Chưa có nguồn phù hợp','Chạy thủ công. Chưa có lịch.',item.side_effects].filter(Boolean).join(' · '):item.reason;
  }
  function update(){
    const item=templates.find(item=>item.id===choice.value);
    parameters.hidden=!item;
    if(!item)return;
    const values={project:projects,radar:repos,education_source:sources,source:sources,core:[{id:'core',name:'Metadata TungOS'}]}[item.target_kind]||[];
    target.replaceChildren(...values.map(value=>option(value.id,value.name||value.metadata?.full_name||value.repo||value.id)));
    save.disabled=item.status!=='READY'||!values.length;
    permissions.textContent=item.permissions.join(', ')+' · '+item.resource;
    summarize();
  }
  choice.addEventListener('change',update);target.addEventListener('change',summarize);
  content.prepend(el('div',{class:'section-top'},el('h2',{text:'Bắt đầu từ mẫu'})),el('form',{class:'surface form-block entry-form',onsubmit:event=>{event.preventDefault();if(save.disabled||parameters.hidden)return;act(async()=>{save.disabled=true;try{await api('/api/workflows/from-template',{template_id:choice.value,target_id:target.value});await render();notice('Đã lưu workflow, chưa thực thi và chưa bật lịch.');}finally{save.disabled=false;}});}},field('Mẫu tác vụ',choice),parameters));
}
let developerTab='projects';
async function renderDeveloper(content){
  const tabs={projects:'Dự án',services:'Dịch vụ',toolkit:'Tiện ích'};
  const panel=el('section',{id:'developer-panel',role:'tabpanel','aria-labelledby':'developer-tab-'+developerTab});
  const tabList=el('div',{class:'toolbar',role:'tablist','aria-label':'Công cụ phát triển'});
  async function select(key){
    if(key===developerTab)return;
    developerTab=key;
    await render();
    if(currentPage==='developer')$('#developer-tab-'+key)?.focus();
  }
  for(const [key,text] of Object.entries(tabs)){
    tabList.append(el('button',{id:'developer-tab-'+key,type:'button',role:'tab',class:key===developerTab?'primary':'secondary','aria-controls':'developer-panel','aria-selected':String(key===developerTab),tabindex:key===developerTab?'0':'-1',text,onclick:()=>act(()=>select(key)),onkeydown:event=>{
      const keys=Object.keys(tabs),index=keys.indexOf(key);
      const target={ArrowRight:keys[(index+1)%keys.length],ArrowLeft:keys[(index+keys.length-1)%keys.length],Home:keys[0],End:keys.at(-1)}[event.key];
      if(target){event.preventDefault();act(()=>select(target));}
    }}));
  }
  content.append(tabList,panel);
  if(developerTab==='toolkit'){renderToolkit(panel);return;}
  if(developerTab==='projects'){
    panel.append(el('div',{class:'section-top'},el('h2',{text:'Git và kiểm tra theo dự án'})),projects.length?el('div',{class:'surface'},...projects.map(p=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:p.name}),el('p',{text:p.git.available?(p.git.branch||'Detached HEAD')+(p.git.dirty?' · Có thay đổi local':' · Git sạch'):'Chưa có dữ liệu Git'})),button('Xem Git và kiểm tra',()=>showProject(p.id),'quiet')))):empty('Chưa có dự án','Quét workspace ở trang Dự án để xem các kiểm tra khả dụng.'));
    return;
  }
  panel.append(el('div',{class:'section-top'},el('h2',{text:'Dịch vụ được TungOS quản lý'}),button('Làm mới',render,'quiet')));
  try{
    const services=await api('/api/services');
    panel.append(services.length?el('div',{class:'surface'},...services.map(s=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:s.recipe_id}),el('p',{class:'path',text:s.project_root}),el('p',{text:'Dịch vụ '+(s.service_status||s.status)+' · '+time(s.created_at)})),el('div',{class:'row-actions'},badge(s.status),['queued','running'].includes(s.status)?button('Dừng',async()=>{await api('/api/services/'+s.id+'/stop',{});await render();},'quiet'):button('Khởi động lại',async()=>{await api('/api/services/'+s.id+'/restart',{});await render();},'secondary'),button('Xem log',()=>showRun(s.id),'quiet'))))):empty('Chưa có dịch vụ được quản lý','Mở tab Dự án để xem các cấu hình chạy đã duyệt.'));
  }catch(failure){panel.append(el('p',{class:'error',role:'alert',text:failure.message}));}
  const ports=el('section',{'aria-live':'polite'});
  panel.append(el('div',{class:'section-top'},el('h2',{text:'Port ứng dụng đã cấu hình'})),button('Kiểm tra port đã đăng ký',async()=>{
    try{
      const value=await api('/api/developer/ports');
      ports.replaceChildren(value.items.length?el('div',{class:'surface form-block'},...value.items.map(item=>el('p',{text:item.host+':'+item.port+' · '+item.state+' · '+time(item.checked_at)}))):el('p',{class:'muted',text:'Chưa có URL ứng dụng được cấu hình.'}));
    }catch(failure){ports.replaceChildren(el('p',{class:'error',text:failure.message}));}
  }),ports);
}

async function renderDeveloperProject(content,project){
  const base='/api/projects/'+project.id,quality=el('section',{'aria-live':'polite'});
  content.append(el('div',{class:'section-top'},el('h2',{text:'Chất lượng và ngữ cảnh dự án'})),button('Đọc kết quả kiểm tra đã có',async()=>{const value=await api(base+'/quality');quality.replaceChildren(el('div',{class:'surface form-block'},el('p',{text:'Chỉ dùng lịch sử runner thực tế; NOT_RUN nghĩa là không có quan sát trong cửa sổ đã lưu.'}),...value.checks.map(check=>el('p',{text:check.kind+': '+check.status+' · '+time(check.checked_at)+(check.run_id?' · '+check.run_id:'')})),el('p',{text:'Coverage: '+value.coverage+' · Vulnerabilities: '+value.vulnerabilities}),el('p',{text:'Tài liệu đã có: '+(value.documentation.files.join(', ')||'Chưa thấy')}),el('p',{text:'Cấu hình kiểm thử: '+(value.test_configuration.paths.join(', ')||'Chưa thấy')})));},'secondary'),quality);
  const purpose=el('select',{id:'context-purpose'},...Object.entries({continue:'Tiếp tục dự án',bug:'Sửa lỗi',feature:'Nâng tính năng',refactor:'Refactor',security:'Rà bảo mật',ui:'Cải thiện UI',testing:'Kiểm thử',release:'Chuẩn bị release'}).map(([key,name])=>option(key,name))),files=el('textarea',{id:'context-files',rows:'4',maxlength:'20000'}),acceptance=el('textarea',{id:'context-acceptance',rows:'3',maxlength:'12000'}),preview=el('section',{'aria-live':'polite'});files.value='README.md';
  content.append(el('details',{class:'surface form-block'},el('summary',{text:'Context pack dành cho Codex'}),el('form',{class:'entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{const body={purpose:purpose.value,files:files.value.split('\n').map(s=>s.trim()).filter(Boolean),acceptance:acceptance.value},result=await api(base+'/context-preview',body);preview.replaceChildren(el('p',{text:result.files.length+' file · '+bytes(result.total_bytes)+' · Chưa export. File riêng tư, link và output bị chặn.'}),el('ul',{},...result.files.map(file=>el('li',{class:'path',text:file.path+' · '+bytes(file.bytes)+(file.redacted?' · Có nội dung được che':'')}))),button('Tạo Markdown theo preview',async()=>{const exported=await api(base+'/context-export',{...body,manifest:result.files}),text=el('textarea',{id:'context-result',rows:'12',readonly:'','aria-label':'Markdown context pack'});text.value=exported.markdown;preview.append(text,el('div',{class:'toolbar'},button('Tải Markdown',()=>downloadText(exported.markdown,'codex-context.md','text/markdown')),button('Copy prompt',()=>navigator.clipboard.writeText(exported.markdown))));},'primary'));});}},el('p',{text:'Chọn đường dẫn tương đối, mỗi dòng một file. Tự kèm AGENTS.md liên quan; tối đa 40 file chọn / 1 MiB. Rà nội dung trước khi chia sẻ. Không cần AI key.'}),field('Mục đích',purpose),field('File đã chọn',files),field('Tiêu chí nghiệm thu',acceptance),el('button',{type:'submit',class:'secondary',text:'Xem trước danh sách file'})),preview));
  const docs=await api(base+'/api-documents'),path=el('input',{id:'openapi-file',required:'',maxlength:'500',placeholder:'docs/openapi.json'}),documentResults=el('section',{'aria-live':'polite'});
  content.append(el('details',{class:'surface form-block'},el('summary',{text:'API Explorer / OpenAPI local'}),el('form',{class:'entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{await api(base+'/api-documents',{path:path.value});await showProject(project.id);notice('Đã đăng ký tài liệu local; chưa gọi endpoint ứng dụng.');});}},field('File JSON tương đối trong dự án',path),el('button',{type:'submit',class:'secondary',text:'Đăng ký tài liệu'})),...docs.map(doc=>el('section',{},el('h3',{text:doc.path}),el('p',{text:doc.endpoints.length+' endpoint · '+time(doc.registered_at)}),...doc.endpoints.map(endpoint=>el('div',{class:'list-row'},el('p',{class:'row-main path',text:endpoint.method+' '+endpoint.path+' · '+endpoint.authentication+' · '+endpoint.summary}),endpoint.safe_probe?button('Kiểm tra GET readiness',async()=>{const checked=await api(base+'/api-documents/'+doc.id+'/probe',{path:endpoint.path});documentResults.replaceChildren(el('p',{class:'info-note',text:checked.method+' '+checked.path+' → HTTP '+checked.http_status+' · '+time(checked.checked_at)}));},'quiet'):null)),el('details',{},el('summary',{text:'Schema đã đăng ký'}),el('pre',{class:'saved-content',text:JSON.stringify(doc.schemas,null,2)})),button('Xem JSON gốc đã đăng ký',async()=>{const value=await api(base+'/api-documents/'+doc.id);documentResults.replaceChildren(el('pre',{class:'surface form-block saved-content',text:value.text}));},'quiet'))),documentResults));
}
async function renderWorkflowForm(content){
  const repositories=await api('/api/github'),name=el('input',{id:'workflow-name',required:'',maxlength:'120',placeholder:'Ví dụ: Kiểm tra đầu ngày'});
  const steps=el('div',{class:'stacked'}),rows=[];
  const addStep=()=>{if(rows.length>=5)return;const index=rows.length+1,action=el('select',{id:'workflow-action-'+index},option('health','Kiểm tra URL'),option('github_refresh','Cập nhật GitHub')),target=el('select',{id:'workflow-target-'+index,required:''});const update=()=>target.replaceChildren(...(action.value==='health'?projects.filter(p=>p.app_url).map(p=>option(p.id,p.name)):repositories.map(r=>option(r.id,r.full_name||r.id))));action.addEventListener('change',update);update();rows.push({action,target});steps.append(el('div',{class:'form-grid'},field('Bước '+index,action),field('Đích đã đăng ký',target)));};addStep();
  const add=button('Thêm bước',()=>{addStep();add.disabled=rows.length>=5;},'quiet');
  content.append(el('div',{class:'section-top'},el('h2',{text:'Tạo workflow'})),el('form',{class:'surface form-block entry-form',onsubmit:event=>{event.preventDefault();act(async()=>{await api('/api/workflows',{name:name.value,steps:rows.map(r=>({action:r.action.value,target_id:r.target.value}))});await render();notice('Đã lưu workflow. Chọn Chạy workflow để thực hiện.');});}},field('Tên workflow',name),el('p',{class:'muted small',text:'Chạy tuần tự từ 1 đến 5 bước đã duyệt. Dừng khi có bước thất bại.'}),steps,add,el('button',{type:'submit',class:'primary',text:'Lưu workflow'})));
}
let educationTab='overview',educationVersion='',educationOffset=0,educationFilter={exam:'',section:'',status:'',errors:false,error_code:''},educationNavigation=null,educationReturn=null,educationHash='';
const educationSelection=new Map(),educationDrafts=new Map();
let educationExportOffset=0;
const educationStates={NEEDS_REVIEW:'Chờ duyệt',BLOCKED_RIGHTS:'Chưa đủ quyền sử dụng',QUARANTINED:'Cần sửa lỗi',APPROVED:'Đã duyệt',REJECTED:'Đã từ chối',SUPERSEDED:'Đã thay thế',PARSED:'Đã đọc',DISCOVERED:'Chưa đưa vào hàng chờ',FAILED:'Đọc nguồn thất bại',SOURCE_VERSION_CONFLICT:'Nguồn đã có phiên bản mới',VERIFIED_OPEN:'Đã xác minh giấy phép mở',DECLARED_IN_SOURCE:'Theo khai báo của nguồn',NONCOMMERCIAL:'Chỉ dùng phi thương mại',UNKNOWN:'Chưa xác định'};
const educationState=value=>educationStates[value]||value;
const educationPrompt=q=>q.prompt||q.promptZh||q.text||q.question;
const educationDisplay=value=>typeof value==='object'&&value!==null?Object.values(value).map(educationDisplay).join(Array.isArray(value)?' · ':' / '):String(value??'');
const educationParams=()=>new URLSearchParams({...educationFilter,...(educationVersion?{version_id:educationVersion}:{})});
const educationDiagnostics=value=>el('details',{},el('summary',{text:'Chi tiết kỹ thuật'}),el('pre',{class:'saved-content',text:typeof value==='string'?value:JSON.stringify(value,null,2)}));
function educationError(error){
  if(/WinError|ENOENT|No such file|SOURCE_MISSING|PATH_NOT_FOUND/i.test(error))return 'Không tìm thấy hoặc không đọc được tệp nguồn. Kiểm tra tệp trong workspace rồi thử lại.';
  const [code]=error.split(':',1),messages={
    BLOCKED_RIGHTS:'Nguồn cần bằng chứng quyền sử dụng phù hợp.',
    MISSING_PROMPT_OR_ANSWERS:'Bổ sung lời dẫn và danh sách đáp án.',
    MISSING_ANSWERS:'Bổ sung đáp án cho câu này.',
    ANSWER_NOT_IN_OPTIONS:'Đáp án phải khớp một lựa chọn trong câu hỏi.',
    MISSING_PASSAGE:'Bổ sung đoạn đọc cho câu này.',
    UNSUPPORTED_ENGLISHFLOW_TYPE:'Kiểm tra loại câu được EnglishFlow hỗ trợ.',
    UNSUPPORTED_TARGET_MAPPING_RETAINED:'Nguồn chưa có quy tắc xuất cho ứng dụng này.',
    MISSING_OR_OVERSIZE_MEDIA:'Tệp đính kèm bị thiếu hoặc vượt kích thước cho phép. Kiểm tra tệp trong ứng dụng nguồn.',
    MEDIA_CHECKSUM_MISMATCH:'Tệp đính kèm đã thay đổi. Kiểm tra lại phiên bản nguồn.',
    MEDIA_REMOTE_OR_UNSAFE_NOT_FETCHED:'Tệp đính kèm chưa có đường dẫn local phù hợp.',
    QUESTION_ID_IMMUTABLE:'Giữ nguyên ID câu hỏi khi lưu phiên bản mới.',
    SOURCE_OR_ITEM_SUPERSEDED:'Nguồn hoặc câu hỏi đã có phiên bản mới. Mở phiên bản hiện hành để kiểm tra lại.',
    DUPLICATE_EXPORT_QUESTION:'Có nhiều phiên bản của cùng một câu trong lựa chọn. Chọn phiên bản hiện hành.'
  };
  return messages[code]||error.replace(/^[A-Z0-9_]+:\s*/, '');
}
function educationExportResult(result,items){
  if(!result.blocked)return el('div',{class:'entry-form'},el('p',{text:'Gói đủ điều kiện xuất. Chưa lưu gói.'}),educationDiagnostics(result));
  return el('div',{class:'entry-form',role:'status'},el('p',{class:'error',text:result.reason?educationError(result.reason):'Một số câu chưa đủ điều kiện xuất.'}),el('ul',{class:'bullet-list'},...(result.items||[]).map(issue=>{
    const item=items.get(issue.id),reason=(issue.errors||[]).map(educationError).join(' · '),ineligible=issue.status==='APPROVED'?'Câu này thuộc ứng dụng đích khác.':educationState(issue.status);
    return el('li',{},button(item?.external_id||'Mở câu cần xử lý',()=>showEducationItem(issue.id),'quiet'),el('p',{text:ineligible+(reason?' · '+reason:'')}));
  })),educationDiagnostics(result));
}
async function renderEducation(content){
  educationNavigation=null;
  if(educationHash!==location.hash){
    educationHash=location.hash;
    const params=new URLSearchParams(educationHash.split('?')[1]),tab=params.get('tab'),status=params.get('status');
    if(['overview','sources','queue','export'].includes(tab))educationTab=tab;
    if(tab==='queue'&&['NEEDS_REVIEW','BLOCKED_RIGHTS'].includes(status)){
      educationFilter={exam:'',section:'',status,errors:false,error_code:''};educationVersion='';educationOffset=0;
    }
    if(tab==='queue'&&(params.has('item')||params.has('status')||params.has('offset'))){
      educationFilter={exam:params.get('exam')||'',section:params.get('section')||'',status:status||'',errors:params.get('errors')==='true',error_code:params.get('error_code')||''};
      educationVersion=params.get('version_id')||'';educationOffset=Math.max(0,Number(params.get('offset'))||0);
    }
  }
  const routeParams=new URLSearchParams(location.hash.split('?')[1]);
  if(routeParams.has('item')){await showEducationItem(routeParams.get('item'),Number(routeParams.get('panel'))||0);return;}
  const activate=async tab=>{educationTab=tab;await render();$('#education-tab-'+tab)?.focus();};
  const tabs=el('nav',{class:'education-tabs toolbar','aria-label':'Mục học liệu'},...[['overview','Tổng quan'],['sources','Nguồn'],['queue','Hàng chờ duyệt'],['export','Xuất & lịch sử']].map(([tab,title])=>el('button',{id:'education-tab-'+tab,type:'button',class:tab===educationTab?'primary':'secondary','aria-pressed':String(tab===educationTab),text:title,onclick:()=>act(()=>activate(tab))})));
  content.append(tabs);
  if(educationTab==='sources'){await renderEducationSources(content);return;}

  if(educationTab==='overview'){
    const [queue,sources]=await Promise.all([api('/api/education/queue?limit=1'),api('/api/education/sources')]);
    content.append(el('h2',{text:'Việc cần xử lý'}),el('p',{class:'reading',text:`${queue.limited?'Ít nhất ':''}${queue.total.toLocaleString('vi-VN')} câu trong staging · ${sources.length} nguồn đã đăng ký`}));
    content.append(el('div',{class:'surface'},...['NEEDS_REVIEW','BLOCKED_RIGHTS'].map(status=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:educationState(status)}),el('p',{text:`${queue.counts[status]||0} câu${queue.limited?' trong phạm vi thống kê':''}`})),button('Xem trong hàng chờ',()=>{educationVersion='';educationFilter={exam:'',section:'',status,errors:false,error_code:''};educationOffset=0;return activate('queue');},'secondary')))));
    content.append(el('div',{class:'toolbar section-top'},button('Mở hàng chờ duyệt',()=>activate('queue'),'primary'),button('Xem nguồn học liệu',()=>activate('sources'))));
    return;
  }

  let exportGeneration=0;
  const downloadSheet=async()=>{
    sheetButton.disabled=true;
    try{const sheet=await api('/api/education/review-sheet',{item_ids:[...educationSelection.keys()]});if(sheetButton.isConnected)downloadText(JSON.stringify(sheet,null,2),'tungos-review-sheet.json','application/json');}
    finally{sheetButton.disabled=!educationSelection.size;}
  };
  const downloadExport=async saved=>{const payload=await api('/api/education/exports/'+saved.id);downloadText(JSON.stringify(payload,null,2),'englishflow-pack-'+saved.id.slice(0,12)+'.json','application/json');};
  const selection=el('p',{class:'muted',role:'status'}),exportPreview=el('section',{'aria-live':'polite'}),sheetButton=button('Tải phiếu các câu đã chọn',downloadSheet);
  const exportButton=button('Xem trước gói đã chọn',async()=>{
    const generation=++exportGeneration;
    exportButton.disabled=true;
    const items=new Map(educationSelection),item_ids=[...items.keys()],target='englishflow';
    exportPreview.replaceChildren(el('p',{text:'Đang xem trước gói…'}));
    try{
      const result=await api('/api/education/export',{target,item_ids,dry_run:true});
      if(generation!==exportGeneration||!exportPreview.isConnected||item_ids.length!==educationSelection.size||item_ids.some(id=>!educationSelection.has(id)))return;
      exportPreview.replaceChildren(educationExportResult(result,items));
      if(!result.blocked){const save=button('Lưu và tải gói đã duyệt',async()=>{
        if(generation!==exportGeneration||save.disabled)return;
        if(item_ids.length!==educationSelection.size||item_ids.some(id=>!educationSelection.has(id)))throw new Error('Danh sách câu đã đổi. Hãy xem trước lại.');
        save.disabled=true;
        try{
        const saved=await api('/api/education/export',{target,item_ids,dry_run:false,expected_preview_hash:result.hash});
        if(generation!==exportGeneration||!exportPreview.isConnected)return;
        if(saved.blocked){exportPreview.replaceChildren(educationExportResult(saved,items));return;}
        await downloadExport(saved);
        await render();
        notice('Mở EnglishFlow → Gói học liệu trên thiết bị → xem trước, nhập và kích hoạt.');
        }finally{save.disabled=false;}
      },'primary');exportPreview.append(save);}
    }catch(error){if(generation===exportGeneration&&exportPreview.isConnected)exportPreview.replaceChildren(el('p',{class:'error',text:educationError(error.message)}));}
    finally{if(generation===exportGeneration)exportButton.disabled=!educationSelection.size;}
  });
  const clearSelection=button('Bỏ chọn tất cả',()=>{educationSelection.clear();return render();},'quiet');
  const updateSelection=()=>{
    ++exportGeneration;
    selection.textContent=`${educationSelection.size} câu đã chọn`;
    for(const control of [sheetButton,exportButton,clearSelection])control.disabled=!educationSelection.size;
    exportPreview.replaceChildren();
  };
  updateSelection();
  const actions=el('div',{class:'toolbar education-selection'},selection,sheetButton,exportButton,clearSelection);

  if(educationTab==='export'){
    const reviewFile=el('input',{id:'review-sheet-file',type:'file',accept:'.json,application/json'}),sheetPreview=el('section',{'aria-live':'polite'});
    content.append(el('div',{class:'section-top'},el('h2',{text:'Gói học liệu EnglishFlow'})),el('p',{class:'reading',text:'Chọn đủ câu đã duyệt của từng đề để xem trước gói.'}),actions,exportPreview,
      el('div',{class:'section-top'},el('h2',{text:'Phiếu kiểm duyệt'})),el('div',{class:'surface form-block entry-form'},el('p',{text:'Phiếu gắn với phiên bản câu hỏi. Hãy xem trước và xác nhận kết quả trước khi lưu. Tệp nhập tối đa 60 KiB.'}),field('Nhập phiếu đã kiểm duyệt',reviewFile),sheetPreview));
    reviewFile.addEventListener('change',async()=>{
      const selected=reviewFile.files[0];sheetPreview.replaceChildren();if(!selected)return;
      try{
        if(selected.size>60000)throw new Error('Phiếu vượt 60 KiB. Chia nhỏ nhóm câu để nhập.');
        let sheet;
        try{sheet=JSON.parse(await selected.text());}catch{throw new Error('Tệp phiếu chưa đúng định dạng JSON. Kiểm tra nội dung rồi chọn lại tệp.');}
        const result=await api('/api/education/review-sheet/import',{sheet,dry_run:true});
        if(reviewFile.files[0]!==selected)return;
        sheetPreview.append(el('p',{class:result.blocked?'error':'',text:result.blocked?'Phiếu bị chặn. Xem lỗi trước khi nhập lại.':`${result.items.length} quyết định hợp lệ, chưa lưu.`}),educationDiagnostics(result.errors.length?result.errors:result.items));
        if(!result.blocked){const save=button('Lưu các quyết định theo preview',async()=>{
          if(save.disabled||reviewFile.files[0]!==selected)return;
          save.disabled=true;reviewFile.disabled=true;
          try{await api('/api/education/review-sheet/import',{sheet,dry_run:false,expected_preview_hash:result.preview_hash});if(sheetPreview.isConnected){await render();notice('Đã lưu kết quả kiểm duyệt theo đúng phiên bản.');}}
          finally{save.disabled=false;reviewFile.disabled=false;}
        },'primary');sheetPreview.append(save);}
      }catch(error){if(reviewFile.files[0]===selected)sheetPreview.append(el('p',{class:'error',role:'alert',text:educationError(error.message)}));}
    });
    const history=await api('/api/education/exports?'+new URLSearchParams({limit:20,offset:educationExportOffset}));
    content.append(el('div',{class:'section-top'},el('h2',{text:'Lịch sử gói đã xuất'})),el('p',{class:'field-note',text:'Lịch sử được lưu trên máy. Quyền và phiên bản hiện hành được kiểm tra lại khi tải gói.'}),history.items.length?el('div',{class:'surface'},...history.items.map(saved=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{text:({englishflow:'EnglishFlow','luyen-hsk':'HSK'}[saved.target]||saved.target)+' · '+time(saved.created_at)}),el('details',{},el('summary',{text:'Chi tiết gói'}),el('p',{class:'path',text:saved.id}),el('p',{class:'path',text:saved.hash}))),button('Tải lại gói',()=>downloadExport(saved))))):el('p',{class:'reading',text:'Chưa có gói đã xuất. Chọn các câu đủ điều kiện ở hàng chờ để xem trước.'}),button('Về hàng chờ duyệt',()=>activate('queue'),'quiet'));
    if(history.total>20){
      const previous=button('Gói trước',()=>{educationExportOffset-=20;return render();}),next=button('Gói sau',()=>{educationExportOffset+=20;return render();});
      previous.disabled=!educationExportOffset;next.disabled=educationExportOffset+20>=history.total;
      content.append(el('div',{class:'toolbar'},previous,el('span',{text:history.total+' gói'}),next));
    }
    return;
  }

  const params=educationParams();params.set('limit','30');params.set('offset',educationOffset);
  const [sources,queue,globalQueue]=await Promise.all([api('/api/education/sources'),api('/api/education/queue?'+params),educationVersion?api('/api/education/queue?limit=1'):null]);
  if(educationOffset===queue.offset&&educationOffset>0&&educationOffset>=queue.total){
    educationOffset=Math.max(0,Math.ceil(queue.total/30)-1)*30;
    content.replaceChildren();await renderEducation(content);return;
  }
  const totals=globalQueue||queue;
  const options=(id,all,entries,value)=>{
    const control=el('select',{id:'education-'+id},option('',all),...entries.map(([key,label])=>option(key,label)));
    if(value&&!entries.some(([key])=>key===value))control.append(option(value,educationState(value)));
    control.value=value;return control;
  };
  const version=options('version','Mọi phiên bản',sources.map(s=>[s.version_id,s.name+' · '+s.version_id.slice(0,8)]),educationVersion);
  const exam=options('exam','Mọi đề',Object.entries(queue.exams),educationFilter.exam),section=options('section','Mọi phần',Object.entries(queue.sections),educationFilter.section),status=options('status','Mọi trạng thái',Object.keys(queue.counts).map(value=>[value,educationState(value)]),educationFilter.status);
  const errorCode=options('error-code','Mọi loại lỗi',Object.keys(queue.error_codes||{}).map(code=>[code,code]),educationFilter.error_code),errors=el('input',{id:'education-errors',type:'checkbox'});
  errors.checked=educationFilter.errors;
  const update=async event=>{educationVersion=version.value;educationFilter={exam:exam.value,section:section.value,status:status.value,errors:errors.checked,error_code:errorCode.value};educationOffset=0;await render();document.getElementById(event.target.id)?.focus();};
  for(const input of [version,exam,section,status,errors,errorCode])input.addEventListener('change',event=>act(()=>update(event)));
  content.append(el('div',{class:'toolbar','aria-label':'Lọc nhanh'},...['NEEDS_REVIEW','BLOCKED_RIGHTS'].map(key=>el('button',{id:'education-quick-'+key,type:'button',class:educationFilter.status===key?'primary':'secondary','aria-pressed':String(educationFilter.status===key),text:`${educationState(key)} · ${totals.counts[key]||0}`,onclick:event=>act(async()=>{educationFilter.status=educationFilter.status===key?'':key;educationOffset=0;await render();document.getElementById(event.target.id)?.focus();})}))),
    el('div',{class:'toolbar education-filters'},field('Phiên bản nguồn',version),field('Đề',exam),field('Phần',section),field('Trạng thái',status),field('Loại lỗi kiểm tra',errorCode),el('label',{class:'search-source'},errors,'Chỉ câu có lỗi kiểm tra')),
    el('p',{class:'reading',text:`${queue.total.toLocaleString('vi-VN')} câu phù hợp${queue.limited?' trong phạm vi thống kê':''} · ${totals.limited?'Ít nhất ':''}${Object.values(totals.counts).reduce((a,b)=>a+b,0).toLocaleString('vi-VN')} câu trong staging`}),actions,exportPreview);
  const {items}=queue,passages=new Set();
  const pagination=()=>{
    const go=offset=>{educationOffset=offset;return render();},prev=button('Trang trước',()=>go(educationOffset-30)),next=button('Trang sau',()=>go(educationOffset+30));
    prev.disabled=educationOffset===0;next.disabled=educationOffset+items.length>=queue.total;
    return el('div',{class:'toolbar education-pagination'},prev,el('span',{text:`Trang ${educationOffset/30+1} / ${Math.max(1,Math.ceil(queue.total/30))}`}),next);
  };
  content.append(pagination(),items.length?el('div',{class:'surface'},...items.map(item=>{
    const {exam,section,language,question,passage,type}=item.payload,prompt=educationDisplay(educationPrompt(question)),passageText=educationDisplay(passage),selected=el('input',{type:'checkbox','aria-label':'Chọn '+item.external_id});
    const hasNewPassage=passageText&&!passages.has(passageText);if(hasNewPassage)passages.add(passageText);
    selected.checked=educationSelection.has(item.id);
    selected.addEventListener('change',()=>{if(selected.checked)educationSelection.set(item.id,item);else educationSelection.delete(item.id);updateSelection();});
    return el('article',{class:'list-row education-question-row'},selected,el('div',{class:'row-main'},el('h3',{text:prompt.length>180?prompt.slice(0,177)+'…':prompt||'Câu chưa có lời dẫn'}),el('p',{text:[exam?.title||exam?.id||language,section?.title||section?.id,type].filter(Boolean).join(' · ')}),el('p',{text:educationState(item.status)+(item.errors.length?' · '+item.errors.length+' vấn đề kiểm tra':'')+' · '+item.external_id}),hasNewPassage?el('details',{class:'education-passage'},el('summary',{text:'Đoạn đọc chung'}),el('p',{class:'saved-content',text:passageText})):null),el('button',{type:'button',id:'education-open-'+item.id,class:'quiet',text:'Xem và duyệt','aria-label':'Xem và duyệt '+item.external_id,onclick:()=>act(()=>showEducationItem(item.id))}));
  })):empty('Không tìm thấy câu phù hợp','Thử đổi bộ lọc hoặc xem các nguồn đã đăng ký.',button('Xem nguồn',()=>activate('sources'))),items.length>10?pagination():null);
}
async function showEducationItem(id,selectedPanel=0){
  if(currentPage!=='education'||!id)return;
  if(!educationNavigation)educationReturn={scroll:window.scrollY,focus:document.activeElement.id};
  const revision=++renderRevision,base='/api/education/items/'+encodeURIComponent(id);
  const context=await api(base+'/review-context?'+educationParams()),{item}=context;
  if(revision!==renderRevision)return;
  const routeParams=educationParams();routeParams.set('tab','queue');routeParams.set('offset',educationOffset);routeParams.set('item',id);routeParams.set('panel',selectedPanel);
  const previousItem=new URLSearchParams(location.hash.split('?')[1]).get('item');
  if(previousItem!==id){
    const method=previousItem?'replaceState':'pushState';
    if(!previousItem){
      const queueParams=educationParams();queueParams.set('tab','queue');queueParams.set('offset',educationOffset);
      history.replaceState(history.state,'','#education?'+queueParams);
    }
    history[method]({...history.state,educationReview:true},'','#education?'+routeParams);
    educationHash=location.hash;
  }
  educationNavigation={previous:context.previous_id,next:context.next_id};
  const q=item.payload.question,readonly=context.current_revision===false||item.status==='SUPERSEDED';
  const prompt=educationDisplay(educationPrompt(q));
  const heading=el('h2',{id:'education-review-title',tabindex:'-1',text:prompt.length>80?'Duyệt câu hỏi':prompt||item.external_id});
  const previous=button('Câu trước',()=>showEducationItem(context.previous_id)),next=button('Câu sau',()=>showEducationItem(context.next_id));
  previous.disabled=!context.previous_id;next.disabled=!context.next_id;
  previous.title='Alt+←';next.title='Alt+→';
  const goBack=async()=>{
    if(history.state?.educationReview){history.back();return;}
    const params=educationParams();params.set('tab','queue');
    history.replaceState(null,'','#education?'+params);educationHash=location.hash;await render();
  };
  const preview=el('section',{class:'surface form-block entry-form','aria-labelledby':'education-reading-title'},el('h3',{id:'education-reading-title',text:'Nội dung chuẩn hoá'}));
  for(const [label,value] of [['Câu hỏi',prompt],['Đề / phần',[item.payload.exam?.title,item.payload.section?.title].filter(Boolean)],['Đoạn đọc',item.payload.passage],['Hướng dẫn',q.instruction],['Các lựa chọn',q.options||q.choices],['Đáp án',q.acceptedAnswers??q.answer??q.correctAnswer??q.answerKey??q.correctOptionId],['Giải thích',q.explanation||q.explanationVi]]){
    const text=educationDisplay(value);if(!text)continue;
    preview.append(el('div',{},el('h3',{text:label}),Array.isArray(value)&&label==='Các lựa chọn'?el('ul',{},...value.map(choice=>el('li',{text:educationDisplay(choice)}))):el('p',{class:'saved-content',text})));
  }
  for(const [kind,label,src] of [['audio','Nghe audio local',item.payload.section?.audio||q.audio||q.audioUrl],['image','Xem hình local',q.image||q.imageUrl]]){
    if(!src)continue;
    const media=el('div',{'aria-live':'polite'});
    preview.append(el('div',{},button(label,async()=>{
      const url=base+'/media?kind='+kind,response=await fetch(url,{credentials:'same-origin'});
      if(!response.ok){media.replaceChildren(el('p',{class:'error',text:'Không phát được tệp local. Kiểm tra tham chiếu trong ứng dụng nguồn.'}));return;}
      media.replaceChildren(kind==='audio'?el('audio',{controls:'',src:url,preload:'metadata','aria-label':'Audio của câu hỏi'}):el('img',{src:url,alt:'Hình trong câu hỏi '+item.external_id}));
    },'quiet'),media));
  }
  const {rights,reviews,revisions}=context,sourceName=rights.name||item.payload.source?.name||item.source_id;
  const sourceFacts={'Tên nguồn':sourceName,'Giấy phép':rights.license,'Quyền sử dụng':educationState(rights.rightsStatus),'Dùng thương mại':rights.commercialAllowed===true?'Nguồn khai báo cho phép':'Chưa được phép'};
  const facts=entries=>el('dl',{class:'detail-facts'},...Object.entries(entries).flatMap(([label,value])=>[el('dt',{text:label}),el('dd',{class:'saved-content',text:String(value??'Chưa có')})]));
  const sourcePanel=el('section',{class:'surface form-block entry-form','aria-labelledby':'education-source-title'},el('h3',{id:'education-source-title',text:'Nguồn và quyền sử dụng'}),facts(sourceFacts));
  for(const [label,value] of [['Tham chiếu nguồn',rights.source_ref],['Bằng chứng quyền',rights.evidence]])if(value){
    sourcePanel.append(/^https?:\/\//i.test(value)?link(label,value):el('div',{},el('strong',{text:label}),el('p',{class:'path',text:value}),button('Sao chép đường dẫn',()=>navigator.clipboard.writeText(value),'quiet')));
  }
  const sourcePath=rights.path||rights.source_ref,app=projects.find(project=>project.app_url&&sourcePath?.split(/[\\/]/)[0]===project.name);
  if(app)sourcePanel.append(link('Mở ứng dụng nguồn',app.app_url));
  if(item.status==='BLOCKED_RIGHTS')sourcePanel.append(el('p',{class:'error',text:'Cần bổ sung bằng chứng quyền phù hợp trước khi nguồn có thể được dùng.'}));
  sourcePanel.append(el('details',{},el('summary',{text:'ID, phiên bản và hash'}),facts({'ID nguồn':item.source_id,'Phiên bản':item.version_id,'Hash':item.hash}),button('Sao chép thông tin phiên bản',()=>navigator.clipboard.writeText([item.source_id,item.version_id,item.hash].join('\n')),'quiet')),
    el('details',{},el('summary',{text:`Lịch sử duyệt (${reviews.length}) và phiên bản (${revisions.length})`}),...reviews.map(review=>el('article',{class:'version-row'},el('strong',{text:educationState(review.decision)+' · '+review.reviewer}),el('p',{class:'muted',text:time(review.created_at)}),el('p',{class:'saved-content',text:review.note}))),...revisions.map(linked=>el('div',{},button('Mở phiên bản '+(linked.new_id===id?'trước':'mới'),()=>showEducationItem(linked.new_id===id?linked.old_id:linked.new_id),'quiet'))),educationDiagnostics({payload:item.payload,reviews,revisions})));

  const draftKey=id+':'+item.hash,initial={reviewer:'',note:'',decision:'REJECTED',answer:false,rights:false};
  const retained=educationDrafts.get(draftKey)||{},reviewer=el('input',{id:'education-reviewer',required:'',minlength:'2',maxlength:'100'}),note=el('textarea',{id:'education-note',required:'',minlength:'10',maxlength:'2000',rows:'4'}),decision=el('select',{id:'education-decision'},option('REJECTED','Từ chối'),option('APPROVED','Phê duyệt')),answer=el('input',{id:'education-answer',type:'checkbox'}),rightsCheck=el('input',{id:'education-rights',type:'checkbox'});
  const controls={reviewer,note,decision,answer,rights:rightsCheck},draftStatus=el('p',{class:'muted',role:'status'}),reviewError=el('p',{class:'error',role:'alert',hidden:''});
  for(const [key,control] of Object.entries(controls)){
    if(control.type==='checkbox')control.checked=retained[key]??initial[key];else control.value=retained[key]??initial[key];
  }
  const currentDraft=()=>({reviewer:reviewer.value,note:note.value,decision:decision.value,answer:answer.checked,rights:rightsCheck.checked});
  const updateDraft=()=>{
    const current=currentDraft(),dirty=Object.keys(initial).some(key=>initial[key]!==current[key]),record={...educationDrafts.get(draftKey),...current};
    if(dirty||record.json!==undefined)educationDrafts.set(draftKey,record);else educationDrafts.delete(draftKey);
    draftStatus.textContent=dirty?'Có quyết định chưa lưu':'Chưa nhập quyết định mới';
  };
  const inlineErrors={};
  function reviewField(key,label){
    const control=controls[key],problem=el('p',{id:control.id+'-error',class:'error',hidden:''});
    control.setAttribute('aria-describedby',problem.id);inlineErrors[key]=problem;
    const group=control.type==='checkbox'?el('div',{class:'checkbox-row'},el('label',{},control,label)):field(label,control);
    return el('div',{},group,problem);
  }
  function setProblem(key,text=''){
    const problem=inlineErrors[key];problem.hidden=!text;problem.textContent=text;
    if(text)controls[key].setAttribute('aria-invalid','true');else controls[key].removeAttribute('aria-invalid');
  }
  const structuralErrors=item.errors.filter(issue=>!issue.startsWith('BLOCKED_RIGHTS'));
  const structure=el('div',{},el('h3',{text:'Kiểm tra cấu trúc'}),el('p',{class:structuralErrors.length?'error':'muted',text:structuralErrors.length?`${structuralErrors.length} vấn đề cần kiểm tra`:'Không phát hiện lỗi cấu trúc.'}),structuralErrors.length?el('ul',{class:'bullet-list'},...structuralErrors.map(issue=>el('li',{text:educationError(issue)}))):null,structuralErrors.length?educationDiagnostics(structuralErrors):null);
  const checkError=el('p',{class:'error',role:'alert',hidden:''}),duplicateResult=el('div',{'aria-live':'polite'});
  const checkActions=el('div',{class:'toolbar education-actions'},!readonly?button('Kiểm tra cấu trúc',async()=>{
    try{const checked=await api(base+'/validate',{});if(details.isConnected){await showEducationItem(id,2);if(checked.errors.length)notice('Có vấn đề trong kiểm tra cấu trúc.');}}catch(error){checkError.textContent=educationError(error.message);checkError.hidden=false;}
  }):null,button('Kiểm tra trùng lặp',async()=>{const result=await api(base+'/duplicates');duplicateResult.replaceChildren(educationDiagnostics(result));}));
  const save=el('button',{type:'submit',class:context.next_id?'secondary':'primary',text:'Lưu quyết định'}),saveNext=el('button',{type:'submit',class:'primary',text:'Lưu và câu tiếp'});
  const reviewFields=el('div',{class:'entry-form'},reviewField('reviewer','Người duyệt'),reviewField('note','Nhận xét và căn cứ'),reviewField('decision','Quyết định'),structure,checkActions,checkError,duplicateResult,reviewField('answer','Đã xác minh đáp án'),reviewField('rights','Đã xác minh quyền sử dụng'),reviewError,draftStatus,el('div',{class:'toolbar education-actions'},context.next_id?saveNext:null,save));
  const reviewPanel=el('section',{class:'surface form-block education-review-form','aria-labelledby':'education-review-form-title'},el('h3',{id:'education-review-form-title',text:'Phiếu duyệt'}),readonly?el('p',{class:'info-note',text:'Phiên bản này đã được thay thế. Mở phiên bản hiện hành từ lịch sử để sửa hoặc duyệt.'}):el('form',{novalidate:'',onsubmit:async event=>{
    event.preventDefault();if(save.disabled)return;
    for(const key of Object.keys(controls))setProblem(key);
    reviewError.hidden=true;
    const draft=currentDraft(),approve=draft.decision==='APPROVED',issues={};
    if(draft.reviewer.trim().length<2)issues.reviewer='Nhập tên người duyệt từ 2 ký tự.';
    if(draft.note.trim().length<10)issues.note='Ghi căn cứ duyệt từ 10 ký tự.';
    if(approve&&structuralErrors.length)issues.decision='Xử lý các vấn đề cấu trúc bên dưới trước khi phê duyệt.';
    if(approve&&!draft.answer)issues.answer='Xác minh đáp án trước khi phê duyệt.';
    if(approve&&(!draft.rights||item.status==='BLOCKED_RIGHTS'))issues.rights=item.status==='BLOCKED_RIGHTS'?'Nguồn chưa đủ quyền. Xem bằng chứng trong mục Nguồn & quyền.':'Xác minh quyền sử dụng trước khi phê duyệt.';
    if(Object.keys(issues).length){for(const [key,text] of Object.entries(issues))setProblem(key,text);controls[Object.keys(issues)[0]].focus();return;}
    const advancing=event.submitter===saveNext;
    const submittedDraft=educationDrafts.get(draftKey);
    for(const control of [...Object.values(controls),save,saveNext])control.disabled=true;
    draftStatus.textContent='Đang lưu quyết định…';
    try{
      await api(base+'/review',{expected_hash:item.hash,reviewer:draft.reviewer,note:draft.note,decision:draft.decision,answer_verified:draft.answer,rights_verified:draft.rights});
    }catch(error){
      for(const control of [...Object.values(controls),save,saveNext])control.disabled=false;
      updateDraft();reviewError.textContent=educationError(error.message);reviewError.hidden=false;return;
    }
    const current=educationDrafts.get(draftKey);
    if(current===submittedDraft){if(current?.json!==undefined)educationDrafts.set(draftKey,{json:current.json});else educationDrafts.delete(draftKey);}
    if(!details.isConnected||revision!==renderRevision)return;
    draftStatus.textContent='Đã lưu quyết định.';
    try{await showEducationItem(advancing?context.next_id:id,advancing?0:2);notice('Đã lưu quyết định duyệt.');}catch(error){reviewError.textContent='Đã lưu quyết định. Tải nội dung chưa thành công. '+educationError(error.message);reviewError.hidden=false;}
  }},reviewFields));
  for(const [key,control] of Object.entries(controls))control.addEventListener('input',()=>{updateDraft();setProblem(key);if(key==='decision')for(const field of ['answer','rights'])setProblem(field);});
  updateDraft();

  if(!readonly){
    const exportPreview=el('div',{'aria-live':'polite'});
    sourcePanel.append(button('Xem trước gói của câu này',async()=>{
      const result=await api('/api/education/export',{target:item.payload.target,item_ids:[id],dry_run:true});
      exportPreview.replaceChildren(educationExportResult(result,new Map([[id,item]])));
    }),exportPreview);
    const json=el('textarea',{id:'education-question',maxlength:'32000'}),revisionError=el('p',{class:'error',role:'alert',hidden:''}),normalFields=el('div',{class:'entry-form'});
    json.value=retained.json??JSON.stringify(q,null,2);
    const syncDraft=()=>{educationDrafts.set(draftKey,{...educationDrafts.get(draftKey),json:json.value});revisionError.hidden=true;};
    const fields=[['Lời dẫn',['prompt','promptZh','text','question']],['Giải thích',['explanation','explanationVi']],['Đáp án',['answer','correctAnswer','answerKey','correctOptionId']]].flatMap(([label,keys])=>{
      const key=keys.find(name=>typeof q[name]==='string');if(!key)return [];
      const input=el('textarea',{id:'education-edit-'+key,rows:'3','aria-describedby':'education-revision-error'});
      input.value=q[key];input.addEventListener('input',()=>{
        const value=JSON.parse(json.value);value[key]=input.value;json.value=JSON.stringify(value,null,2);syncDraft();
      });return [{label,key,input}];
    });
    const syncFields=()=>{
      try{const value=JSON.parse(json.value);if(!value||typeof value!=='object'||Array.isArray(value))throw new Error();for(const {key,input} of fields){input.disabled=typeof value[key]!=='string';input.value=typeof value[key]==='string'?value[key]:'';}}
      catch{for(const {input} of fields)input.disabled=true;}
    };
    syncFields();normalFields.append(...fields.map(({label,input})=>field(label,input)));
    json.setAttribute('aria-describedby','education-revision-error');revisionError.id='education-revision-error';
    json.addEventListener('input',()=>{syncDraft();syncFields();});
    const advanced=el('details',{},el('summary',{text:'Dữ liệu JSON nâng cao'}),field('Câu hỏi chuẩn hoá (giữ nguyên ID)',json)),revisionSave=el('button',{type:'submit',class:'secondary',text:'Lưu phiên bản mới'});
    advanced.open=!fields.length||fields.every(({input})=>input.disabled);
    const edit=el('details',{},el('summary',{text:'Chỉnh sửa câu hỏi'}),el('form',{class:'entry-form',onsubmit:async event=>{
      event.preventDefault();if(revisionSave.disabled)return;
      let question;
      try{question=JSON.parse(json.value);if(!question||typeof question!=='object'||Array.isArray(question))throw new Error();}catch{revisionError.textContent='JSON của câu hỏi chưa hợp lệ. Sửa dữ liệu rồi thử lại.';revisionError.hidden=false;advanced.open=true;json.focus();return;}
      const form=event.currentTarget;revisionSave.disabled=true;form.inert=true;
      try{
        const revised=await api(base+'/edit',{expected_hash:item.hash,question});
        const record=educationDrafts.get(draftKey);if(record?.json===JSON.stringify(question,null,2)||record?.json===json.value){delete record.json;if(!Object.keys(record).length)educationDrafts.delete(draftKey);}
        if(details.isConnected&&revision===renderRevision){await showEducationItem(revised.id);notice(revised.id===id?'Nội dung trùng với phiên bản hiện tại.':'Đã tạo phiên bản mới. Cần duyệt lại nội dung đã sửa.');}
      }catch(error){revisionError.textContent=educationError(error.message);revisionError.hidden=false;}finally{revisionSave.disabled=false;form.inert=false;}
    }},normalFields,advanced,revisionError,revisionSave));
    edit.open=retained.json!==undefined;
    preview.append(edit);
  }

  const panels=[preview,sourcePanel,reviewPanel],mobileTabs=el('div',{class:'toolbar education-review-tabs','aria-label':'Các phần của phiếu duyệt'});
  const activate=index=>{
    panels.forEach((panel,i)=>panel.toggleAttribute('data-mobile-hidden',i!==index));
    [...mobileTabs.children].forEach((tab,i)=>{tab.setAttribute('aria-pressed',String(i===index));tab.className=i===index?'primary':'secondary';});
    const params=new URLSearchParams(location.hash.split('?')[1]);params.set('panel',index);
    history.replaceState(history.state,'','#education?'+params);educationHash=location.hash;
  };
  mobileTabs.append(...['Nội dung','Nguồn & quyền','Duyệt'].map((text,index)=>el('button',{type:'button',text,onclick:()=>activate(index)})));
  activate(selectedPanel);
  const statusTone={APPROVED:'ready',REJECTED:'failed',NEEDS_REVIEW:'queued',BLOCKED_RIGHTS:'degraded',QUARANTINED:'failed'};
  const openReview=!readonly?button('Mở phiếu duyệt',()=>{activate(2);reviewer.focus();},'primary'):null;
  const details=el('section',{class:'education-review-page'},button('Về học liệu',goBack,'quiet'),el('div',{class:'detail-heading'},heading,el('span',{class:'badge '+(statusTone[item.status]||''),text:educationState(item.status)})),el('p',{class:'muted',text:`${item.external_id} · ${context.queue_total} câu trong bộ lọc`}),el('div',{class:'toolbar education-actions'},openReview,previous,next),mobileTabs,el('div',{class:'education-review'},el('div',{class:'education-review-body'},preview,sourcePanel),reviewPanel));
  $('#content').replaceChildren(details);
  window.scrollTo(0,0);heading.focus({preventScroll:true});
}
document.addEventListener('keydown',event=>{if(currentPage!=='education'||!educationNavigation||!event.altKey||event.ctrlKey||event.metaKey||event.target.closest('input,textarea,select,[contenteditable=true]'))return;const id=event.key==='ArrowLeft'?educationNavigation.previous:event.key==='ArrowRight'?educationNavigation.next:null;if(id){event.preventDefault();act(()=>showEducationItem(id));}});
let githubSearch={q:'',language:'',topic:'',license:''},githubSearchOpen=false,githubSearchResult=null;
async function renderGithub(content){
  const repositories=await renderGithubTracked(content);
  await renderRepositoryResearch(content);
  const query=el('input',{id:'explorer-query',type:'search',required:'',maxlength:'200',value:githubSearch.q,placeholder:'Tìm repository trên GitHub…'});
  const language=el('input',{id:'explorer-language',maxlength:'40',value:githubSearch.language,placeholder:'Ví dụ: Python'});
  const topic=el('input',{id:'explorer-topic',maxlength:'50',value:githubSearch.topic});
  const license=el('input',{id:'explorer-license',maxlength:'50',value:githubSearch.license,placeholder:'Ví dụ: mit'});
  const results=el('section',{'aria-live':'polite'}),search=el('button',{type:'submit',class:'primary',text:'Tìm repository'});
  for(const [key,input] of Object.entries({q:query,language,topic,license}))input.addEventListener('input',()=>{githubSearch[key]=input.value;});
  function showResults(){
    if(!githubSearchResult)return;
    const {data,searchText}=githubSearchResult;
    const failed=data.status!=='ready';
    results.replaceChildren(el('p',{class:failed?'error':'muted',text:'Kết quả cho “'+searchText+'” · '+(data.total_count??data.items.length)+' repo · '+time(data.cache?.checked_at)+(data.cache?.cached?' · Dữ liệu lưu đệm':'')+(data.incomplete_results?' · Có thể chưa đầy đủ':'')}));
    if(failed)results.append(el('p',{class:'error',text:data.cache?.error||labels[data.status]||data.status}));
    if(!data.items.length){
      if(!failed)results.append(el('p',{class:'muted',text:'Không có kết quả. Thử từ khóa hoặc bộ lọc khác.'}));
      return;
    }
    results.append(el('div',{class:'surface'},...data.items.map(repo=>el('article',{class:'list-row'},el('div',{class:'row-main'},el('h3',{},link(repo.full_name,repo.url)),el('p',{text:repo.description||'Chưa có mô tả.'}),el('p',{text:(repo.language||'Chưa rõ ngôn ngữ')+' · '+repo.stars+' sao · '+(typeof repo.license==='string'?repo.license:repo.license?.spdx_id||repo.license?.name||'Chưa rõ giấy phép')})),button('Theo dõi repository',async()=>{await api('/api/github',{url:repo.url});if(currentPage==='github'){await render();notice('Đã lưu repository vào danh sách theo dõi.');}},'secondary')))));
  }
  const discovery=el('details',{class:'surface form-block'},el('summary',{text:'Khám phá repository'}),el('form',{class:'inline-form',onsubmit:async event=>{
    event.preventDefault();search.disabled=true;
    const params={...githubSearch};
    results.replaceChildren(el('p',{role:'status',text:'Đang tìm trên GitHub…'}));
    try{
      const data=await api('/api/github/search?'+new URLSearchParams(params));
      githubSearchResult={data,searchText:params.q};showResults();
    }catch(failure){results.replaceChildren(el('p',{class:'error',role:'alert',text:failure.message}));}
    finally{search.disabled=false;}
  }},field('Từ khóa',query),field('Ngôn ngữ',language),field('Topic',topic),field('Giấy phép',license),search),results);
  discovery.open=githubSearchOpen;
  discovery.addEventListener('toggle',()=>{if(discovery.isConnected)githubSearchOpen=discovery.open;});
  showResults();
  content.append(discovery);
  if(repositories.length){
    const selected=el('select',{id:'analyze-repository'},...repositories.map(repo=>option(repo.id,repo.metadata?.full_name||repo.full_name||repo.owner+'/'+repo.repo)));
    const analysis=el('section',{'aria-live':'polite'});
    content.append(el('details',{class:'surface form-block'},el('summary',{text:'Đọc bằng chứng repository'}),el('div',{class:'inline-form'},field('Repository',selected),button('Đọc metadata và README',async()=>{
      analysis.replaceChildren(el('p',{role:'status',text:'Đang đọc metadata và README…'}));
      try{
        const data=await api('/api/github/'+encodeURIComponent(selected.value)+'/analyze',{});
        const {status,stack_evidence,dependency_evidence,activity,license,security,setup,workspace_matches,use_case,scope}=data;
        analysis.replaceChildren(el('p',{text:'Metadata '+(status==='ready'?'đã đọc':labels[status]||status||'chưa có dữ liệu')+' · '+time(data.cache?.metadata?.checked_at||activity?.metadata_checked_at)}),el('details',{},el('summary',{text:'Chi tiết kỹ thuật'}),el('pre',{class:'saved-content',text:JSON.stringify({status,stack_evidence,dependency_evidence,activity,license,security,setup,workspace_matches,use_case,scope},null,2)})),el('details',{},el('summary',{text:'README (văn bản thuần)'}),el('pre',{class:'saved-content',text:data.readme?.text||'Không có README khả dụng.'})));
      }catch(failure){analysis.replaceChildren(el('p',{class:'error',role:'alert',text:failure.message}));}
    })),analysis));
  }
}

const githubResearchDrafts=new Map(),githubResearchSelected=new Set();
let githubResearchQuery='',githubResearchOpen=null;
async function renderRepositoryResearch(content){
  const repos=await api('/api/research/repositories');
  const query=el('input',{id:'research-filter',type:'search',maxlength:'200',value:githubResearchQuery,placeholder:'Lọc tên, collection hoặc tag…'}),list=el('div'),output=el('section',{'aria-live':'polite'}),editor=el('section');
  const labels={equivalent_exists:'Đã có công cụ tương đương',improve_existing:'Cải tiến công cụ hiện tại',integrate:'Có thể tích hợp',reference_only:'Chỉ tham khảo',needs_review:'Cần kiểm tra thêm',not_suitable:'Không phù hợp'};
  const fields={notes:'Ghi chú',recommendation:'Khuyến nghị dựa trên bằng chứng',evidence:'Lý do và bằng chứng',purpose:'Mục đích',classification:'Trường hợp sử dụng',project_id:'Dự án liên quan',collections:'Collection (phân cách dấu phẩy)',tags:'Tag (phân cách dấu phẩy)',favorite:'Yêu thích',watchlist:'Đánh dấu watchlist',risks:'Rủi ro',plan:'Kế hoạch tích hợp',tests:'Kiểm thử cần làm'};
  function formValues(saved){
    return Object.fromEntries(Object.keys(fields).map(key=>{
      const value=saved[key];
      return [key,Array.isArray(value)?value.join(', '):value??({recommendation:'needs_review',favorite:false,watchlist:false}[key]??'')];
    }));
  }
  function edit(repo,focus=true){
    githubResearchOpen=repo.id;
    const draft=githubResearchDrafts.get(repo.id)||{base:repo.research,values:formValues(repo.research)};
    githubResearchDrafts.set(repo.id,draft);
    const heading=el('h3',{tabindex:'-1',text:'Nghiên cứu '+repo.repo}),group=el('fieldset',{class:'entry-form research-fieldset'});
    const error=el('p',{class:'error',role:'alert',hidden:''}),recovery=el('section'),inputs={};
    for(const [key,label] of Object.entries(fields)){
      let input;
      const attrs={id:'research-'+(key==='project_id'?'project':key==='watchlist'?'watch':key),autocomplete:'off'};
      if(key==='recommendation')input=el('select',attrs,...Object.entries(labels).map(([code,name])=>option(code,name)));
      else if(key==='project_id')input=el('select',attrs,option('','Chưa liên kết dự án'),...projects.map(project=>option(project.id,project.name)),draft.values.project_id&&!projects.some(project=>project.id===draft.values.project_id)?option(draft.values.project_id,'Dự án đã lưu không còn trong danh mục'):null);
      else if(['favorite','watchlist'].includes(key))input=el('input',{...attrs,type:'checkbox'});
      else if(['collections','tags','classification'].includes(key))input=el('input',{...attrs,maxlength:key==='classification'?'4000':'1620'});
      else input=el('textarea',{...attrs,rows:key==='notes'?'4':'2',maxlength:['notes','evidence','plan'].includes(key)?'12000':'4000'});
      if(input.type==='checkbox')input.checked=draft.values[key];else input.value=draft.values[key];
      input.addEventListener('input',()=>{
        draft.values[key]=input.type==='checkbox'?input.checked:input.value;
        if(draft.conflict)showConflict();
        else error.hidden=true;
      });
      inputs[key]=input;
    }
    const save=el('button',{class:'primary',type:'submit',text:'Lưu nghiên cứu'});
    const close=button('Đóng editor',()=>{
      githubResearchOpen=null;editor.replaceChildren();$('#github-research-'+repo.id)?.focus();
    },'quiet');
    function showConflict(){
      save.disabled=!!draft.conflict||!!draft.saving;
      recovery.replaceChildren();
      if(!draft.conflict)return;
      error.textContent='Nghiên cứu đã thay đổi ở nơi khác. Bản nháp của bạn vẫn còn.';error.hidden=false;
      if(!draft.latest){recovery.append(button('Tải phiên bản hiện tại',loadCurrent,'secondary'));return;}
      const latest=formValues(draft.latest),base=formValues(draft.base);
      const different=Object.keys(fields).filter(key=>latest[key]!==draft.values[key]);
      function display(key,value){
        if(key==='recommendation')return labels[value]||value;
        if(key==='project_id')return projects.find(project=>project.id===value)?.name||value||'Chưa liên kết dự án';
        if(typeof value==='boolean')return value?'Có':'Không';
        return value||'Trống';
      }
      const useCurrent=button('Dùng bản hiện tại',()=>{
        if(!window.confirm('Bỏ bản nháp của bạn và dùng phiên bản hiện tại?'))return;
        githubResearchDrafts.delete(repo.id);edit({...repo,research:draft.latest});
      },'secondary');
      const keepChanges=button('Giữ thay đổi của tôi',()=>{
        for(const key of Object.keys(fields))if(draft.values[key]===base[key])draft.values[key]=latest[key];
        draft.base=draft.latest;draft.conflict=false;delete draft.latest;
        edit(repo);
      },'secondary');
      recovery.append(el('h3',{text:'Đối chiếu với phiên bản hiện tại'}),el('p',{class:'muted',text:'Phiên bản '+draft.latest.revision+' · '+time(draft.latest.updated_at)}),
        different.length?el('dl',{class:'repo-conflict-fields'},...different.flatMap(key=>[
          el('dt',{text:fields[key]}),
          el('dd',{class:'saved-content',text:'Hiện tại — '+display(key,latest[key])}),
          el('dd',{class:'saved-content',text:'Bản nháp — '+display(key,draft.values[key])})
        ])):el('p',{text:'Hai phiên bản có cùng nội dung.'}),
        el('p',{class:'muted',text:'Giữ thay đổi sẽ đưa các trường bạn đã sửa vào phiên bản hiện tại. Bấm Lưu nghiên cứu để xác nhận.'}),
        el('div',{class:'toolbar'},keepChanges,useCurrent));
    }
    async function loadCurrent(){
      recovery.replaceChildren(el('p',{role:'status',text:'Đang tải phiên bản hiện tại…'}));
      try{
        const latest=(await api('/api/research/repositories')).find(item=>item.id===repo.id);
        if(!latest)throw new Error('Repository không còn trong danh sách theo dõi.');
        draft.latest=latest.research;
        showConflict();
      }catch(failure){
        showConflict();
        recovery.prepend(el('p',{class:'error',role:'alert',text:failure.message}));
      }
    }
    const form=el('form',{class:'entry-form',onsubmit:async event=>{
      event.preventDefault();if(draft.conflict||draft.saving||group.disabled)return;
      const body={...draft.values,revision:draft.base.revision,project_id:draft.values.project_id||null};
      for(const key of ['collections','tags'])body[key]=body[key].split(',').map(value=>value.trim()).filter(Boolean);
      draft.saving=true;group.disabled=true;save.disabled=true;error.hidden=true;
      try{
        await api('/api/research/repositories/'+encodeURIComponent(repo.id),body);
        if(githubResearchDrafts.get(repo.id)===draft)githubResearchDrafts.delete(repo.id);
        if(currentPage==='github'&&githubResearchOpen===repo.id){githubResearchOpen=null;await render();$('#github-research-'+repo.id)?.focus();notice('Đã lưu nghiên cứu.');}
      }catch(failure){
        if(failure.status===409||failure.message.startsWith('Research đã đổi')){
          draft.conflict=true;delete draft.latest;showConflict();await loadCurrent();
        }else{error.textContent=failure.message;error.hidden=false;}
      }finally{draft.saving=false;group.disabled=false;save.disabled=!!draft.conflict;if(currentPage==='github'&&githubResearchOpen===repo.id&&!form.isConnected)edit(repo,false);}
    }},group,error,recovery,el('div',{class:'toolbar'},save,close));
    function showField(key){return field(fields[key],inputs[key]);}
    group.append(...['notes','recommendation','evidence'].map(showField),
      el('details',{},el('summary',{text:'Phạm vi và phân loại'}),el('div',{class:'entry-form'},...['purpose','classification','project_id','collections','tags'].map(showField),el('div',{class:'checkbox-row'},...['favorite','watchlist'].map(key=>el('label',{},inputs[key],fields[key]))))),
      el('details',{},el('summary',{text:'Rủi ro và kế hoạch'}),el('div',{class:'entry-form'},...['risks','plan','tests'].map(showField))));
    editor.replaceChildren(el('div',{class:'surface form-block'},heading,form));
    group.disabled=!!draft.saving;
    showConflict();
    if(focus)heading.focus();
  }
  const comparisonStatus=el('p',{class:'muted small',role:'status'});
  async function compareRepos(){
    const ids=[...githubResearchSelected];
    output.replaceChildren(el('p',{role:'status',text:'Đang đọc dữ liệu so sánh đã lưu…'}));
    try{
      const value=await api('/api/research/compare',{ids});
      if(ids.join()!==[...githubResearchSelected].join())return;
      const headings=['Repository','Stars / forks','Ngôn ngữ / giấy phép','Quan sát metadata','Dự án cùng origin','Khuyến nghị'];
      const unknown='Chưa có';
      const rows=value.items.map(item=>({
        url:item.url,name:item.metadata.full_name||repos.find(repo=>repo.id===item.id)?.repo||item.url,
        facts:[
          (item.metadata.stars??unknown)+' / '+(item.metadata.forks??unknown),
          (item.metadata.language||unknown)+' / '+(typeof item.metadata.license==='string'?item.metadata.license:item.metadata.license?.spdx_id||unknown),
          time(item.metadata_timestamp)+' · '+(item.metadata_status==='ready'?'Đã tải':windowLabel(item.metadata_status)),
          item.local_matches.map(project=>project.name).join(', ')||'Chưa khớp origin',
          labels[item.reuse.recommendation]+' · '+item.reuse.evidence
        ]
      }));
      function windowLabel(status){return {not_checked:'Chưa tải',error:'Lỗi API',rate_limited:'Giới hạn API',UNAVAILABLE:'Chưa có dữ liệu'}[status]||status;}
      output.replaceChildren(el('p',{class:'muted',text:'So sánh dựa trên metadata đã lưu. Số sao chỉ phản ánh mức độ quan tâm.'}),
        el('div',{class:'surface table-scroll repo-comparison-table',role:'region',tabindex:'0','aria-label':'Bảng so sánh repository'},el('table',{},el('thead',{},el('tr',{},...headings.map(text=>el('th',{scope:'col',text})))),el('tbody',{},...rows.map(row=>el('tr',{},el('th',{scope:'row'},link(row.name,row.url)),...row.facts.map(text=>el('td',{text}))))))),
        el('div',{class:'repo-comparison-cards stacked'},...rows.map(row=>el('article',{class:'surface form-block'},el('h3',{},link(row.name,row.url)),el('dl',{},...row.facts.flatMap((text,index)=>[el('dt',{text:headings[index+1]}),el('dd',{text})]))))));
    }catch(failure){output.replaceChildren(el('p',{class:'error',role:'alert',text:failure.message}));}
  }
  const compare=button('So sánh các repo đã chọn',compareRepos,'primary');
  const exportResearch=button('Xuất research Markdown',async()=>{
    try{
      const value=await api('/api/research/export',{ids:[...githubResearchSelected]});
      downloadText(value.markdown,'repository-research.md','text/markdown');
    }catch(failure){output.replaceChildren(el('p',{class:'error',role:'alert',text:failure.message}));}
  });
  function updateSelection(){
    const count=githubResearchSelected.size;
    comparisonStatus.textContent=count+' / 6 repo đã chọn';
    compare.disabled=exportResearch.disabled=count===0;
    for(const check of list.querySelectorAll('input[type=checkbox]'))check.disabled=count>=6&&!check.checked;
  }
  function update(){
    const needle=query.value.trim().toLocaleLowerCase('vi');
    const items=repos.filter(repo=>[repo.repo,...repo.research.collections,...repo.research.tags].join(' ').toLocaleLowerCase('vi').includes(needle));
    list.replaceChildren(items.length?el('div',{class:'surface'},...items.map(repo=>{
      const check=el('input',{type:'checkbox','aria-label':'So sánh '+repo.repo});
      check.checked=githubResearchSelected.has(repo.id);
      check.addEventListener('change',()=>{
        if(check.checked)githubResearchSelected.add(repo.id);else githubResearchSelected.delete(repo.id);
        output.replaceChildren();updateSelection();
      });
      const open=button('Ghi chú / khuyến nghị',()=>edit(repo),'quiet');open.id='github-research-'+repo.id;
      return el('article',{class:'list-row'},el('div',{class:'row-main'},el('label',{class:'search-source'},check,repo.repo),el('p',{text:[...repo.research.collections,...repo.research.tags].join(', ')||'Chưa có collection/tag'}),el('p',{text:repo.research.notes||'Chưa có ghi chú.'})),open);
    })):el('p',{class:'muted',text:repos.length?'Không có repo khớp bộ lọc.':'Thêm repository theo dõi để lưu nghiên cứu và so sánh.'}));
    updateSelection();
  }
  for(const id of githubResearchSelected)if(!repos.some(repo=>repo.id===id))githubResearchSelected.delete(id);
  query.addEventListener('input',()=>{githubResearchQuery=query.value;update();});update();
  content.append(el('div',{class:'section-top'},el('h2',{text:'Thư viện nghiên cứu repository'})));
  if(!repos.length){content.append(list);return;}
  content.append(editor,el('div',{class:'toolbar'},field('Lọc nghiên cứu đã lưu',query),comparisonStatus,compare,exportResearch),list,output);
  const openRepo=repos.find(repo=>repo.id===githubResearchOpen);
  if(openRepo)edit(openRepo,false);
}
