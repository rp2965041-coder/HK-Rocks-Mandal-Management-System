const app=document.getElementById('app'), yearSel=document.getElementById('year');
const current=new Date().getFullYear();for(let y=current-5;y<=current+5;y++){yearSel.add(new Option(y,y,y===current,y===current))}
let module='overview'; window.render=render;
const api=async(url,opt={})=>{let r=await fetch(url,opt);let j=await r.json();if(!r.ok)throw new Error(j.message||j.error||'Request failed');return j}
yearSel.onchange=async()=>{await api('/api/year',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({year:+yearSel.value})});render()}
document.querySelectorAll('[data-module]').forEach(b=>b.onclick=()=>{module=b.dataset.module;render()});
const labels={members:'Members',contributions:'Contributions',expenditures:'Expenditure',events:'Events',polls:'Polls',gallery:'Gallery',history:'History',announcements:'Announcements',meetings:'Meetings',suggestions:'Suggestions',budgets:'Budgets',vendors:'Vendors',documents:'Documents'};
function canFinance(){return ['President','Treasurer'].includes(USER.role)} function canMembers(){return canFinance()}
function esc(x){return String(x??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]))}
async function render(){
 try{
  if(module==='overview')return overview(); if(module==='audit')return audit(); if(module==='settings')return settings(); if(module==='users')return usersModule(); if(module==='password')return passwordModule();
  let rows=await api(`/api/${module}?year=${yearSel.value}`); let title=labels[module]||module;
  let addAllowed=({members:canMembers(),contributions:canFinance(),expenditures:canFinance(),events:['President','Treasurer','Secretary'].includes(USER.role),polls:['President','Treasurer','Secretary'].includes(USER.role),gallery:['President','Treasurer','Secretary'].includes(USER.role),history:['President','Treasurer','Secretary'].includes(USER.role),announcements:['President','Treasurer','Secretary'].includes(USER.role),meetings:['President','Treasurer','Secretary'].includes(USER.role),suggestions:true,budgets:canFinance(),vendors:canFinance(),documents:canFinance()})[module];
  app.innerHTML=`<div class="toolbar"><h2>${title} · ${yearSel.value}</h2>${addAllowed?`<button id="add">+ Add ${title.slice(0,-1)}</button>`:''}</div>${table(rows,module,addAllowed)}`;
  if(addAllowed)document.getElementById('add').onclick=()=>openForm(module);
  app.querySelectorAll('.edit').forEach(b=>b.onclick=()=>openForm(module,JSON.parse(decodeURIComponent(b.dataset.row))));
  app.querySelectorAll('.del').forEach(b=>b.onclick=()=>removeRow(module,b.dataset.id));
 }catch(e){app.innerHTML=`<div class="alert">${esc(e.message)}</div>`}
}
function table(rows,mod,editable){if(!rows.length)return `<div class="empty">No ${labels[mod]?.toLowerCase()||mod} records added yet.</div>`;let cols=Object.keys(rows[0]).filter(k=>!['id','year','deleted','created_at','uploaded_at','created_by','uploaded_by','voided','password_hash'].includes(k)).slice(0,9);return `<div class="table-wrap"><table class="data-table"><thead><tr>${cols.map(c=>`<th>${c}</th>`).join('')}<th>Action</th></tr></thead><tbody>${rows.map(r=>`<tr>${cols.map(c=>`<td>${esc(r[c])}</td>`).join('')}<td>${editable?`<button class="edit" data-row="${encodeURIComponent(JSON.stringify(r))}">Edit</button> <button class="del danger" data-id="${r.id}">${['contributions','expenditures'].includes(mod)?'Void':'Delete'}</button>`:''}</td></tr>`).join('')}</tbody></table></div>`}
const fields={
 members:['member_code','full_name','mobile','address','area','occupation','role','status','notes','is_public','profile_photo'],
 contributions:['member_name','amount','payment_status','payment_date','payment_type','transaction_id','receipt_no','notes'],
 expenditures:['expense_date','category','description','amount','vendor','paid_by','payment_type','bill_no','transaction_id','notes','bill_file'],
 events:['name','event_date','start_time','end_time','location','description','responsible','category','status','image','notes'],
 polls:['question','description','options','start_date','end_date','status'],
 gallery:['title','caption','category','media_type','file'],
 history:['year','title','description','achievement','important_event','media'],
 announcements:['title','description','announce_date','priority','attachment'],
 meetings:['meeting_date','meeting_time','location','participants','agenda','discussion','decisions','notes','attachments'],
 suggestions:['title','description','status'],budgets:['category','budget_amount'],vendors:['name','category','mobile','address','notes'],documents:['title','category','file']
};
function fieldLabel(name){
 const labelsMap={member_code:'Member Code',full_name:'Full Name',mobile:'Mobile',address:'Address',area:'Area',occupation:'Occupation',
 role:'Role',status:'Status',notes:'Notes',is_public:'Public profile',profile_photo:'Profile Photo',member_name:'Member Name',
 amount:'Amount',payment_status:'Status',payment_date:'Payment Date',payment_type:'Payment Type',transaction_id:'Transaction ID',
 receipt_no:'Receipt No.',expense_date:'Expense Date',category:'Category',description:'Description',vendor:'Vendor',
 paid_by:'Paid By',bill_no:'Bill No.',bill_file:'Bill File',mandal_name:'Mandal Name',short_name:'Short Name',
 festival_date:'Festival Date',target:'Target',contact:'Contact',email:'Email',logo:'Logo'};
 return tr(labelsMap[name]||name.replaceAll('_',' '));
}
function input(name,val=''){
 let type=(name.includes('date')?'date':name.includes('amount')?'number':'text');
 if(['address','description','notes','discussion','decisions','agenda'].includes(name))
   return `<label class="full">${fieldLabel(name)}<textarea name="${name}">${esc(val)}</textarea></label>`;
 if(name==='logo')
   return `<label class="full logo-picker">${fieldLabel(name)}<div class="file-picker-note">🖼️ ${tr('Choose image from gallery or browser')}</div><input type="file" name="logo" accept="image/*"><small>${val?`Current logo: ${esc(val)}`:'No logo selected'}</small></label>`;
 if(['profile_photo','bill_file','image','file','attachment','attachments'].includes(name))
   return `<label>${fieldLabel(name)}<input type="file" accept="image/*,.pdf,.doc,.docx" name="${name==='profile_photo'?'profile_photo':name==='bill_file'?'bill_file':name==='image'?'image':name==='attachments'?'file':name}"></label>`;
 if(name==='role')return `<label>${fieldLabel(name)}<select name="role">${['General Member','Volunteer','Committee Member','Treasurer','Secretary','President','Event Coordinator','Decoration Coordinator','Sound Coordinator','Other'].map(x=>`<option ${val===x?'selected':''}>${x}</option>`).join('')}</select></label>`;
 if(name==='payment_type')return `<label>${fieldLabel(name)}<select name="payment_type">${['Cash','UPI','Bank Transfer','Cheque','Other'].map(x=>`<option ${val===x?'selected':''}>${x}</option>`).join('')}</select></label>`;
 if(name==='payment_status')return `<label>${fieldLabel(name)}<select name="payment_status">${['Paid','Partially Paid','Pending'].map(x=>`<option ${val===x?'selected':''}>${x}</option>`).join('')}</select></label>`;
 if(name==='is_public')return `<label>${fieldLabel(name)}<select name="is_public"><option value="0">No</option><option value="1" ${String(val)==='1'?'selected':''}>Yes</option></select></label>`;
 return `<label>${fieldLabel(name)}<input type="${type}" step="${type==='number'?'0.01':''}" name="${name}" value="${esc(val)}"></label>`;
}
function closeModal(){document.querySelector('.modal')?.remove();}
function openForm(mod,row=null){
 let fs=fields[mod]||[];
 app.insertAdjacentHTML('beforeend',`<div class="modal"><div class="modal-box">
 <div class="modal-header"><button type="button" class="modal-back" id="modalBack">← ${tr('Back')}</button><h2>${tr(row?'Edit':'Add')} ${tr(labels[mod])}</h2><button type="button" class="modal-close" id="cancel">×</button></div>
 <form id="form" enctype="multipart/form-data"><div class="form-grid">${fs.map(f=>input(f,row?.[f]??'')).join('')}${row&&['members','contributions','expenditures'].includes(mod)?`<label class="full">Reason for Change<textarea name="reason" required></textarea></label>`:''}</div>
 <div class="modal-actions"><button>${tr('Save')}</button><button type="button" id="cancel2">${tr('Cancel')}</button></div></form></div></div>`);
 document.getElementById('cancel').onclick=closeModal; document.getElementById('cancel2').onclick=closeModal; document.getElementById('modalBack').onclick=closeModal;
 document.getElementById('form').onsubmit=async e=>{e.preventDefault();let fd=new FormData(e.target);try{let url=`/api/${mod}${row?'/'+row.id:''}?year=${yearSel.value}`,opt={method:row?'PUT':'POST',body:fd};await api(url,opt);closeModal();render()}catch(err){alert(err.message)}}
}
async function removeRow(mod,id){let reason='';if(['contributions','expenditures'].includes(mod)){reason=prompt('Reason for voiding this official record:')||'';if(!reason)return}if(!confirm('Are you sure?'))return;let fd=new FormData();if(reason)fd.append('reason',reason);try{await api(`/api/${mod}/${id}?year=${yearSel.value}`,{method:'DELETE',body:fd});render()}catch(e){alert(e.message)}}
async function overview(){let d=await api(`/api/dashboard?year=${yearSel.value}`);let s=d.summary;app.innerHTML=`<h2>Financial Dashboard · ${yearSel.value}</h2><div class="cards">${[['Total Members',s.members],['Contribution Collected','₹'+s.contribution],['Pending','₹'+s.pending],['Expenditure','₹'+s.expenditure],['Remaining Balance','₹'+s.balance],['Contributors',s.contributors],['Expense Records',s.expense_records],['Target Progress',s.progress.toFixed(1)+'%']].map(x=>`<div>${x[0]}<strong>${x[1]}</strong></div>`).join('')}</div><div class="chartbox"><canvas id="chart1"></canvas></div><div class="chartbox"><canvas id="chart2"></canvas></div>`;new Chart(document.getElementById('chart1'),{type:'doughnut',data:{labels:d.payment.map(x=>x.label||'Other'),datasets:[{data:d.payment.map(x=>x.value)}]}});new Chart(document.getElementById('chart2'),{type:'bar',data:{labels:d.categories.map(x=>x.label||'Other'),datasets:[{data:d.categories.map(x=>x.value)}]}})}
async function audit(){let rows=await api(`/api/audit?year=${yearSel.value}`);app.innerHTML='<h2>Audit Logs</h2>'+table(rows,'audit',false)}
async function settings(){
 let s=await api('/api/settings');
 if(USER.role!=='President'){app.innerHTML='<div class="empty">Only the President can modify Mandal settings.</div>';return}
 app.innerHTML=`<h2>${tr('Settings')}</h2><p class="muted">Only the President can modify Mandal settings.</p>
 <form id="setform" enctype="multipart/form-data"><div class="form-grid">${['mandal_name','short_name','festival_date','target','address','contact','email'].map(k=>input(k,s[k]||'')).join('')}
 ${input('logo',s.logo||'')}</div><div id="logoPreview">${s.logo?`<img src="/uploads/${encodeURIComponent(s.logo)}" class="logo-preview-img">`:''}</div><button>${tr('Save')} ${tr('Settings')}</button></form>`;
 const logoInput=document.querySelector('input[name="logo"]');
 logoInput.onchange=()=>{let f=logoInput.files?.[0]; if(f){let url=URL.createObjectURL(f);document.getElementById('logoPreview').innerHTML=`<img src="${url}" class="logo-preview-img">`;}}
 document.getElementById('setform').onsubmit=async e=>{e.preventDefault();let fd=new FormData(e.target);try{await api('/api/settings',{method:'POST',body:fd});alert('Saved successfully.');settings()}catch(x){alert(x.message)}}
}
render();
async function usersModule(){
 if(USER.role!=='President'){app.innerHTML='<div class="empty">Only the President can create login accounts. Other members can view permitted information but cannot change protected records.</div>';return}
 let rows=await api('/api/users');
 app.innerHTML=`<div class="toolbar"><h2>🔐 Login Accounts</h2><button id="newUser">+ Create Login</button></div>${table(rows,'users',false)}`;
 document.getElementById('newUser').onclick=()=>{
  app.insertAdjacentHTML('beforeend',`<div class="modal"><div class="modal-box"><h2>Create Login Account</h2><form id="uf"><div class="form-grid"><label>Full Name<input name="full_name" required></label><label>Username<input name="username" required></label><label>Password<input type="password" name="password" required></label><label>Role<select name="role">${['President','Treasurer','Secretary','Committee Member','General Member'].map(x=>`<option>${x}</option>`).join('')}</select></label></div><button>Create</button></form></div></div>`);
  document.getElementById('uf').onsubmit=async e=>{e.preventDefault();try{await api('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});document.querySelector('.modal').remove();usersModule()}catch(x){alert(x.message)}}
 }
}
function passwordModule(){
 app.innerHTML=`<h2>🔑 Change My Password</h2><p>Every logged-in user can change only their own password.</p><form id="pf"><input type="password" name="old_password" placeholder="Current password" required><input type="password" name="new_password" placeholder="New password" required><input type="password" name="confirm_password" placeholder="Confirm new password" required><button>Change Password</button></form>`;
 document.getElementById('pf').onsubmit=async e=>{e.preventDefault();try{await api('/api/change-password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});alert('Password changed successfully.');e.target.reset()}catch(x){alert(x.message)}}
}
