'use strict';
(()=>{
const $=id=>document.getElementById(id);
const count={year:1,week:52,month:12,quarter:4,half:1,nine:1};
function sync(){const n=count[$('period').value];$('index').replaceChildren(...Array.from({length:n},(_,i)=>new Option(String(i+1),String(i+1))));}
function layout(){const whole=$('layout').querySelector('option[value="whole"]');if(whole){whole.disabled=$('agency').value!=='all'||$('status').value!=='approved'||$('agency').options.length<=2;if(whole.disabled&&$('layout').value==='whole')$('layout').value='agency';}}
$('period').addEventListener('change',sync);
$('agency').addEventListener('change',layout);
$('status').addEventListener('change',layout);
async function init(){
 const r=await fetch('/api/v3/excel-options');if(!r.ok)throw Error('Cần đăng nhập hoặc đổi mật khẩu.');
 const d=await r.json();$('agency').replaceChildren(...(d.agencies.length>1?[new Option('Tất cả cơ quan','all')]:[]),...d.agencies.map(a=>new Option(a.name,a.code)));
 $('year').replaceChildren(...d.years.map(y=>new Option(String(y),String(y))));$('year').value=String(d.years.includes(new Date().getFullYear())?new Date().getFullYear():d.years[0]);
 $('layout').replaceChildren(...Object.entries(d.formats).map(([k,v])=>new Option(v,k)));
 if(d.role==='viewer'){$('status').replaceChildren(new Option('Đã duyệt','approved'));}
 sync();layout();$('download').disabled=false;
}
$('exportForm').addEventListener('submit',async e=>{
 e.preventDefault();$('download').disabled=true;$('notice').textContent='Đang tạo tệp Excel…';
 try{
 const q=new URLSearchParams(new FormData(e.target));const r=await fetch('/api/v3/export-xlsx?'+q);
 if(!r.ok){const j=await r.json().catch(()=>({}));throw Error(typeof j.detail==='string'?j.detail:'Không xuất được báo cáo');}
 const blob=await r.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=(r.headers.get('Content-Disposition')||'').match(/filename="([^"]+)"/)?.[1]||'Binh_Minh.xlsx';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);$('notice').textContent='Đã tạo tệp Excel.';
 }catch(err){$('notice').textContent=err.message;}finally{$('download').disabled=false;}
});
init().catch(e=>$('notice').textContent=e.message);
})();