(async()=>{
 await identify();
 const $=id=>document.getElementById(id),y=$('year'),w=$('week'),f=$('search'),tbody=$('rows');
 const now=new Date(new Date().toLocaleString('en-US',{timeZone:'Asia/Ho_Chi_Minh'}));
 y.innerHTML=years(Math.max(2025,Math.min(2030,now.getFullYear())));
 w.innerHTML=weeks();w.value=String(Math.min(52,Math.floor((Date.UTC(now.getFullYear(),now.getMonth(),now.getDate())-Date.UTC(now.getFullYear(),0,1))/604800000)+1));
 let gen=0,busy=false;
 const fmt=v=>v==null?'—':Number(v).toLocaleString('vi-VN',{maximumFractionDigits:2});
 const td=(tr,v)=>{const c=tr.insertCell();c.textContent=v??'—';return c};
 function filter(){const q=f.value.trim().toLocaleLowerCase('vi');for(const tr of tbody.rows)tr.hidden=!tr.dataset.search.includes(q)}
 function summarize(s){
   $('summary').textContent='Chỉ tiêu xã: '+fmt(s.official_target)+' · Đã phân bổ: '+fmt(s.allocated)+' ('+s.allocated_count+'/'+s.total+' tổ chức) · Lũy kế chi tiết: '+fmt(s.actual_sum)+' ('+s.actual_count+'/'+s.total+' tổ chức) · Có số liệu đúng tuần: '+s.current_week_count;
   const messages=[];
   if(s.official_target!=null&&s.allocated!=null)messages.push('Chênh lệch phân bổ so với kế hoạch xã: '+fmt(Number(s.allocated)-Number(s.official_target)));
   if(s.official_actual!=null&&s.actual_sum!=null)messages.push('Lũy kế xã đã duyệt: '+fmt(s.official_actual)+'; chênh lệch chi tiết: '+fmt(Number(s.actual_sum)-Number(s.official_actual)));
   if(s.actual_count!==s.total||s.current_week_count!==s.total)messages.push('Số liệu chi tiết có thể chưa đủ hoặc khác kỳ; không coi chênh lệch là lỗi đã xác định.');
   $('reconcile').textContent=messages.join(' · ');
 }
 async function load(){
   const g=++gen,year=Number(y.value),week=Number(w.value);
   tbody.replaceChildren();$('summary').textContent='Đang tải...';$('reconcile').textContent='';
   const data=await req('/api/v33/party-goals?year='+year+'&week='+week);
   if(g!==gen)return;
   document.querySelectorAll('th.write').forEach(el=>el.hidden=!data.can_edit);
   summarize(data.summary);
   for(const r of data.rows){
     const tr=tbody.insertRow();tr.dataset.search=(r.org+' '+r.name).toLocaleLowerCase('vi');
     td(tr,r.org+' – '+r.name);td(tr,fmt(r.target));td(tr,fmt(r.actual));
     const pct=td(tr,r.percent==null?'—':fmt(r.percent)+'%');pct.style.color=['met','exceeded'].includes(r.status)?'#166534':r.status==='not_met'?'#92400e':'';
     td(tr,fmt(r.remaining));td(tr,r.last_week==null?'—':'Tuần '+r.last_week);
     if(!data.can_edit)continue;
     const input=(value,label)=>{const el=document.createElement('input');el.type='number';el.min='0';el.max='1000000';el.step='1';el.value=value??'';el.setAttribute('aria-label',label+' '+r.name);tr.insertCell().append(el);return el};
     const target=input(r.target,'Kế hoạch'),actual=input(r.current_week,'Lũy kế tuần chọn');
     const btn=document.createElement('button');btn.type='button';btn.className='btn';btn.textContent='Lưu';tr.insertCell().append(btn);
     btn.onclick=async()=>{
       if(busy||g!==gen)return;
       const p={year,week,org:r.org,version:r.version,confirm:true};
       for(const [key,el] of [['target',target],['actual',actual]]){
         if(el.value==='')continue;
         if(!el.validity.valid||!Number.isInteger(Number(el.value))){msg('Chỉ nhập số nguyên không âm',true);return}
         p[key]=Number(el.value);
       }
       if(!('target' in p)&&!('actual' in p)){msg('Ô trống giữ nguyên dữ liệu đã lưu.');return}
       if(!confirm('Xác nhận cập nhật '+r.name+' năm '+year+', tuần '+week+'?'))return;
       busy=true;btn.disabled=true;y.disabled=true;w.disabled=true;$('reload').disabled=true;
       try{await req('/api/v33/party-goals','POST',p);await load();msg('Đã lưu '+r.name)}
       catch(e){msg(e.message,true)}finally{busy=false;btn.disabled=false;y.disabled=false;w.disabled=false;$('reload').disabled=false}
     };
   }
   filter();
 }
 const reload=()=>load().catch(e=>{$('summary').textContent='Chưa tải được dữ liệu';msg(e.message,true)});
 y.onchange=reload;w.onchange=reload;f.oninput=filter;$('reload').onclick=reload;await reload();
})().catch(e=>msg(e.message,true));
