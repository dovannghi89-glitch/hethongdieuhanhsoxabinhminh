/* Connect existing dashboard to approved data on the server without changing its visual design. */
let onlineUser=null, onlineBusy=false;
async function onlineGet(url){const r=await fetch(url,{credentials:'same-origin',cache:'no-store'});if(r.status===401){location.href='/dang-nhap';throw new Error('Cần đăng nhập');}if(r.status===403){location.href='/tai-khoan';throw new Error('Cần đổi mật khẩu');}if(!r.ok)throw Error('Không kết nối được hệ thống');return r.json();}
let reminderBusy=false;
async function refreshReminderTile(){
 const tile=document.getElementById('reminders33-tile');
 if(!tile||reminderBusy||!onlineUser)return;
 reminderBusy=true;
 try{
   const r=await fetch('/api/v33/reminders',{credentials:'same-origin',cache:'no-store'});
   if(!r.ok)throw Error('Không tải được nhắc việc');
   const d=await r.json(),c=d.counts;
   if(!c||!['active','overdue','today','soon'].every(k=>Number.isInteger(c[k])&&c[k]>=0))throw Error('Dữ liệu không hợp lệ');
   const current=document.getElementById('reminders33-tile');if(!current)return;
   current.querySelector('#reminders33-count').textContent=c.active;
   for(const key of ['overdue','today','soon'])current.querySelector('#reminders33-'+key).textContent=c[key];
   current.querySelector('#reminders33-note').textContent='';
   current.style.background=c.overdue?'#fee2e2':c.today?'#ffedd5':c.soon?'#fef3c7':'#dcfce7';
   current.style.color=c.overdue?'#991b1b':c.today?'#9a3412':c.soon?'#92400e':'#166534';
 }catch(e){
   const current=document.getElementById('reminders33-tile');
   if(current){current.querySelector('#reminders33-count').textContent='—';for(const key of ['overdue','today','soon'])current.querySelector('#reminders33-'+key).textContent='—';current.querySelector('#reminders33-note').textContent='Chưa tải được dữ liệu';current.style.background='#e5e7eb';current.style.color='#475569'}
 }finally{reminderBusy=false}
}
const originalNav=nav;
nav=function(which){
 if(which==='upload'){location.href='/nhap-lieu';return;}
 originalNav(which);
 refreshReminderTile();
 const menu=document.querySelector('#menu');
 if(menu){
   if(onlineUser?.role==='viewer'){menu.querySelector('[data-nav=upload]')?.remove();}
   let links=onlineUser?.role==='viewer'?'':`<a href="/nhap-excel" class="online-menu-item">⇧ NẠP EXCEL CỦA ĐƠN VỊ</a><a href="/nhap-lieu" class="online-menu-item">▦ NHẬP LIỆU 52 TUẦN</a><a href="/chi-tieu-ke-hoach" class="online-menu-item">◫ CHỈ TIÊU KẾ HOẠCH NĂM</a>`;
   if(onlineUser?.role==='viewer')links+=`<a href="/chi-tieu-ke-hoach" class="online-menu-item">◫ CHỈ TIÊU KẾ HOẠCH NĂM</a>`;
   if(onlineUser?.role==='admin')links+=`<a href="/quan-ly-du-lieu" class="online-menu-item">▤ QUẢN LÝ DỮ LIỆU</a><a href="/phe-duyet" class="online-menu-item">✓ DUYỆT SỐ LIỆU</a><a href="/nguoi-dung" class="online-menu-item">⚙ QUẢN LÝ TÀI KHOẢN</a><a href="/nhap-excel" class="online-menu-item">⇧ NẠP EXCEL 52 TUẦN</a><a href="/nhat-ky" class="online-menu-item">◷ NHẬT KÝ HỆ THỐNG</a>`;
   if(onlineUser&&(onlineUser.role==='admin'||onlineUser.role==='viewer'||(onlineUser.role==='editor'&&onlineUser.agency==='BXDD')))links+=`<a href="/chi-tieu-to-chuc-dang" class="online-menu-item">◫ CHỈ TIÊU TỔ CHỨC ĐẢNG</a>`;
   links+=`<a href="/tien-do-bao-cao" class="online-menu-item">▤ TIẾN ĐỘ GỬI BÁO CÁO</a>`;
   links+=`<a href="/giao-duc-y-te" class="online-menu-item">✚ GIÁO DỤC – Y TẾ</a>`;
   links+=`<a href="/trinh-chieu" class="online-menu-item">▣ TRÌNH CHIẾU TIVI</a>`;
   links+=`<a href="/chi-tiet-co-quan" class="online-menu-item">▤ CHỈ TIÊU THEO ĐƠN VỊ</a><a href="/tai-khoan" class="online-menu-item">🔒 ĐỔI MẬT KHẨU</a>`;
   menu.insertAdjacentHTML('beforeend',links);
 }
};
async function syncBoard(){
 if(onlineBusy)return;onlineBusy=true;
 try{
   const data=await onlineGet('/api/snapshots');
   // Only approved data is supplied by the server; browser state never becomes a source of truth.
   shots=data.shots||[];
   live=latestForYear(selectedYear);
   if(window.bmPeriods?.onSync) await window.bmPeriods.onSync();
   if(page!=='settings')nav(page);
   const indicator=document.querySelector('#syncStatus');
   if(indicator)indicator.textContent='Đồng bộ: '+new Date().toLocaleTimeString('vi-VN');
 }catch(e){const indicator=document.querySelector('#syncStatus');if(indicator)indicator.textContent='Mất kết nối – dữ liệu chưa cập nhật';}
 finally{onlineBusy=false;}
}
(async function onlineInit(){
 try{
   onlineUser=await onlineGet('/api/me');
   const mm=document.querySelector('button.mobilemenu'); if(mm){mm.removeAttribute('onclick');mm.addEventListener('click',()=>document.querySelector('#side').classList.toggle('show'));}
   document.querySelectorAll('button[onclick*="downloadJSON"]').forEach(b=>b.remove());if(onlineUser.role==='viewer')document.querySelector('#uploadTop')?.remove();
   const extra=document.createElement('div'); extra.className='online-header-tools';
   extra.innerHTML=`<span class="who">Tài khoản: <b>${esc(onlineUser.display)}</b> <span class="synced-note" id="syncStatus"></span></span><a href="/trinh-chieu">⛶ Trình chiếu TV</a>${onlineUser.role!=='viewer'?'<a href="/nhap-excel">Nạp Excel đơn vị</a>':''}<a href="/chi-tieu-ke-hoach">Chỉ tiêu năm</a><a href="/chi-tiet-co-quan">Chỉ tiêu cơ quan</a><a href="/tien-do-bao-cao">Tiến độ báo cáo</a><a href="/giao-duc-y-te">Giáo dục – Y tế</a>${onlineUser.role==='admin'?'<a href="/quan-ly-du-lieu">Quản lý dữ liệu</a><a href="/phe-duyet">Duyệt báo cáo</a><a href="/nguoi-dung">Tài khoản đơn vị</a>':''}${onlineUser.role==='admin'?'<a href="/nhap-excel">Nạp Excel</a><a href="/nhat-ky">Nhật ký</a><a href="/tai-mau-excel">Mẫu Excel</a>':''}<a href="/tai-khoan">Đổi mật khẩu</a><button class="logout" id="onlineLogout" type="button">Đăng xuất</button>`;
   document.querySelector('.top').insertAdjacentElement('afterend',extra);
   document.querySelector('#onlineLogout').onclick=async()=>{await fetch('/api/logout',{method:'POST',headers:{'X-CSRF-Token':onlineUser.csrf},credentials:'same-origin'});location.href='/dang-nhap'};
   const notice=document.createElement('details');notice.className='online-header-tools';const summary=document.createElement('summary');summary.textContent='Thông báo lịch công tác';notice.append(summary);const list=document.createElement('div');notice.append(list);if(location.pathname!='/trinh-chieu')document.querySelector('.top').insertAdjacentElement('afterend',notice);
   async function calendarNotices(){if(location.pathname==='/trinh-chieu')return;try{const d=await onlineGet('/api/v3/calendar-notices');summary.textContent='Thông báo lịch công tác ('+d.items.length+' cập nhật gần đây)';list.replaceChildren();for(const x of d.items){const a=document.createElement('a');a.href='/lich-cong-tac';a.textContent=x.label+' · '+x.day+' '+x.start+' · '+x.title;const p=document.createElement('p');p.append(a);list.append(p)}if(!d.items.length)list.textContent='Không có cập nhật gần đây'}catch(e){list.textContent='Không tải được thông báo'}}
   await calendarNotices();setInterval(calendarNotices,30000);
   await syncBoard();setInterval(syncBoard,30000);refreshReminderTile();setInterval(refreshReminderTile,30000);
 }catch(e){console.error('Không tải được thông tin tài khoản',e);}
})();
