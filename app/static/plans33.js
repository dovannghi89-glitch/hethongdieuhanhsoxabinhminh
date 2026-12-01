(async()=>{
 await identify();
 const $=id=>document.getElementById(id),y=$('year'),a=$('agency'),f=$('filter'),tbody=$('rows');
 const vnYear=Number(new Intl.DateTimeFormat('en',{year:'numeric',timeZone:'Asia/Ho_Chi_Minh'}).format(new Date()));
 y.innerHTML=years(Math.min(2030,Math.max(2025,vnYear)));
 const list=await req('/api/excel-agencies');
 if(SESSION.role==='admin')a.add(new Option('Tất cả cơ quan',''));
 for(const unit of list.agencies)a.add(new Option(unit.name,unit.code));
 a.disabled=SESSION.role!=='admin';
 let generation=0, busy=false;
 const labels={draft:'Nháp',submitted:'Chờ duyệt',approved:'Đã duyệt',rejected:'Trả lại'};
 const td=(tr,value)=>{let c=tr.insertCell();c.textContent=value??'—';return c};
 const field=(tr,value,readOnly,label)=>{let c=tr.insertCell(),i=document.createElement('input');i.value=value??'';i.readOnly=readOnly;i.setAttribute('aria-label',label);c.append(i);return i};
 async function load(){
   const g=++generation, year=Number(y.value), agency=a.value;
   tbody.replaceChildren();
   const data=await req('/api/v33/plans?year='+year+'&agency='+encodeURIComponent(agency));
   if(g!==generation)return;
   for(const r of data.rows){
     let p=r.proposal,st=p?.status||(r.approved!=null?'approved':'new'),editable=['new','draft','rejected'].includes(st);
     const tr=tbody.insertRow();tr.dataset.search=(r.code+' '+r.name+' '+r.agency).toLocaleLowerCase('vi');
     td(tr,r.code+' – '+r.name+' ('+r.unit+')');td(tr,r.approved);
     const v=field(tr,p?.value??r.approved,!editable,r.name+' kế hoạch');
     v.inputMode='decimal';
     const b=field(tr,p?.basis,!editable,r.name+' căn cứ');
     td(tr,labels[st]||'Chưa nhập');
     const n=field(tr,p?.note,false,r.name+' ghi chú');
     const actions=tr.insertCell();
     const btn=(label,action)=>{
       const x=document.createElement('button');x.type='button';x.className='btn';x.textContent=label;actions.append(x);
       x.onclick=async()=>{
         if(busy||g!==generation||year!==Number(y.value)||agency!==a.value)return;
         if(['approve','reopen','reject'].includes(action)&&!confirm(label+' – '+r.name+'?'))return;
         busy=true;x.disabled=true;y.disabled=true;a.disabled=true;$('load').disabled=true;
         try{
           await req('/api/v33/plans','POST',{year,code:r.code,version:p?.version??0,action,value:v.value,basis:b.value,note:n.value});
           msg('Đã lưu: '+r.name);await load();
         }catch(e){msg(e.message,true)}
         finally{busy=false;x.disabled=false;y.disabled=false;a.disabled=SESSION.role!=='admin';$('load').disabled=false}
       };
     };
     if(editable){btn('Lưu nháp','draft');btn('Gửi duyệt','submit')}
     if(SESSION.role==='admin'){
       if(st==='submitted'){btn('Duyệt','approve');btn('Trả lại','reject')}
       if(st==='approved')btn('Mở điều chỉnh','reopen');
     }
   }
   filter();
 }
 function filter(){let q=f.value.trim().toLocaleLowerCase('vi');for(const tr of tbody.rows)tr.hidden=!tr.dataset.search.includes(q)}
 const reload=()=>load().catch(e=>msg(e.message,true));
 y.onchange=reload;a.onchange=reload;$('load').onclick=reload;f.oninput=filter;await load();
})().catch(e=>msg(e.message,true));
