(async()=>{
 await identify();
 const $=id=>document.getElementById(id),y=$('year'),a=$('agency'),w=$('week'),f=$('filter'),tbody=$('rows');
 const vnYear=Number(new Intl.DateTimeFormat('en',{year:'numeric',timeZone:'Asia/Ho_Chi_Minh'}).format(new Date()));
 y.innerHTML=years(Math.min(2030,Math.max(2025,vnYear)));
 w.innerHTML=weeks();w.value='52';
 const list=await req('/api/v33/plans?year='+y.value+'&week=52');
 if(SESSION.role!=='editor')a.add(new Option('Tất cả cơ quan',''));
 for(const unit of list.agencies)a.add(new Option(unit.name,unit.code));
 a.disabled=SESSION.role==='editor';
 document.querySelectorAll('.plan-write').forEach(el=>el.hidden=!list.can_edit);
 const names=Object.fromEntries(list.agencies.map(x=>[x.code,x.name]));
 const labels={no_plan:'Chưa có kế hoạch',missing:'Chưa có số liệu',met:'Đạt mục tiêu',exceeded:'Vượt kế hoạch',not_met:'Chưa đạt mục tiêu',unclassified:'Chưa xác định chiều đánh giá',invalid:'Cần kiểm tra số liệu'};
 let generation=0,busy=false,loadedRows=[];
 const fmt=v=>v==null?'—':Number.isFinite(Number(v))?Number(v).toLocaleString('vi-VN',{maximumFractionDigits:4}):String(v);
 const td=(tr,value)=>{let c=tr.insertCell();c.textContent=value??'—';return c};
 const url=(year,agency,week)=>'/api/v33/plans?year='+year+'&agency='+encodeURIComponent(agency)+'&week='+week;
 function summary(){
   const rows=loadedRows.filter(r=>r.target!=null),met=rows.filter(r=>['met','exceeded'].includes(r.status)).length;
   $('plan-summary').textContent='Có kế hoạch: '+rows.length+' · Đạt/vượt: '+met+' · Chưa đạt: '+rows.filter(r=>r.status==='not_met').length+' · Chưa đủ cơ sở đánh giá: '+rows.filter(r=>!['met','exceeded','not_met'].includes(r.status)).length+' · Chưa có kế hoạch: '+(loadedRows.length-rows.length);
 }
 function filter(){const q=f.value.trim().toLocaleLowerCase('vi');for(const tr of tbody.rows)tr.hidden=!tr.dataset.search.includes(q)}
 function paint(r,cells){
   cells.saved.textContent=fmt(r.target);
   cells.actual.textContent=fmt(r.actual);
   cells.percent.textContent=r.percent==null?'—':fmt(r.percent)+'%';
   cells.remaining.textContent=r.remaining==null?'—':fmt(r.remaining)+(r.direction==='lower'?' vượt ngưỡng':'');
   cells.status.textContent=labels[r.status]||'Chưa đánh giá';
   cells.status.style.color=['met','exceeded'].includes(r.status)?'#166534':r.status==='not_met'?'#92400e':'';
   cells.last.textContent=r.last_week==null?'—':'Tuần '+r.last_week;
   cells.last.title='Số tuần cơ quan đã duyệt trong phạm vi chọn: '+r.approved_weeks;
 }
 async function load(){
   const g=++generation,year=Number(y.value),agency=a.value,week=Number(w.value);
   tbody.replaceChildren();$('plan-summary').textContent='Đang tải...';loadedRows=[];
   const data=await req(url(year,agency,week));
   if(g!==generation)return;
   loadedRows=data.rows;
   for(const fmt of ['xlsx','docx'])$('export-'+fmt).href='/api/v33/plans/export?year='+year+'&week='+week+'&agency='+encodeURIComponent(agency)+'&fmt='+fmt;
   for(const r of data.rows){
     const tr=tbody.insertRow();tr.dataset.search=(r.code+' '+r.name+' '+r.agency+' '+(names[r.agency]||'')).toLocaleLowerCase('vi');
     const name=td(tr,r.code+' – '+r.name+' ('+r.unit+')');
     if(!agency){const small=document.createElement('small');small.style.display='block';small.textContent=names[r.agency]||r.agency;name.append(small)}
     const cells={};for(const k of ['saved','actual','percent','remaining','status','last'])cells[k]=td(tr,'—');paint(r,cells);
     if(!data.can_edit)continue;
     let expected=r.target;
     const input=document.createElement('input');input.value=r.target??'';input.inputMode='decimal';input.setAttribute('aria-label',r.name+' kế hoạch');tr.insertCell().append(input);
     const button=document.createElement('button');button.type='button';button.className='btn';button.textContent='Lưu';tr.insertCell().append(button);
     button.onclick=async()=>{
       if(busy||g!==generation||year!==Number(y.value)||agency!==a.value||week!==Number(w.value))return;
       if(!input.value.trim()){msg('Ô trống không xóa kế hoạch đã lưu.');return}
       if(!confirm('Cập nhật kế hoạch '+r.name+': '+(expected??'Chưa có')+' → '+input.value+'?'))return;
       busy=true;button.disabled=true;input.disabled=true;y.disabled=true;a.disabled=true;w.disabled=true;$('load').disabled=true;
       try{
         await req('/api/v33/plans','POST',{year,code:r.code,expected,value:input.value,confirm:true});
         const fresh=await req(url(year,agency,week));
         const row=fresh.rows.find(x=>x.code===r.code);
         if(!row)throw Error('Không tìm thấy chỉ tiêu sau cập nhật');
         expected=row.target;input.value=expected??'';paint(row,cells);loadedRows=loadedRows.map(x=>x.code===row.code?row:x);summary();clearHistory();msg('Đã cập nhật: '+r.name);
       }catch(e){msg(e.message,true)}
       finally{busy=false;button.disabled=false;input.disabled=false;y.disabled=false;a.disabled=SESSION.role==='editor';w.disabled=false;$('load').disabled=false}
     };
   }
   summary();filter();
 }
 const reload=()=>load().catch(e=>{$('plan-summary').textContent='Chưa tải được dữ liệu';msg(e.message,true)});
 const cy=$('compare-year'),cr=$('compare-rows'),cn=$('compare-note'),cb=$('compare-load');
 cy.innerHTML=years(Number(y.value)>2025?Number(y.value)-1:2026);
 let compareGeneration=0;
 function clearComparison(){
   ++compareGeneration;cr.replaceChildren();cn.textContent='Chọn năm đối chiếu và bấm So sánh cùng kỳ.';
   cb.disabled=false;
 }
 function updateCompareYears(){
   const old=cy.value;
   cy.replaceChildren(...[2025,2026,2027,2028,2029,2030].filter(n=>n!==Number(y.value)).map(n=>new Option(String(n),String(n))));
   cy.value=[...cy.options].some(o=>o.value===old)?old:String(Number(y.value)>2025?Number(y.value)-1:2026);
 }
 async function compare(){
   const g=++compareGeneration,year=Number(y.value),week=Number(w.value),other=Number(cy.value),agency=a.value;
   cr.replaceChildren();cn.textContent='Đang tải...';cb.disabled=true;
   try{
     const data=await req('/api/v33/plans/compare?year='+year+'&compare_year='+other+'&week='+week+'&agency='+encodeURIComponent(agency));
     if(g!==compareGeneration)return;
     for(const r of data.rows){
       const tr=cr.insertRow();
       td(tr,r.code+' – '+r.name+' ('+r.unit+') · '+(names[r.agency]||r.agency));
       td(tr,fmt(r.current));td(tr,fmt(r.previous));
       td(tr,fmt(r.delta)+(r.delta!=null&&r.unit==='%'?' điểm %':''));
       td(tr,r.rate==null?'—':fmt(r.rate)+'%');
       td(tr,(r.coverage_warning?'Cần kiểm tra: ':'')+year+' '+r.current_approved_weeks+'/'+week+' tuần duyệt; '+other+' '+r.previous_approved_weeks+'/'+week+' tuần duyệt; kỳ gần nhất '+(r.current_last_week??'—')+' / '+(r.previous_last_week??'—'));
     }
     cn.textContent='Năm '+year+' so với '+other+' – đến tuần '+week+'. '+data.note;
   }catch(e){if(g===compareGeneration)cn.textContent=e.message}
   finally{if(g===compareGeneration)cb.disabled=false}
 }
 const hr=$('history-rows'),hn=$('history-note'),hm=$('history-more'),hl=$('history-load');
 let historyGeneration=0,nextHistory=null;
 function clearHistory(){
   ++historyGeneration;nextHistory=null;hr.replaceChildren();hm.hidden=true;hl.disabled=false;hm.disabled=false;
   hn.textContent='Bấm Xem lịch sử để tra cứu các lần điều chỉnh.';
 }
 async function loadHistory(more=false){
   if(more&&!nextHistory)return;
   const g=++historyGeneration,year=Number(y.value),agency=a.value,cursor=more?nextHistory:0;
   if(!more)hr.replaceChildren();
   hl.disabled=hm.disabled=true;hn.textContent='Đang tải lịch sử...';
   try{
     const data=await req('/api/v33/plans/history?year='+year+'&agency='+encodeURIComponent(agency)+'&before_id='+cursor);
     if(g!==historyGeneration)return;
     for(const r of data.rows){
       const tr=hr.insertRow();
       td(tr,new Date(r.created).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}));td(tr,names[r.agency]||r.agency);
       td(tr,r.code+' – '+r.name);td(tr,fmt(r.before));td(tr,fmt(r.after));td(tr,r.actor);
     }
     nextHistory=data.next_before_id;hm.hidden=!nextHistory;hn.textContent='Năm '+year+' · '+hr.rows.length+' lần điều chỉnh'+(nextHistory?' (còn dữ liệu)':'');
   }catch(e){if(g===historyGeneration)hn.textContent=e.message}
   finally{if(g===historyGeneration)hl.disabled=hm.disabled=false}
 }
 hl.onclick=()=>loadHistory();hm.onclick=()=>loadHistory(true);
 updateCompareYears();clearComparison();clearHistory();
 cy.onchange=clearComparison;cb.onclick=compare;
 y.onchange=()=>{updateCompareYears();clearComparison();clearHistory();reload()};a.onchange=w.onchange=()=>{clearComparison();clearHistory();reload()};$('load').onclick=()=>{clearComparison();clearHistory();reload()};f.oninput=filter;await reload();
})().catch(e=>msg(e.message,true));
