/* Lọc kỳ toàn Dashboard; dữ liệu tháng/quý quy đổi theo tuần 4–4–5 của biểu Excel. */
(() => {
  'use strict';
  const TYPES = {year:'Năm – lũy kế đến kỳ mới nhất',week:'Tuần',month:'Tháng (4–4–5)',quarter:'Quý',half:'6 tháng',nine:'9 tháng'};
  const PERIOD_PAGES = new Set(['weekly','period','history','compare','settings','upload']);
  let kind='year', index=1, periodShot=null, dataMeta=null, active=false, serial=0;
  const $ = id=>document.getElementById(id);
  const latest = ()=>latestForYear(selectedYear);
  function count(){return {year:1,week:52,month:12,quarter:4,half:1,nine:1}[kind]||1;}
  function detailOptions(){
    const values={week:'Tuần',month:'Tháng',quarter:'Quý',year:'Năm',half:'Kỳ',nine:'Kỳ'};
    return Array.from({length:count()},(_,n)=>`<option value="${n+1}" ${index===n+1?'selected':''}>${values[kind]} ${n+1}</option>`).join('');
  }
  function ensureControls(){
    const tabs=document.querySelector('.subhead .tabs');
    if(!tabs || $('bmPeriodControls'))return;
    const wrap=document.createElement('div');wrap.id='bmPeriodControls';wrap.className='bm-period-controls';
    wrap.innerHTML=`<label for="bmPeriodType">KỲ XEM</label><select id="bmPeriodType" aria-label="Chọn loại kỳ báo cáo"></select><select id="bmPeriodIndex" aria-label="Chọn kỳ cụ thể"></select><span id="bmPeriodState" role="status"></span>`;
    tabs.insertBefore(wrap,tabs.firstChild);
    $('bmPeriodType').innerHTML=Object.entries(TYPES).map(([v,title])=>`<option value="${v}">${title}</option>`).join('');
    $('bmPeriodType').value=kind;
    $('bmPeriodType').addEventListener('change', e=>{kind=e.target.value; index=kind==='week'?Math.min(52,Math.max(1,latest()?.weekly?.week||1)):kind==='month'?Math.max(1,Math.min(12,(WEEK_COLS[Math.max(0,(latest()?.weekly?.week||1)-1)]?.month)||1)):1;refreshControls();update();});
    $('bmPeriodIndex').addEventListener('change', e=>{index=Number(e.target.value);update();});
    refreshControls();
  }
  function refreshControls(){
    if(!$('bmPeriodType'))return;
    $('bmPeriodType').value=kind;
    $('bmPeriodIndex').innerHTML=detailOptions();
    $('bmPeriodIndex').disabled=kind==='year'||kind==='half'||kind==='nine';
    $('bmPeriodState').textContent=(kind==='month'||kind==='quarter'||kind==='half'||kind==='nine')?'Quy đổi 4–4–5 tuần; không thay thế tháng dương lịch chính thức.':'';
    const present=$('bmPresentPeriodType');
    if(present){present.value=kind;$('bmPresentPeriodIndex').innerHTML=detailOptions();$('bmPresentPeriodIndex').disabled=$('bmPeriodIndex').disabled;}
  }
  function apply(){
    if(!PERIOD_PAGES.has(page) && kind!=='year')live=periodShot;
    else live=latest();
    if(kind!=='year'&&dataMeta){
      const marker=$('bmPeriodState');
      if(marker)marker.textContent=(dataMeta.available?`Đã duyệt đến tuần ${dataMeta.latest_week} · ${dataMeta.label}`:`${dataMeta.label}: chưa có dữ liệu đã duyệt`)
          + ((kind==='month'||kind==='quarter'||kind==='half'||kind==='nine')?' · Theo chu kỳ quản trị 4–4–5.':'');
    } else if($('bmPeriodState')){
      $('bmPeriodState').textContent=latest()?`Đến tuần ${latest().weekly?.week||'?'} · Số liệu đã duyệt`:'Chưa có dữ liệu được duyệt';
    }
    if($('bmPresentPeriodType'))$('bmPresentPeriodType').value=kind;
    if($('bmPresentPeriodIndex'))$('bmPresentPeriodIndex').value=String(index);
  }
  function rerender(){apply();const activePage=page;nav(activePage);}
  async function update(){
    const nonce=++serial; refreshControls();
    if(kind==='year'){
      periodShot=null;dataMeta=null;
      rerender();return;
    }
    try{
      const url=`/api/period-view?year=${encodeURIComponent(selectedYear)}&period=${encodeURIComponent(kind)}&index=${encodeURIComponent(index)}`;
      const r=await fetch(url,{credentials:'same-origin',cache:'no-store'});
      if(!r.ok)throw new Error('Không thể lấy dữ liệu kỳ đã chọn');
      const result=await r.json();if(nonce!==serial)return;
      dataMeta=result;
      // Không dùng dữ liệu mới hơn kỳ đang xem để lấp vào kỳ chưa có báo cáo.
      periodShot=result.available?result.shot:null;
      rerender();
    }catch(e){if(nonce!==serial)return;periodShot=null;dataMeta={available:false,label:'Kỳ đã chọn'};rerender();
      if($('bmPeriodState'))$('bmPeriodState').textContent='Không tải được dữ liệu kỳ này; hãy kiểm tra kết nối.';}
  }
  const originalNav=nav;
  nav=function(id){
    if(!PERIOD_PAGES.has(id) && kind!=='year')live=periodShot;
    else live=latest();
    originalNav(id);
    if(!PERIOD_PAGES.has(id)&&kind!=='year'){
      const screen=$('screen');
      if(!periodShot && screen)screen.innerHTML='<section class="panel"><h3>CHƯA CÓ DỮ LIỆU ĐÃ DUYỆT</h3><p>Không có số liệu đã được duyệt trong kỳ đang chọn. Hệ thống không thay ô trống bằng số 0 và không lấy số của tháng khác.</p></section>';
      else if(screen&&periodShot){
        const banner=document.createElement('div');banner.className='bm-scope-banner';
        const span=document.createElement('span');span.textContent=`KỲ ĐANG XEM: ${dataMeta?.label||''} – NĂM ${selectedYear} · Đến tuần đã duyệt ${dataMeta?.latest_week||'—'}`;
        const note=document.createElement('small');note.textContent='Chỉ tiêu phát sinh: trong kỳ; chỉ tiêu hiện có/tỷ lệ: đến cuối kỳ. Tháng/quý theo chu kỳ quản trị 4–4–5 tuần.';
        banner.append(span,note);screen.prepend(banner);
      }
    }
  };
  const originalSetYear=setYear;
  setYear=function(y){periodShot=null;dataMeta=null;originalSetYear(y);update();};
  async function onSync(){ensureControls();await update();}
  function mountPresentation(){
    const header=$('presentHeader');if(!header||$('bmPresentPeriodType'))return;
    const group=document.createElement('div');group.className='bm-present-period';
    group.innerHTML='<label for="bmPresentPeriodType">Kỳ số liệu</label><select id="bmPresentPeriodType"></select><select id="bmPresentPeriodIndex"></select>';
    const headerCurrent=header.querySelector('.present-current');
    headerCurrent?.append(group);
    $('bmPresentPeriodType').innerHTML=Object.entries(TYPES).map(([k,v])=>`<option value="${k}">${v}</option>`).join('');
    $('bmPresentPeriodType').addEventListener('change',e=>{kind=e.target.value;index=1;refreshControls();update();});
    $('bmPresentPeriodIndex').addEventListener('change',e=>{index=Number(e.target.value);refreshControls();update();});
    refreshControls();
  }
  window.bmPeriods={onSync,update,mountPresentation,label:()=>dataMeta?.label||'Lũy kế năm'};
  ensureControls();
})();
