/* Binh Minh: TV slideshow. This page only reads approved snapshots. */
(() => {
  'use strict';
  const SLIDES = [
    {id:'overview', name:'TỔNG QUAN TOÀN XÃ', page:'overview', icon:'⌂'},
    {id:'party', name:'CÔNG TÁC XÂY DỰNG ĐẢNG', page:'xd_dang', icon:'★'},
    {id:'economy', name:'KINH TẾ – NGÂN SÁCH', page:'kinh_te', icon:'₫'},
    {id:'social', name:'VĂN HÓA – XÃ HỘI VÀ DÂN CƯ', page:'van_hoa', icon:'♥'},
    {id:'security', name:'QUỐC PHÒNG – AN NINH', page:'quoc_phong', icon:'◈'},
    {id:'weekly', name:'TIẾN ĐỘ BÁO CÁO 52 TUẦN', page:'weekly', icon:'▦'},
    {id:'calendar',name:'LỊCH CÔNG TÁC HÔM NAY',page:'calendar',icon:'▣'},
    {id:'tasks32',name:'NHIỆM VỤ CẦN ĐÔN ĐỐC',page:'tasks32',icon:'✓'},
    {id:'alerts', name:'CẢNH BÁO VÀ NỘI DUNG CẦN QUAN TÂM', page:'alerts', icon:'!'}
  ];
  const DEFAULT = {enabled:true, interval:30, loop:true, showClock:true, showPeriod:true, slides:SLIDES.map(s=>s.id)};
  const byId = id => document.getElementById(id);
  const titleFor = id => SLIDES.find(s=>s.id===id)?.name || 'TỔNG QUAN';
  let config = {...DEFAULT, slides:[...DEFAULT.slides]}, adminRole=false, csrfToken='';
  let currentIndex=0, paused=false, deadline=0, timeLeft=30000, editor=null, editorOrder=[];
  const $esc = str => String(str??'').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const configSame=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const safeConfig=(candidate)=>{
    if(!candidate || typeof candidate!=='object') return {...DEFAULT,slides:[...DEFAULT.slides]};
    let slides=Array.isArray(candidate.slides)?candidate.slides.filter(x=>SLIDES.some(s=>s.id===x)):[];
    slides=[...new Set(slides)];if(!slides.length)slides=['overview'];
    return {enabled:candidate.enabled===true, interval:[15,30,45,60,90,120].includes(candidate.interval)?candidate.interval:30,
      loop:candidate.loop===true,showClock:candidate.showClock===true,showPeriod:candidate.showPeriod===true,slides};
  };

  const originalNav = nav;
  nav = function(id){
    if(id==='calendar'){
      originalNav('overview');page='calendar';renderCalendarSlide();
    } else if(id==='tasks32'){
      originalNav('overview');page='tasks32';renderTasksSlide();
    } else if(id==='alerts'){
      originalNav('overview');
      page='alerts';
      renderAlertSlide();
    } else originalNav(id);
  };
  let calendarGeneration=0;
  async function renderCalendarSlide(){
    const gen=++calendarGeneration,screen=byId('screen');
    screen.innerHTML='<section class="panel"><h3>LỊCH CÔNG TÁC HÔM NAY</h3><p>Đang tải lịch đã công bố...</p></section>';
    const day=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Ho_Chi_Minh'}).format(new Date());
    try{
      const r=await fetch('/api/v3/calendar?start='+day+'&end='+day+'&tv=true',{cache:'no-store'});
      if(!r.ok)throw Error('Không tải được lịch');
      const d=await r.json();if(page!=='calendar'||gen!==calendarGeneration)return;
      const blocks=[['BUỔI SÁNG',d.rows.filter(e=>e.start<'12:00')],['BUỔI CHIỀU / TỐI',d.rows.filter(e=>e.start>='12:00')]];
      screen.innerHTML='<h2 style="text-align:center">LỊCH CÔNG TÁC · '+$esc(day.split('-').reverse().join('/'))+'</h2>'+blocks.map(([label,rows])=>'<section class="panel"><h3>'+$esc(label)+'</h3>'+(rows.length?rows.map(e=>'<div style="padding:12px;border-left:5px solid #e0aa44;margin:8px 0"><strong style="font-size:clamp(22px,3vw,48px);color:#e0aa44">'+$esc(e.start)+' – '+$esc(e.end)+'</strong><h2>'+$esc(e.title)+'</h2><p>Chủ trì: '+$esc(e.host)+' · Địa điểm: '+$esc(e.place)+'</p></div>').join(''):'<p>Chưa bố trí lịch</p>')+'</section>').join('');
    }catch(e){if(page==='calendar'&&gen===calendarGeneration)screen.innerHTML='<section class="panel"><p>Không tải được lịch công tác. Kiểm tra kết nối.</p></section>';}
  }
  let taskGeneration=0;
  async function renderTasksSlide(){
    const gen=++taskGeneration,screen=byId('screen');
    screen.innerHTML='<section class="panel"><h3>NHIỆM VỤ CẦN ĐÔN ĐỐC</h3><p>Đang tải...</p></section>';
    const day=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Ho_Chi_Minh'}).format(new Date());
    try{
      const r=await fetch('/api/v32/tasks?start='+day.slice(0,4)+'-01-01&end='+day,{cache:'no-store'});
      if(!r.ok)throw Error('Không tải được nhiệm vụ');
      const d=await r.json();if(page!=='tasks32'||gen!==taskGeneration)return;
      const statuses=['Quá hạn','Đến hạn','Sắp đến hạn'];
      const rows=d.rows.filter(p=>statuses.includes(p.status)).sort((a,b)=>statuses.indexOf(a.status)-statuses.indexOf(b.status)||(a.extended||a.due).localeCompare(b.extended||b.due));
      const counts=statuses.map(k=>'<div><small>'+$esc(k)+'</small><b>'+rows.filter(p=>p.status===k).length+'</b></div>').join('');
      screen.innerHTML='<div class="present-kpis">'+counts+'</div><section class="panel"><h3>NHIỆM VỤ CẦN ĐÔN ĐỐC</h3>'+(rows.length?'<div class="table-wrap"><table class="table"><thead><tr><th>Cơ quan</th><th>Mã nhiệm vụ</th><th>Hạn</th><th>Tình trạng</th></tr></thead><tbody>'+rows.slice(0,12).map(p=>'<tr><td>'+$esc(p.agency_name)+'</td><td>'+$esc(p.code)+'</td><td>'+$esc(p.extended||p.due)+'</td><td>'+$esc(p.status)+'</td></tr>').join('')+'</tbody></table></div>':'<p>Không có nhiệm vụ cần đôn đốc trong phạm vi tài khoản.</p>')+'<p>Hiển thị tối đa 12 nhiệm vụ; nội dung chi tiết xem tại phân hệ được phân quyền.</p></section>';
    }catch(e){if(page==='tasks32'&&gen===taskGeneration)screen.innerHTML='<section class="panel"><p>Không tải được nhiệm vụ. Kiểm tra kết nối.</p></section>';}
  }
  function renderAlertSlide(){
    const rows=list().filter(x=>x && (x.status==='red'||x.status==='yellow'));
    const pending=rows.filter(x=>x.status==='red');
    const attention=rows.filter(x=>x.status==='yellow');
    const measured=list().filter(x=>x&&x.status!=='none').length;
    const rendered=rows.slice(0,18).map(x=>`<tr><td>${$esc(x.id)}</td><td>${$esc(x.name)}</td><td>${$esc(x.agency)}</td><td>${$esc(fmt(x.actual,1))}</td><td>${$esc(fmt(x.target,1))}</td><td><span class="chip ${x.status==='red'?'redchip':'yellowchip'}">${x.status==='red'?'Cần rà soát':'Theo dõi'}</span></td></tr>`).join('');
    byId('screen').innerHTML=`<div class="present-alert-intro">Cảnh báo mang tính <b>gợi ý theo ngưỡng theo dõi</b>; chưa phải kết luận hoàn thành hay chậm tiến độ. Chỉ số chưa có dữ liệu đã duyệt không được coi là bằng 0.</div>
       <div class="present-kpis"><div><small>Chỉ tiêu có dữ liệu để đánh giá</small><b>${measured}</b></div><div><small>Chỉ tiêu cần rà soát</small><b>${pending.length}</b></div><div><small>Chỉ tiêu theo dõi thêm</small><b>${attention.length}</b></div></div>
       <section class="panel"><h3>CÁC CHỈ TIÊU CẦN QUAN TÂM</h3>${!live?'<div class="present-empty">Chưa có dữ liệu đã duyệt cho năm đang chọn.</div>':rows.length?`<div class="table-wrap"><table class="table"><thead><tr><th>Mã</th><th>Chỉ tiêu</th><th>Đơn vị phụ trách</th><th>Thực hiện</th><th>Kế hoạch</th><th>Ghi chú</th></tr></thead><tbody>${rendered}</tbody></table></div>`:'<div class="present-empty">Chưa ghi nhận chỉ tiêu nào dưới ngưỡng theo dõi trong dữ liệu đã duyệt.</div>'}</section>
       <div class="present-alert-intro">Danh sách nhiệm vụ trọng tâm theo kết luận BCH/BTV chưa được tích hợp thành hệ thống giao việc; không tự suy diễn nhiệm vụ hoặc hạn hoàn thành.</div>`;
  }

  function injectUI(){
    document.body.classList.add('presentation-mode');
    const header=document.createElement('header');header.id='presentHeader';
    header.innerHTML=`<div class="present-brand"><img src="/static/co_dang.png" alt="Cờ Đảng"><div><small>ĐẢNG ỦY XÃ BÌNH MINH</small><strong>TRUNG TÂM ĐIỀU HÀNH SỐ</strong></div></div>
      <div class="present-current"><strong id="presentTitle">TỔNG QUAN TOÀN XÃ</strong><span id="presentPeriod">Đang lấy kỳ báo cáo</span></div>
      <div class="present-right"><span id="presentClock" aria-live="off"></span><label class="present-year">Năm <select id="presentYear"></select></label></div>`;
    document.body.prepend(header);
    window.bmPeriods?.mountPresentation?.();
    window.bmAppearance?.repaint?.();
    const footer=document.createElement('footer');footer.id='presentFooter';
    footer.innerHTML=`<div class="present-progress" id="presentProgress"></div><div class="present-footrow"><div class="present-dots" id="presentDots" aria-label="Thứ tự màn hình"></div>
      <div class="present-controls"><span id="presentCounter" aria-live="polite">1 / 7</span>
      <button id="presentPrev" type="button" title="Màn hình trước">◀ Trước</button><button id="presentPause" type="button" title="Tạm dừng hoặc tiếp tục">Ⅱ Tạm dừng</button>
      <button id="presentNext" type="button" title="Màn hình tiếp">Tiếp ▶</button>
      <button id="presentFull" type="button" title="Toàn màn hình">⛶ Toàn màn hình</button>
      <button id="presentSettings" type="button" hidden>⚙ Cài đặt</button>
      <a href="/bang-dieu-hanh" id="presentExit">↩ Dashboard</a></div></div>`;
    document.body.append(footer);
    const overlay=document.createElement('div');overlay.id='presentConfigOverlay';overlay.hidden=true;
    overlay.innerHTML='<div class="present-config-dialog" role="dialog" aria-modal="true" aria-label="Cài đặt trình chiếu"><div id="presentConfigBody"></div></div>';
    document.body.append(overlay);
    byId('presentYear').innerHTML=YEARS.map(y=>`<option value="${y}">${y}</option>`).join('');
    byId('presentYear').value=String(selectedYear);
    byId('presentYear').onchange=e=>{setYear(Number(e.target.value));renderCurrent(false);};
    byId('presentPrev').onclick=()=>move(-1,true);
    byId('presentNext').onclick=()=>move(1,true);
    byId('presentPause').onclick=()=>{paused=!paused; timeLeft=paused?Math.max(100,deadline-performance.now()):timeLeft;deadline=performance.now()+timeLeft; updatePause();};
    byId('presentFull').onclick=async()=>{
      try {if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
      catch(e){alert('Trình duyệt không cho phép toàn màn hình. Anh có thể nhấn F11 trên máy tính.');}
    };
    byId('presentSettings').onclick=()=>openSettings();
    byId('presentConfigOverlay').addEventListener('click',e=>{if(e.target===byId('presentConfigOverlay'))closeSettings();});
    document.addEventListener('keydown',e=>{
      if(e.key==='Escape'&&!byId('presentConfigOverlay').hidden){closeSettings();return;}
      if(!byId('presentConfigOverlay').hidden)return;
      if(e.key==='ArrowRight')move(1,true);
      else if(e.key==='ArrowLeft')move(-1,true);
      else if(e.code==='Space'&&e.target.tagName!=='BUTTON'&&e.target.tagName!=='SELECT'){
        e.preventDefault();byId('presentPause').click();
      }
    });
  }

  function renderCurrent(resetTimer=true){
    if(!config.slides.length)return;
    currentIndex=Math.min(Math.max(0,currentIndex),config.slides.length-1);
    const id=config.slides[currentIndex],descriptor=SLIDES.find(s=>s.id===id);
    if(descriptor){nav(descriptor.page);byId('presentTitle').textContent=descriptor.name;}
    byId('presentCounter').textContent=`${currentIndex+1} / ${config.slides.length}`;
    byId('presentYear').value=String(selectedYear);
    byId('presentPeriod').hidden=!config.showPeriod;
    const week=live?.weekly?.week;
    const date=live?.date;
    byId('presentPeriod').textContent=page==='tasks32'?'Thời hạn theo ngày thực tế':page==='calendar'?'Lịch công tác theo ngày thực tế':`Năm ${selectedYear} · ${window.bmPeriods?.label?.()||'Lũy kế năm'}${week?' · Tuần '+String(week).padStart(2,'0'):''}${date?' · Chốt '+String(date).split('-').reverse().join('/'): ' · Chưa có kỳ báo cáo đã duyệt'}`;
    byId('presentDots').innerHTML=config.slides.map((key,i)=>`<button type="button" data-slide="${i}" class="${i===currentIndex?'chosen':''}" title="${$esc(titleFor(key))}" aria-label="Màn hình ${i+1}: ${$esc(titleFor(key))}"></button>`).join('');
    byId('presentDots').querySelectorAll('button').forEach(el=>el.onclick=()=>go(Number(el.dataset.slide)));
    byId('screen').scrollTop=0;
    document.querySelector('.inner')?.scrollTo(0,0);
    if(resetTimer){timeLeft=config.interval*1000;deadline=performance.now()+timeLeft;}
    updatePause();
  }
  function go(i){currentIndex=i;renderCurrent(true);}
  function move(delta,manual=false){
    const n=config.slides.length;
    if(!n)return;
    const dest=currentIndex+delta;
    if(dest<0 || dest>=n){
      if(!config.loop){if(manual){timeLeft=config.interval*1000;deadline=performance.now()+timeLeft;}else paused=true;updatePause();return;}
      go((dest+n)%n);
    }else go(dest);
  }
  function updatePause(){
    byId('presentPause').textContent=paused||!config.enabled?'▶ Tiếp tục':'Ⅱ Tạm dừng';
    byId('presentPause').title=paused||!config.enabled?'Tiếp tục trình chiếu':'Tạm dừng';
  }
  let lastClockSecond=-1;
  function tick(){
    const now=performance.now();
    if(config.enabled&&!paused){
      if(deadline<=now){move(1,false);}
      timeLeft=Math.max(0,deadline-performance.now());
    }
    const ratio=(config.enabled&&!paused)?1-timeLeft/(config.interval*1000):1-Math.max(0,timeLeft)/(config.interval*1000);
    byId('presentProgress').style.width=(Math.min(1,Math.max(0,ratio))*100)+'%';
    const seconds=Math.floor(Date.now()/1000);
    if(seconds!==lastClockSecond){
      lastClockSecond=seconds;
      byId('presentClock').hidden=!config.showClock;
      if(config.showClock){
        const d=new Date();
        const time=new Intl.DateTimeFormat('vi-VN',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Ho_Chi_Minh',hour12:false}).format(d);
        const date=new Intl.DateTimeFormat('vi-VN',{weekday:'short',day:'2-digit',month:'2-digit',year:'numeric',timeZone:'Asia/Ho_Chi_Minh'}).format(d);
        byId('presentClock').innerHTML=`<strong>${$esc(time)}</strong><small>${$esc(date)}</small>`;
      }
      // This label always reflects the most recently approved snapshot; no fabricated week values.
      const w=live?.weekly?.week, day=live?.date;
      byId('presentPeriod').textContent=page==='tasks32'?'Thời hạn theo ngày thực tế':page==='calendar'?'Lịch công tác theo ngày thực tế':`Năm ${selectedYear} · ${window.bmPeriods?.label?.()||'Lũy kế năm'}${w?' · Tuần '+String(w).padStart(2,'0'):''}${day?' · Chốt '+String(day).split('-').reverse().join('/'): ' · Chưa có kỳ báo cáo đã duyệt'}`;
    }
  }

  function settingsRow(){
    return editorOrder.map((id,i)=>{
      const s=SLIDES.find(x=>x.id===id);
      const checked=editor.slides.includes(id);
      return `<div class="present-setting-slide" data-config-slide="${id}"><label><input type="checkbox" data-show="${id}" ${checked?'checked':''}><span>${$esc(s.icon)} ${$esc(s.name)}</span></label>
        <div><button type="button" data-up="${id}" ${i===0?'disabled':''} title="Chuyển lên">↑</button><button type="button" data-down="${id}" ${i===editorOrder.length-1?'disabled':''} title="Chuyển xuống">↓</button></div></div>`;
    }).join('');
  }
  function openSettings(){
    if(!adminRole)return;
    editor={...config,slides:[...config.slides]};editorOrder=[...editor.slides,...SLIDES.map(x=>x.id).filter(id=>!editor.slides.includes(id))];
    byId('presentConfigOverlay').hidden=false;renderSettingsDialog();
  }
  function closeSettings(){byId('presentConfigOverlay').hidden=true;}
  function renderSettingsDialog(){
    byId('presentConfigBody').innerHTML=`<div class="present-settings-heading"><div><small>CHỈ TÀI KHOẢN QUẢN TRỊ</small><h2>⚙ CÀI ĐẶT TRÌNH CHIẾU TIVI</h2><p>Cài đặt lưu trên máy chủ và áp dụng cho các tài khoản mở chế độ trình chiếu.</p></div><button type="button" id="presentClose" aria-label="Đóng">×</button></div>
      <div class="present-options"><label><span>Chuyển màn hình tự động</span><input type="checkbox" id="psEnabled" ${editor.enabled?'checked':''}></label>
      <label><span>Lặp lại từ màn hình đầu</span><input type="checkbox" id="psLoop" ${editor.loop?'checked':''}></label>
      <label><span>Hiển thị đồng hồ</span><input type="checkbox" id="psClock" ${editor.showClock?'checked':''}></label>
      <label><span>Hiển thị kỳ báo cáo</span><input type="checkbox" id="psPeriod" ${editor.showPeriod?'checked':''}></label></div>
      <label class="present-interval">Thời gian chuyển màn hình <select id="psInterval">${[15,30,45,60,90,120].map(n=>`<option value="${n}" ${editor.interval===n?'selected':''}>${n} giây</option>`).join('')}</select></label>
      <h3>Chọn / ẩn và sắp xếp thứ tự màn hình</h3><div id="presentSettingsSlides">${settingsRow()}</div>
      <div class="present-config-actions"><span id="presentSettingsMessage" role="status"></span><button type="button" id="presentCancel">Hủy</button><button type="button" id="presentSave">LƯU CÀI ĐẶT</button></div>`;
    byId('presentClose').onclick=closeSettings;
    byId('presentCancel').onclick=closeSettings;
    const bind=()=>{
      byId('presentSettingsSlides').querySelectorAll('[data-show]').forEach(el=>el.onchange=()=>{
        const id=el.dataset.show;
        if(el.checked&&!editor.slides.includes(id))editor.slides.push(id);
        if(!el.checked)editor.slides=editor.slides.filter(x=>x!==id);
        if(!editor.slides.length){el.checked=true;editor.slides=[id];byId('presentSettingsMessage').textContent='Phải giữ ít nhất một màn hình.';}
      });
      byId('presentSettingsSlides').querySelectorAll('[data-up],[data-down]').forEach(el=>el.onclick=()=>{
        const id=el.dataset.up||el.dataset.down;
        const i=editorOrder.indexOf(id),j=i+(el.dataset.up?-1:1);
        if(j<0||j>=editorOrder.length)return;
        [editorOrder[i],editorOrder[j]]=[editorOrder[j],editorOrder[i]];
        byId('presentSettingsSlides').innerHTML=settingsRow();bind();
      });
    };bind();
    byId('presentSave').onclick=async()=>{
      const newConfig={enabled:byId('psEnabled').checked,loop:byId('psLoop').checked,showClock:byId('psClock').checked,showPeriod:byId('psPeriod').checked,
        interval:Number(byId('psInterval').value),slides:editorOrder.filter(id=>editor.slides.includes(id))};
      if(!newConfig.slides.length){byId('presentSettingsMessage').textContent='Phải chọn ít nhất một màn hình.';return;}
      byId('presentSave').disabled=true;byId('presentSettingsMessage').textContent='Đang lưu...';
      try{
        const r=await fetch('/api/presentation-settings',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrfToken},body:JSON.stringify(newConfig)});
        const result=await r.json();if(!r.ok)throw Error(result.detail||'Không lưu được cài đặt');
        setConfig(safeConfig(result.settings));closeSettings();
      }catch(e){byId('presentSettingsMessage').textContent=e.message;}
      finally{const button=byId('presentSave');if(button)button.disabled=false;}
    };
  }

  function setConfig(next){
    const slideId=config.slides[currentIndex];config=next;
    currentIndex=Math.max(0,config.slides.indexOf(slideId));
    paused=false;timeLeft=config.interval*1000;deadline=performance.now()+timeLeft;
    renderCurrent(false);
  }
  async function syncSettings(){
    try{
      const r=await fetch('/api/presentation-settings',{credentials:'same-origin',cache:'no-store'});
      if(!r.ok)return;
      const remote=safeConfig(await r.json());
      if(!configSame(remote,config))setConfig(remote);
    }catch(e){/* keep last known settings while offline */}
  }
  async function init(){
    injectUI();
    try{
      const me=await fetch('/api/me',{credentials:'same-origin'}).then(r=>r.json());
      adminRole=me.role==='admin';csrfToken=me.csrf||'';
      byId('presentSettings').hidden=!adminRole;
      const settings=await fetch('/api/presentation-settings',{credentials:'same-origin',cache:'no-store'}).then(r=>r.json());
      config=safeConfig(settings);
      // Wait for the dashboard's initial approved snapshot fetch to finish.
      for(let i=0;i<80 && (onlineBusy||!onlineUser);i++)await new Promise(resolve=>setTimeout(resolve,75));
    }catch(e){console.error('Không tải được cài đặt trình chiếu',e);}
    if(!config.enabled)paused=true;
    renderCurrent(true);
    setInterval(tick,250);
    setInterval(syncSettings,45000);
    tick();
  }
  init();
})();
