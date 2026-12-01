(async()=>{
 await identify();
 const $=id=>document.getElementById(id),y=$('year'),a=$('agency'),f=$('filter'),tbody=$('rows');
 const vnYear=Number(new Intl.DateTimeFormat('en',{year:'numeric',timeZone:'Asia/Ho_Chi_Minh'}).format(new Date()));
 y.innerHTML=years(Math.min(2030,Math.max(2025,vnYear)));
 const list=await req('/api/excel-agencies');
 if(SESSION.role==='admin')a.add(new Option('Tất cả cơ quan',''));
 for(const unit of list.agencies)a.add(new Option(unit.name,unit.code));
 a.disabled=SESSION.role!=='admin';
 let generation=0,busy=false;
 const td=(tr,value)=>{let c=tr.insertCell();c.textContent=value??'—';return c};
 function filter(){const q=f.value.trim().toLocaleLowerCase('vi');for(const tr of tbody.rows)tr.hidden=!tr.dataset.search.includes(q)}
 async function load(){
   const g=++generation,year=Number(y.value),agency=a.value;
   tbody.replaceChildren();
   const data=await req('/api/v33/plans?year='+year+'&agency='+encodeURIComponent(agency));
   if(g!==generation)return;
   for(const r of data.rows){
     const tr=tbody.insertRow();tr.dataset.search=(r.code+' '+r.name+' '+r.agency).toLocaleLowerCase('vi');
     td(tr,r.code+' – '+r.name+' ('+r.unit+')');
     const saved=td(tr,r.target);
     let expected=r.target;
     const input=document.createElement('input');input.value=r.target??'';input.inputMode='decimal';input.setAttribute('aria-label',r.name+' kế hoạch');tr.insertCell().append(input);
     const button=document.createElement('button');button.type='button';button.className='btn';button.textContent='Lưu';tr.insertCell().append(button);
     button.onclick=async()=>{
       if(busy||g!==generation||year!==Number(y.value)||agency!==a.value)return;
       if(!input.value.trim()){msg('Ô trống không xóa kế hoạch đã lưu.');return}
       if(!confirm('Cập nhật kế hoạch '+r.name+': '+(expected??'Chưa có')+' → '+input.value+'?'))return;
       busy=true;button.disabled=true;input.disabled=true;y.disabled=true;a.disabled=true;$('load').disabled=true;
       try{
         await req('/api/v33/plans','POST',{year,code:r.code,expected,value:input.value,confirm:true});
         const fresh=await req('/api/v33/plans?year='+year+'&agency='+encodeURIComponent(agency));
         const row=fresh.rows.find(x=>x.code===r.code);
         if(!row)throw Error('Không tìm thấy chỉ tiêu sau cập nhật');
         expected=row.target;saved.textContent=expected??'—';input.value=expected??'';msg('Đã cập nhật: '+r.name);
       }catch(e){msg(e.message,true)}
       finally{busy=false;button.disabled=false;input.disabled=false;y.disabled=false;a.disabled=SESSION.role!=='admin';$('load').disabled=false}
     };
   }
   filter();
 }
 const reload=()=>load().catch(e=>msg(e.message,true));
 y.onchange=reload;a.onchange=reload;$('load').onclick=reload;f.oninput=filter;await load();
})().catch(e=>msg(e.message,true));
