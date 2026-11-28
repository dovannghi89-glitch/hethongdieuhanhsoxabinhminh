const $=s=>document.querySelector(s);
const h=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=x=>x===null||x===undefined?'Chưa đủ dữ liệu':Number(x).toLocaleString('vi-VN',{maximumFractionDigits:2});
const stat=(label,x)=>`<div class="stat">${h(label)}<b style="font-size:${x===null?'17':'26'}px">${h(n(x))}</b></div>`;
async function load(){
 let year=Number($('#year').value),week=Number($('#week').value);
 const response=await fetch(`/api/giao-duc-y-te-tong-hop?year=${year}&week=${week}`,{credentials:'same-origin',cache:'no-store'});
 const d=await response.json();if(!response.ok)throw Error(d.detail||'Không lấy được dữ liệu');
 let v=d.schools_summary;
 $('#schoolstats').innerHTML=stat('Số trường',v.so_truong)+stat('Học sinh/trẻ',v.hoc_sinh)+stat('Giáo viên',v.giao_vien)+stat('Giáo viên HĐLĐ',v.giao_vien_hop_dong)+stat('Viên chức giáo dục',v.vien_chuc)+stat('Nhân lực trực tiếp',v.nhan_su);
 $('#schools').innerHTML=d.schools.map(x=>`<tr><td>${h(x.name)}</td><td>${h(n(x.nhan_su))}</td><td>${h(n(x.giao_vien))}</td><td>${h(n(x.giao_vien_hop_dong))}</td><td>${h(n(x.hoc_sinh))}</td><td>${h(n(x.lop))}</td><td>${x.tuan_duyet_cuoi?'T'+String(x.tuan_duyet_cuoi).padStart(2,'0'):'Chưa có'}</td></tr>`).join('');
 let y=d.health;$('#healthstats').innerHTML=stat('Viên chức y tế',y.vien_chuc)+stat('Lao động hợp đồng',y.hop_dong)+stat('Tổng nhân lực trực tiếp',y.nhan_su)+stat('Bác sĩ viên chức',y.bac_si)+stat('Lượt khám lũy kế năm',y.luot_kham_luy_ke);
}
(async()=>{await identify();for(let y=2025;y<=2030;y++)$('#year').add(new Option(y,y));$('#year').value='2026';for(let w=1;w<=52;w++)$('#week').add(new Option('Tuần '+w,w));$('#week').value='52';$('#load').onclick=()=>load().catch(e=>msg(e.message,true));await load()})().catch(e=>msg(e.message,true));
