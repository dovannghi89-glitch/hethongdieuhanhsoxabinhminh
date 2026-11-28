const $=s=>document.querySelector(s);
const h=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function show(){
 const year=Number($('#year').value),week=Number($('#week').value),agency=$('#agency').value;
 const r=await fetch('/api/chi-tiet-co-quan?year='+year+'&week='+week+'&agency='+encodeURIComponent(agency),{credentials:'same-origin',cache:'no-store'});
 const data=await r.json();if(!r.ok){msg(data.detail||'Không đọc được số liệu',true);return}
 const rows=data.rows.filter(x=>!agency||x.agency===agency), count=rows.filter(x=>x.actual!==null&&x.actual!==undefined).length;
 $('#total').textContent=rows.length;$('#provided').textContent=count;$('#missing').textContent=rows.length-count;
 $('#proposed').textContent=rows.filter(x=>x.status==='DE_XUAT').length;
 $('#rows').innerHTML=rows.length?rows.map(x=>`<tr><td><b>${h(x.code)}</b></td><td><span class="small">${h(x.agency_name)} / ${h(x.group)}</span><div style="font-weight:650;line-height:1.45;margin-top:4px">${h(x.name)}</div>${x.status==='DE_XUAT'?'<span class="pill submitted" style="margin-top:4px">ĐỀ XUẤT – CẦN XÁC NHẬN</span>':''}</td><td>${h(x.unit)}</td><td>${h(x.rule)}</td><td style="font-weight:800;font-size:18px;color:${x.actual===null?'#b5cce2':'#bfffe7'}">${x.actual===null?'—':h(x.actual)}</td><td>${x.last_week?'T'+String(x.last_week).padStart(2,'0'):'Chưa có'}</td></tr>`).join(''):'<tr><td colspan="6">Không có chỉ tiêu được phân công</td></tr>';
}
(async()=>{
 await identify();
 $('#reviewLink').style.display=SESSION.role==='admin'?'':'none';
 for(let y=2025;y<=2030;y++)$('#year').add(new Option(String(y),String(y)));
 $('#year').value=String(new Date().getFullYear()).replace(/^(?!202[5-9]$|2030$).*$/, '2026');
 for(let w=1;w<=52;w++)$('#week').add(new Option('Tuần '+w,w));
 $('#week').value=52;
 const agency=SESSION.role==='editor'?(SESSION.agency||''):'';
 const r=await fetch('/api/chi-tiet-co-quan?year=2026&week=52&agency='+agency,{credentials:'same-origin'});
 const info=await r.json();if(!r.ok)throw Error(info.detail||'Không tải được danh mục');
 if(SESSION.role!=='editor')$('#agency').add(new Option('Tất cả cơ quan',''));
 for(const x of info.agencies)$('#agency').add(new Option(x.name,x.code));
 $('#agency').value=agency;
 $('#fetch').onclick=show;await show();
})().catch(e=>msg(e.message,true));
