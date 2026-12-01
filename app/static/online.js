/* Connect existing dashboard to approved data on the server without changing its visual design. */
let onlineUser=null, onlineBusy=false;
async function onlineGet(url){const r=await fetch(url,{credentials:'same-origin',cache:'no-store'});if(r.status===401){location.href='/dang-nhap';throw new Error('Cần đăng nhập');}if(r.status===403){location.href='/tai-khoan';throw new Error('Cần đổi mật khẩu');}if(!r.ok)throw Error('Không kết nối được hệ thống');return r.json();}
const originalNav=nav;
nav=function(which){
 if(which==='upload'){location.href='/nhap-lieu';return;}
 originalNav(which);
 const menu=document.querySelector('#menu');
 if(menu){
   if(onlineUser?.role==='viewer'){menu.querySelector('[data-nav=upload]')?.remove();}
   let links=onlineUser?.role==='viewer'?'':`<a href="/nhap-excel" class="online-menu-item">⇧ NẠP EXCEL CỦA ĐƠN VỊ</a><a href="/nhap-lieu" class="online-menu-item">▦ NHẬP LIỆU 52 TUẦN</a>`;
   if(onlineUser?.role==='admin')links+=`<a href="/quan-ly-du-lieu" class="online-menu-item">▤ QUẢN LÝ DỮ LIỆU</a><a href="/phe-duyet" class="online-menu-item">✓ DUYỆT SỐ LIỆU</a><a href="/nguoi-dung" class="online-menu-item">⚙ QUẢN LÝ TÀI KHOẢN</a><a href="/chi-tieu-ke-hoach" class="online-menu-item">◫ CHỈ TIÊU KẾ HOẠCH</a><a href="/nhap-excel" class="online-menu-item">⇧ NẠP EXCEL 52 TUẦN</a><a href="/nhat-ky" class="online-menu-item">◷ NHẬT KÝ HỆ THỐNG</a>`;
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
   extra.innerHTML=`<span class="who">Tài khoản: <b>${esc(onlineUser.display)}</b> <span class="synced-note" id="syncStatus"></span></span><a href="/trinh-chieu">⛶ Trình chiếu TV</a>${onlineUser.role!=='viewer'?'<a href="/nhap-excel">Nạp Excel đơn vị</a>':''}<a href="/chi-tiet-co-quan">Chỉ tiêu cơ quan</a><a href="/giao-duc-y-te">Giáo dục – Y tế</a>${onlineUser.role==='admin'?'<a href="/quan-ly-du-lieu">Quản lý dữ liệu</a><a href="/phe-duyet">Duyệt báo cáo</a><a href="/nguoi-dung">Tài khoản đơn vị</a>':''}${onlineUser.role==='admin'?'<a href="/chi-tieu-ke-hoach">Kế hoạch năm</a><a href="/nhap-excel">Nạp Excel</a><a href="/nhat-ky">Nhật ký</a><a href="/tai-mau-excel">Mẫu Excel</a>':''}<a href="/tai-khoan">Đổi mật khẩu</a><button class="logout" id="onlineLogout" type="button">Đăng xuất</button>`;
   document.querySelector('.top').insertAdjacentElement('afterend',extra);
   document.querySelector('#onlineLogout').onclick=async()=>{await fetch('/api/logout',{method:'POST',headers:{'X-CSRF-Token':onlineUser.csrf},credentials:'same-origin'});location.href='/dang-nhap'};
   const notice=document.createElement('details');notice.className='online-header-tools';const summary=document.createElement('summary');summary.textContent='Thông báo lịch công tác';notice.append(summary);const list=document.createElement('div');notice.append(list);if(location.pathname!='/trinh-chieu')document.querySelector('.top').insertAdjacentElement('afterend',notice);
   async function calendarNotices(){if(location.pathname==='/trinh-chieu')return;try{const d=await onlineGet('/api/v3/calendar-notices');summary.textContent='Thông báo lịch công tác ('+d.items.length+' cập nhật gần đây)';list.replaceChildren();for(const x of d.items){const a=document.createElement('a');a.href='/lich-cong-tac';a.textContent=x.label+' · '+x.day+' '+x.start+' · '+x.title;const p=document.createElement('p');p.append(a);list.append(p)}if(!d.items.length)list.textContent='Không có cập nhật gần đây'}catch(e){list.textContent='Không tải được thông báo'}}
   await calendarNotices();setInterval(calendarNotices,30000);
   await syncBoard();setInterval(syncBoard,30000);
 }catch(e){console.error('Không tải được thông tin tài khoản',e);}
})();
