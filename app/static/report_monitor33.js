(async()=>{
 await identify();
 const $=id=>document.getElementById(id),y=$('year'),w=$('week'),f=$('filter');
 const now=new Date(new Date().toLocaleString('en-US',{timeZone:'Asia/Ho_Chi_Minh'}));
 y.innerHTML=years(Math.max(2025,Math.min(2030,now.getFullYear())));
 w.innerHTML=weeks();w.value=String(Math.min(52,Math.floor((Date.UTC(now.getFullYear(),now.getMonth(),now.getDate())-Date.UTC(now.getFullYear(),0,1))/604800000)+1));
 const names={missing:'Chưa có báo cáo',draft:'Đang soạn',submitted:'Chờ duyệt',approved:'Đã duyệt',rejected:'Trả lại / mở lại'};
 const accounts={active:'Đang hoạt động',inactive:'Đã khóa',missing:'Chưa cấp'};
 let rows=[],gen=0;
 const date=v=>v?new Date(v).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}):'—';
 function draw(){
   $('rows').replaceChildren();
   for(const r of rows.filter(r=>!f.value||r.status===f.value)){
     const tr=$('rows').insertRow();
     for(const v of [r.name,names[r.status]||r.status,r.count,date(r.submitted_at),date(r.reviewed_at),accounts[r.account]||'—']){
       const c=tr.insertCell();c.textContent=v;
     }
     tr.cells[1].style.color=r.status==='approved'?'#166534':r.status==='submitted'?'#92400e':r.status==='rejected'?'#b91c1c':'';
   }
 }
 async function load(){
   const g=++gen;rows=[];draw();$('summary').textContent='Đang tải...';
   try{
     const d=await req('/api/v33/report-monitor?year='+y.value+'&week='+w.value);
     if(g!==gen)return;
     rows=d.rows;$('review').hidden=!d.can_review;
     $('summary').textContent='Tổng: '+d.total+' · '+Object.keys(names).map(k=>names[k]+': '+(d.counts[k]||0)).join(' · ');
     draw();
   }catch(e){if(g===gen){$('summary').textContent='Chưa tải được dữ liệu';msg(e.message,true)}}
 }
 y.onchange=load;w.onchange=load;f.onchange=draw;$('reload').onclick=load;await load();
})().catch(e=>msg(e.message,true));
