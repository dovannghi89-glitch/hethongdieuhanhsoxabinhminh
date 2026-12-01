(async()=>{
 await identify();
 const $=id=>document.getElementById(id);
 let data=null, editing=null,busy=false;
 const labels={overdue:'Quá hạn',today:'Hôm nay',soon:'Sắp đến hạn',open:'Trong hạn',done:'Đã hoàn thành'};
 function node(tag,txt,cls){const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;return e}
 function button(label,fn){const b=node('button',label,'btn ghost');b.type='button';b.onclick=fn;return b}
 function render(){
   $('counts').replaceChildren();
   for(const [key,label] of [['active','Đang xử lý'],['today','Hôm nay'],['soon','Sắp đến hạn'],['overdue','Quá hạn'],['done','Hoàn thành']]){
     const b=button('',()=>{$('filter').value=key;render()});b.className='reminder-count '+key;b.append(node('strong',data.counts[key]),node('span',label));$('counts').append(b);
   }
   const q=$('search').value.trim().toLocaleLowerCase('vi'),filter=$('filter').value;
   $('rows').replaceChildren();
   for(const r of data.rows){
     if(filter!=='all'&&(filter==='active'?r.status==='done':r.status!==filter))continue;
     if(q&&![r.title,r.source,r.agency_name,r.origin_name].join(' ').toLocaleLowerCase('vi').includes(q))continue;
     const item=node('article',null,'reminder-row '+r.status),left=node('div',null,'reminder-info'),right=node('div',null,'reminder-actions');
     left.append(node('strong',r.title),node('p',[r.source,r.agency_name].filter(Boolean).join(' · '),'small'),node('p','Hạn: '+r.due.split('-').reverse().join('/')+' · Giao bởi: '+r.origin_name,'small'));
     if(r.note)left.append(node('p',r.note,'small'));
     const label=r.status==='done'?'Hoàn thành '+r.completed.split('-').reverse().join('/'):r.days<0?'Quá hạn '+Math.abs(r.days)+' ngày':r.days===0?'Hôm nay':'Còn '+r.days+' ngày';
     right.append(node('strong',label,'reminder-status'));
     if(r.editable){
       if(r.status!=='done'){right.append(button('Sửa',()=>edit(r)),button('Hoàn thành',()=>act(r,'done')))}
       else right.append(button('Mở lại',()=>act(r,'reopen')));
     }
     item.append(left,right);$('rows').append(item);
   }
   if(!$('rows').children.length)$('rows').append(node('p','Không có việc phù hợp.','small'));
 }
 async function load(){data=await req('/api/v33/reminders');$('add').hidden=!data.can_write;const current=$('agency').value;$('agency').replaceChildren();for(const a of data.agencies)$('agency').add(new Option(a.name,a.code));if(current)$('agency').value=current;render()}
 function edit(r){editing=r||null;$('editor-title').textContent=r?'CHỈNH SỬA VIỆC':'THÊM VIỆC';for(const k of ['source','title','note'])$(k).value=r?.[k]||'';$('due').value=r?.due||data.today;$('agency').value=r?.agency||SESSION.agency||'VPDU';$('editor').hidden=false;$('editor').scrollIntoView({block:'start'});$('title').focus()}
 async function act(r,action){if(busy||!confirm(action==='done'?'Xác nhận hoàn thành việc này?':'Mở lại việc này?'))return;busy=true;try{await req('/api/v33/reminders','POST',{id:r.id,version:r.version,action});await load();msg('Đã cập nhật.')}catch(e){msg(e.message,true)}finally{busy=false}}
 $('add').onclick=()=>edit(null);$('cancel').onclick=()=>{$('editor').hidden=true;editing=null};
 $('filter').onchange=render;$('search').oninput=render;
 $('edit-form').onsubmit=async e=>{e.preventDefault();if(busy)return;busy=true;$('save').disabled=true;try{const body={action:'save',id:editing?.id??null,version:editing?.version??0};for(const k of ['source','title','agency','due','note'])body[k]=$(k).value;await req('/api/v33/reminders','POST',body);$('editor').hidden=true;editing=null;await load();msg('Đã lưu việc.')}catch(e){msg(e.message,true)}finally{busy=false;$('save').disabled=false}};
 await load();
 setInterval(()=>{if(!busy&&$('editor').hidden)load().catch(e=>msg(e.message,true))},60000);
})().catch(e=>msg(e.message,true));
