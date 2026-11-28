/* Cài đặt phông chữ, kích thước, thanh trên và ảnh logo – quản trị cấu hình chung. */
(() => {
 'use strict';
 const DEFAULT={font:'system',fontSize:100,navSize:100,cardRadius:16,headerTone:'navy',headerTitle:'ĐẢNG ỦY XÃ BÌNH MINH'};
 let saved={...DEFAULT},hasLogo=false,hasEditor=false,busy=false;
 const byId=id=>document.getElementById(id);
 const safe=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
 function repaint(){
   const fonts={system:'system-ui, Arial, sans-serif',arial:'Arial, sans-serif',tahoma:'Tahoma, Arial, sans-serif',serif:'Georgia, serif'};
   const tones={navy:'#092a50',ink:'#172639',blue:'#184b77',burgundy:'#552d3b'};
   const root=document.documentElement;
   root.style.setProperty('--bm-global-font',fonts[saved.font]||fonts.system);
   root.style.setProperty('--bm-font-scale',String(saved.fontSize||100));
   root.style.setProperty('--bm-nav-scale',String(saved.navSize||100));
   root.style.setProperty('--bm-radius',String(saved.cardRadius||16)+'px');
   root.style.setProperty('--bm-header-background',tones[saved.headerTone]||tones.navy);
   document.querySelectorAll('.headline h1').forEach(x=>x.textContent=saved.headerTitle);
   // Keep the official flag and place the uploaded logo alongside it.
   const top=document.querySelector('.top .headline');
   if(top){let holder=byId('bmHeaderLogo');if(!holder){holder=document.createElement('img');holder.id='bmHeaderLogo';holder.alt='Logo do quản trị thiết lập';top.prepend(holder);}
      holder.hidden=!hasLogo;if(hasLogo)holder.src='/api/header-logo?rev='+Date.now();}
   const present=document.querySelector('.present-brand');
   if(present){let img=byId('bmPresentHeaderLogo');if(!img){img=document.createElement('img');img.id='bmPresentHeaderLogo';img.alt='Logo Đảng ủy đã tải lên';present.append(img);}
      img.hidden=!hasLogo;if(hasLogo)img.src='/api/header-logo?rev='+Date.now();}
 }
 async function refresh(){
   try{const r=await fetch('/api/appearance-settings',{credentials:'same-origin',cache:'no-store'});
     if(!r.ok)return;const data=await r.json();saved={...DEFAULT,...data.config};hasLogo=Boolean(data.hasLogo);repaint();
   }catch(e){console.warn('Chưa đồng bộ cài đặt giao diện',e);}
 }
 function row(title,control){return `<label class="bm-brand-row"><span>${title}</span>${control}</label>`;}
 function showEditor(){
   if(!hasEditor)return;
   if(byId('bmAppearanceEditor'))return;
   const screen=byId('screen');if(!screen)return;
   const box=document.createElement('section');box.id='bmAppearanceEditor';box.className='panel bm-brand-editor';
   box.innerHTML=`<h3>4. CÀI ĐẶT CHỮ, THANH TRÊN VÀ LOGO</h3><p class="settings-help">Áp dụng trên máy tính, điện thoại và màn hình trình chiếu sau khi lưu. Không thay đổi dữ liệu báo cáo.</p><div class="bm-brand-grid">
    ${row('Phông chữ','<select id="bmFont"><option value="system">Mặc định</option><option value="arial">Arial</option><option value="tahoma">Tahoma</option><option value="serif">Georgia</option></select>')}
    ${row('Cỡ chữ','<select id="bmFontSize"><option value="90">90%</option><option value="100">100%</option><option value="110">110%</option><option value="120">120%</option></select>')}
    ${row('Kích thước ô chức năng','<select id="bmNavSize"><option value="90">Gọn</option><option value="100">Chuẩn</option><option value="110">Lớn</option><option value="120">Rất lớn</option></select>')}
    ${row('Bo tròn các ô','<select id="bmRadius"><option value="8">Nhẹ</option><option value="16">Chuẩn</option><option value="24">Mềm</option></select>')}
    ${row('Màu thanh trên','<select id="bmHeaderTone"><option value="navy">Xanh navy</option><option value="ink">Xanh đen</option><option value="blue">Xanh dương</option><option value="burgundy">Đỏ rượu</option></select>')}
    ${row('Tiêu đề trên Dashboard','<input id="bmHeaderTitle" maxlength="85" type="text" autocomplete="off">')}
    </div><div class="bm-brand-actions"><button type="button" class="btn gold" id="bmSaveAppearance">LƯU CÀI ĐẶT GIAO DIỆN</button><span id="bmAppearanceStatus" role="status"></span></div>
    <div class="bm-logo-upload"><label for="bmLogoFile"><b>Thêm logo/hình ảnh ở thanh tiêu đề</b> (PNG/JPG/WebP, tối đa 512 KB)</label><input id="bmLogoFile" type="file" accept="image/png,image/jpeg,image/webp"><button type="button" class="btn" id="bmUploadLogo">TẢI ẢNH LÊN</button><button type="button" class="btn" id="bmDeleteLogo">Dùng lại biểu tượng mặc định</button></div>`;
   screen.append(box);
   const fields={bmFont:saved.font,bmFontSize:saved.fontSize,bmNavSize:saved.navSize,bmRadius:saved.cardRadius,bmHeaderTone:saved.headerTone,bmHeaderTitle:saved.headerTitle};
   for(const [key,val] of Object.entries(fields)){const el=byId(key);if(el)el.value=String(val);}
   const show=(msg)=>byId('bmAppearanceStatus').textContent=msg;
   const csrf=()=>onlineUser?.csrf||'';
   byId('bmSaveAppearance').onclick=async()=>{
     const payload={font:byId('bmFont').value,fontSize:Number(byId('bmFontSize').value),navSize:Number(byId('bmNavSize').value),cardRadius:Number(byId('bmRadius').value),headerTone:byId('bmHeaderTone').value,headerTitle:byId('bmHeaderTitle').value.trim()};
     show('Đang lưu...');try{const r=await fetch('/api/appearance-settings',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf()},body:JSON.stringify(payload)});const d=await r.json();if(!r.ok)throw Error(d.detail||'Không lưu được');saved=d.config;repaint();show('Đã lưu cài đặt chung.');}
     catch(e){show(e.message);}
   };
   byId('bmUploadLogo').onclick=async()=>{
     const f=byId('bmLogoFile').files?.[0];if(!f){show('Hãy chọn ảnh trước.');return;}if(f.size>512*1024){show('Ảnh lớn hơn 512 KB.');return;}
     const form=new FormData();form.append('file',f);show('Đang tải ảnh...');
     try{const r=await fetch('/api/header-logo',{method:'POST',credentials:'same-origin',headers:{'X-CSRF-Token':csrf()},body:form});const d=await r.json();if(!r.ok)throw Error(d.detail||'Không tải được ảnh');hasLogo=true;repaint();show('Đã lưu ảnh vào thanh tiêu đề.');}
     catch(e){show(e.message);}
   };
   byId('bmDeleteLogo').onclick=async()=>{if(!confirm('Bỏ logo tùy chỉnh ở thanh trên?'))return;try{const r=await fetch('/api/header-logo',{method:'DELETE',credentials:'same-origin',headers:{'X-CSRF-Token':csrf()}});if(!r.ok)throw Error('Không thể xóa logo');hasLogo=false;repaint();show('Đã dùng biểu tượng mặc định.');}catch(e){show(e.message);}};
 }
 const oldNav=nav;
 nav=function(id){oldNav(id);if(id==='settings')showEditor();};
 async function init(){
   try{if(!onlineUser){const r=await fetch('/api/me',{credentials:'same-origin'});if(r.ok){const me=await r.json();hasEditor=me.role==='admin';}}
      else hasEditor=onlineUser.role==='admin';}catch(e){}
   await refresh();
   if(page==='settings')showEditor();
 }
 window.bmAppearance={refresh,repaint};
 init();
})();
