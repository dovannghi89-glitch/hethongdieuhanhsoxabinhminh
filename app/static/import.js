
(async()=>{
 await identify();
 const periodFields=id=>{const p=document.getElementById(id+'Period'),i=document.getElementById(id+'Index');const update=()=>{const n={all:1,year:1,week:52,month:12,quarter:4}[p.value];i.replaceChildren(...Array.from({length:n},(_,k)=>new Option(k+1,k+1)));i.disabled=n===1};p.onchange=update;update();return ()=>({period:p.value,period_index:i.value})};
 const agencyScope=periodFields('agencyImport'),totalScope=periodFields('totalImport');
 const appendScope=(form,scope)=>Object.entries(scope).forEach(([k,v])=>form.append(k,v));
 if(!['admin','editor'].includes(SESSION.role)){location.href='/bang-dieu-hanh';return}
 document.querySelector('#admin-panel').style.display=SESSION.role==='admin'?'block':'none';
 document.querySelector('#review-link').style.display=SESSION.role==='admin'?'':'none';
 const r=await fetch('/api/excel-agencies',{credentials:'same-origin'});if(!r.ok)throw Error('Không tải được danh mục đơn vị');
 const info=await r.json(),choice=document.querySelector('#agency');
 for(const a of info.agencies){let op=document.createElement('option');op.value=a.code;op.textContent=a.name;choice.appendChild(op)}
 const templateYear=document.querySelector('#template-year');
 const vnYear=Number(new Intl.DateTimeFormat('en',{year:'numeric',timeZone:'Asia/Ho_Chi_Minh'}).format(new Date()));
 templateYear.innerHTML=years(Math.max(2025,Math.min(2030,vnYear)));
 function updateDownload(){
   const url='/api/mau-excel-don-vi?agency='+encodeURIComponent(choice.value)+'&year='+encodeURIComponent(templateYear.value);
   document.querySelector('#template').href=url+'&include_data=false';
   document.querySelector('#template-data').href=url+'&include_data=true';
 }
 choice.onchange=updateDownload;templateYear.onchange=updateDownload;updateDownload();
 if(SESSION.role==='admin'){
   const ay=document.querySelector('#aggregate-year');ay.innerHTML=years(Math.max(2025,Math.min(2030,vnYear)));
   const updateAggregate=()=>{
     const url='/api/v3/aggregate-template?year='+encodeURIComponent(ay.value);
     document.querySelector('#aggregate-blank').href=url+'&include_data=false';
     document.querySelector('#aggregate-data').href=url+'&include_data=true';
   };
   ay.onchange=updateAggregate;updateAggregate();
 }
 document.querySelector('#upload-agency').onsubmit=async ev=>{
  ev.preventDefault(); const file=document.querySelector('#agency-file').files[0];if(!file)return;
  if(file.size>10*1024*1024){msg('Tệp Excel lớn hơn 10 MB',true);return}
  const selectedScope=agencyScope();let fd=new FormData();appendScope(fd,selectedScope);fd.append('file',file);fd.append('action','preview');
  const btn=ev.target.querySelector('button');btn.disabled=true;msg('Đang kiểm tra biểu Excel và số liệu các tuần...');
  try{
   let res=await fetch('/api/import-don-vi',{method:'POST',headers:{'X-CSRF-Token':SESSION.csrf},body:fd,credentials:'same-origin'});
   let data=await res.json();if(!res.ok)throw Error(data.detail||'Không đọc được Excel');
   msg(`Đơn vị ${data.agency} – năm ${data.year}: ${data.changed_cells} ô mới/thay đổi, ${data.unchanged_cells} ô đã có giữ nguyên, ${data.affected_weeks.length} tuần cần cập nhật. Có ${data.overwrite_cells} ô sẽ thay giá trị cũ.`);
   let area=document.querySelector('#preview');area.replaceChildren();
   if(!data.changed_cells&&!data.targets_changed){area.textContent='Không có thay đổi để nạp.';return}
   if(data.targets_changed){
     const p=document.createElement('p');p.textContent=data.targets_changed+' chỉ tiêu kế hoạch năm sẽ cập nhật (áp dụng cho cả năm, không phụ thuộc kỳ lọc).';area.append(p);
     const ul=document.createElement('ul');for(const t of data.target_conflicts||[]){const li=document.createElement('li');li.textContent=t.code+': '+(t.old??'Chưa có')+' → '+t.new;ul.append(li)}area.append(ul);
   }
   let confirm=document.createElement('button');confirm.className='btn gold';confirm.textContent='XÁC NHẬN NẠP '+data.changed_cells+' Ô DỮ LIỆU VÀ '+(data.targets_changed||0)+' KẾ HOẠCH';
   area.appendChild(confirm);
   confirm.onclick=async()=>{
    if(data.overwrite_cells&&!window.confirm(`Có ${data.overwrite_cells} ô đã lưu sẽ được thay đổi. Anh/chị xác nhận?`))return;
    if(data.targets_changed&&!window.confirm('Xác nhận thay đổi '+data.targets_changed+' chỉ tiêu kế hoạch năm?'))return;
    let send=new FormData();if(data.targets_changed)send.append('confirm_plans','yes');appendScope(send,selectedScope);send.append('file',file);send.append('action','commit');send.append('confirm','yes');send.append('preview_token',data.preview_token);
    confirm.disabled=true;
    try{let response=await fetch('/api/import-don-vi',{method:'POST',headers:{'X-CSRF-Token':SESSION.csrf},body:send,credentials:'same-origin'});let j=await response.json();if(!response.ok)throw Error(j.detail||'Nạp lỗi');msg(j.message+' – '+j.changed_cells+' ô; '+j.affected_weeks.length+' tuần.');area.replaceChildren();}
    catch(e){msg(e.message,true)}finally{confirm.disabled=false}
   };
  }catch(e){msg(e.message,true);document.querySelector('#preview').replaceChildren()}finally{btn.disabled=false}
 };
 const adminForm=document.querySelector('#upload');
 adminForm.onsubmit=async e=>{
  e.preventDefault();let file=document.querySelector('#file').files[0];if(!file)return;
  const btn=e.target.querySelector('button');btn.disabled=true;
  let previewToken='';const selectedScope=totalScope();
  const fetchImport=async action=>{
    let form=new FormData();appendScope(form,selectedScope);form.append('file',file);form.append('action',action);if(action==='commit'){form.append('confirm','yes');form.append('preview_token',previewToken);}
    let r=await fetch('/api/import-xlsx',{method:'POST',headers:{'X-CSRF-Token':SESSION.csrf},body:form,credentials:'same-origin'});
    let j=await r.json();if(!r.ok)throw Error(j.detail||'Lỗi nạp file');return j;
  };
  msg('Đang kiểm tra file Excel tổng hợp...');
  try{
    let p=await fetchImport('preview');previewToken=p.preview_token;
    const yes=window.confirm(`Xác nhận công bố Excel năm ${p.year}, tuần ${p.week}: ${p.changed_cells} ô thay đổi, ${p.reports} kỳ/đơn vị được duyệt. Có ${p.overwrite_cells} ô sẽ ghi đè dữ liệu cũ, ${p.targets_changed} chỉ tiêu kế hoạch thay đổi. Tiếp tục?`);
    if(!yes){msg('Đã hủy trước khi ghi dữ liệu');return}
    let j=await fetchImport('commit');msg(j.message);
  }catch(ex){msg(ex.message,true)}finally{btn.disabled=false}
 };
})().catch(e=>msg(e.message,true));
