const $=s=>document.querySelector(s)
const paths={
dashboard:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
predictor:'M7 17h10a4 4 0 0 0 0-8H8 M5 14a3 3 0 1 0 .01 6A3 3 0 0 0 5 14 M8 6a3 3 0 1 0 .01 6A3 3 0 0 0 8 6',
assistant:'M10 4Q10 12 2 12Q10 12 10 21Q10 12 18 12Q10 12 10 4 M19 2v6 M16 5h6',
evaluation:'M4 3v17h17M9 16v-5m5 5V5m5 11V8',
mlops:'M2 12h5l3-8 4 16 3-8h5',
file:'M5 2h10l4 4v16H5z M14 2v6h5M9 12h6M9 16h6',
external:'M6 18 18 6M6 6h12v12',
clock:'M12 3a9 9 0 1 0 .01 0M12 7v6l4 2',
trend:'M3 17l6-6 4 4 8-9m-6 0h6v6',
data:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
swap:'M7 20V4l-4 4m14-4v16l4-4'}
const icon=(name,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
const pages={
dashboard:['Dashboard','Overview','NYC yellow taxi trip duration · Model performance and tools'],
predictor:['Predictor','Trip predictor','Estimate travel time between NYC taxi zones.'],
assistant:['Assistant','AI assistant','Search project documentation or request a validated estimate.'],
evaluation:['Evaluation','Model evaluation','Recorded results from two separate experiments.'],
mlops:['MLOps','MLOps','Candidate selection, service health and rollback evidence.']}
let data
$('nav').innerHTML=Object.entries(pages).map(([k,v])=>`<a href="#${k}"><i>${icon(k)}</i>${v[0]}</a>`).join('')
document.querySelectorAll('[data-icon]').forEach(i=>i.innerHTML=icon(i.dataset.icon))
function navigate(){
 const key=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'dashboard'
 $('h1').textContent=pages[key][1]
 $('#intro').textContent=pages[key][2]
 for(const k of Object.keys(pages)){
  $('#'+k).hidden=k!==key
  const link=$('nav a[href="#'+k+'"]')
  link.classList.toggle('active',k===key)
  if(k===key) link.setAttribute('aria-current','page');else link.removeAttribute('aria-current')
 }
 window.scrollTo(0,0)
 if(data&&key==='dashboard')chart()
}
window.onhashchange=navigate
navigate()
async function api(path,body){
 const res=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 const out=await res.json()
 if(!res.ok)throw Error(Array.isArray(out.detail)?out.detail.map(x=>x.msg).join(' '):out.detail||'Service unavailable')
 return out
}
async function health(){
 let ready=false
 try {ready=(await api('/ready')).status==='ready'} catch {}
 $('#health').textContent=ready?'API online':'API unavailable'
 $('#health').classList.toggle('ok',ready)
}
health()
setInterval(health,30000)
function chart(){
 const el=$('#plot'),w=el.clientWidth,h=el.clientHeight
 if(!w)return
 const metric=$('#metric').value
 const [model,base]=['selected','global_median'].map(k=>data.march[k].by_departure_hour.map(r=>r[metric]))
 const max=Math.ceil(Math.max(...model,...base)/5)*5
 const x=i=>36+i*(w-55)/23,y=v=>h-28-v*(h-42)/max
 const line=a=>a.map((v,i)=>(i?'L':'M')+x(i)+' '+y(v)).join(' ')
 const label=(a,b,t)=>`<text x="${a}" y="${b}" text-anchor="middle" font-size="12" fill="#6a7a95">${t}</text>`
 let grid=''
 for(let i=0;i<=5;i++){
  const v=max*i/5
  grid+=`<path d="M36 ${y(v)}H${w-18}" stroke="#dce4ee" stroke-dasharray="4 4"/>`+label(14,y(v)+4,v)
 }
 for(let i=0;i<24;i+=w<480?6:3)grid+=label(x(i),h-5,(i%12||12)+(i<12?'am':'pm'))
 el.innerHTML=`<svg width="${w}" height="${h}" role="img" aria-label="Prediction error in minutes by pickup hour"><defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="#547bfd" stop-opacity=".23"/><stop offset="1" stop-color="#547bfd" stop-opacity=".02"/></linearGradient></defs>${grid}<path d="${line(model)}V${y(0)}H36Z" fill="url(#shade)"/><path d="${line(base)}" stroke="#119c90" stroke-dasharray="6 5" stroke-width="2.5" fill="none"/><path d="${line(model)}" stroke="#4166ed" stroke-width="3" stroke-linejoin="round" fill="none"/>${model.map((v,i)=>`<circle cx="${x(i)}" cy="${y(v)}" r="3" fill="white" stroke="#4166ed" stroke-width="1.9"/>`).join('')}</svg><div id="tip" hidden></div>`
 el.onpointermove=e=>{
  const i=Math.min(23,Math.max(0,Math.round((e.clientX-el.getBoundingClientRect().left-36)*23/(w-55))))
  const tip=$('#tip')
  tip.textContent=`${i}:00 NYC\nBoosting  ${model[i].toFixed(2)} min\nBaseline  ${base[i].toFixed(2)} min`
  tip.hidden=false
  tip.style.left=Math.min(x(i),w-tip.offsetWidth)+'px'
 }
 el.onpointerleave=()=>$('#tip').hidden=true
}
$('#metric').onchange=chart
new ResizeObserver(()=>{if(data)chart()}).observe($('#plot'))
const cab=`<svg class="taxi" viewBox="0 0 150 80" aria-hidden="true"><path fill="#f8e6b7" d="M5 67V39h16V22h13v14h9V15h5V6h3v9h5v29h13V25h12v12h9V19h19v21h10V29h15v38Z"/><g stroke="#16243c" stroke-width="2" stroke-linejoin="round"><path fill="#ffbd23" d="M22 62V47l14-3 14-16h41l17 16 21 4 5 14Z"/><path fill="#fff" d="M61 28l2-6h17l2 6Z"/><path fill="#cee5fa" d="M43 44l10-12h15v12Zm30 0V32h15l13 12Z"/><path d="M56 51h38" stroke-width="4" stroke-dasharray="4 3"/><path d="M10 68H143"/><g fill="#16243c"><circle cx="43" cy="61" r="8"/><circle cx="111" cy="61" r="8"/></g></g><g fill="white"><circle cx="43" cy="61" r="3"/><circle cx="111" cy="61" r="3"/></g></svg>`
function trip(id){
 const root=$('#'+id),tool=id==='tool'
 const select=(name,title,value)=>`<label for="${id+name}">${title}</label><select id="${id+name}" name="${name}">${data.zones.map(([zone,b,n])=>`<option value="${n}" ${n===value?'selected':''}>${zone} · ${b} (${n})</option>`).join('')}</select>`
 const form=`<form class="trip">${select('pickup_zone','Pickup zone',161)}<button type="button" class="swap" aria-label="Swap zones">${icon('swap',16)}</button>${select('dropoff_zone','Destination zone',236)}<label for="${id}time">Departure · New York time</label><input required type="datetime-local" name="pickup_at" id="${id}time" value="2024-04-15T08:30" min="2007-01-01T00:00" max="2099-12-31T23:59"><button type="submit">${tool?'Ask for estimate':'Predict duration'} →</button><output aria-live="polite"></output></form>`
 root.innerHTML=tool?form:`<article class="quick">${cab}<h2>${id==='quick'?'Quick prediction':'Trip details'}</h2>${form}</article>`
 const f=root.querySelector('form'),output=id==='full'?$('#estimate'):f.querySelector('output')
 const clear=()=>output.textContent=id==='full'?'Choose a trip to begin':''
 clear()
 f.oninput=clear
 f.querySelector('.swap').onclick=()=>{
  const a=f.pickup_zone,b=f.dropoff_zone
  ;[a.value,b.value]=[b.value,a.value]
  clear()
 }
 f.onsubmit=async e=>{
  e.preventDefault()
  const trip={pickup_zone:+f.pickup_zone.value,dropoff_zone:+f.dropoff_zone.value,pickup_at:f.pickup_at.value+':00'}
  const controls=Array.from(f.elements).filter(el=>el.tagName!=='OUTPUT')
  controls.forEach(c=>c.disabled=true)
  const turn=epoch
  if(tool)bubble('Estimate '+f.pickup_zone.selectedOptions[0].text+' to '+f.dropoff_zone.selectedOptions[0].text+' at '+trip.pickup_at,'user')
  output.textContent=tool?'Loading local assistant…':'Estimating…'
  try{
   const r=tool?await api('/assistant',{mode:'predict',trip}):await api('/predict',trip)
   const p=tool?r.prediction:r
   output.textContent=p?p.duration_minutes.toFixed(2)+(tool?' min':' min · Gradient boosting'):r.answer
   if(tool&&turn===epoch){
    bubble(p?'I estimate '+p.duration_minutes.toFixed(2)+' minutes for this trip. This estimate uses historical data.':r.answer)
   }
  }catch(err){output.textContent=err.message}
  finally{controls.forEach(c=>c.disabled=false)}
 }
}
function append(parent,tag,text){
 const el=document.createElement(tag)
 el.textContent=text
 parent.append(el)
 return el
}
const messages=$('#messages'),ask=$('#ask')
let previous=null,epoch=0
function bubble(text,kind='bot'){
 const msg=append(messages,'div',text)
 msg.className='bubble '+kind
 while(messages.children.length>20)messages.firstElementChild.remove()
 messages.scrollTop=messages.scrollHeight
 return msg
}
$('#reset').onclick=()=>{
 epoch++
 previous=null
 messages.replaceChildren()
 $('#question').value=''
 $('#tool output').textContent=''
 bubble('What would you like to know about TripTime?')
 $('#question').focus()
}
for(const question of ['What is TripTime about?','How does TripTime work?','How do you measure accuracy?']){
 append($('#suggestions'),'button',question).onclick=()=>{$('#question').value=question;ask.requestSubmit()}
}
$('#question').onkeydown=e=>{
 if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask.requestSubmit()}
}
ask.onsubmit=async e=>{
 e.preventDefault()
 const question=$('#question').value.trim(),turn=epoch
 if(!question||ask.querySelector('button').disabled)return
 bubble(question,'user')
 const status=bubble('Thinking','bot typing')
 const timer=setTimeout(()=>{status.textContent='Working locally. Loading the models can take a minute or more'},6000)
 const buttons=document.querySelectorAll('#suggestions button,#ask button')
 buttons.forEach(b=>b.disabled=true)
 $('#question').value=''
 try{
  const r=await api('/assistant',{mode:'docs',question,previous})
  if(turn!==epoch)return
  previous=r.topic||null
  status.textContent=r.answer
  if(r.status==='abstain' && r.citations?.length){
   for(const c of r.citations){
    const d=append(status,'details','')
    append(d,'summary',c.section+' · '+c.source)
    if(c.excerpt!==r.answer)append(d,'pre',c.excerpt)
   }
  }
 }catch(err){status.textContent=err.message}
 finally{
  clearTimeout(timer)
  status.classList.remove('typing')
  buttons.forEach(b=>b.disabled=false)
  if(turn===epoch)messages.scrollTop=Math.max(0,status.offsetTop-80)
 }
}
const row=(a,b)=>`<div class="line row"><span>${a}</span><strong>${b}</strong></div>`
api('/dashboard').then(d=>{
 data=d
 const m=d.march.selected.overall,base=d.march.global_median.overall
 const total=Object.values(d.assistant).reduce((s,x)=>s+x.passed,0)
 $('.stats').innerHTML=[
 ['clock','Mean absolute error',m.mae_minutes.toFixed(2),'min','March test set'],
 ['trend','Error reduction',((1-m.mae_minutes/base.mae_minutes)*100).toFixed(1)+'%','','vs. median baseline'],
 ['data','Trips evaluated',m.rows.toLocaleString('en-US'),'','March 2024'],
 ['assistant','Retrieval checks',total+'/30','','Extractive assistant']
 ].map(([i,t,v,u,n])=>`<div class="stat"><div class="tile">${icon(i,22)}</div><div><strong>${t}</strong><b>${v} <em>${u}</em></b><small>${n}</small></div></div>`).join('')
 $('#flow').innerHTML=[['data','NYC TLC','Taxi records'],['evaluation','DuckDB','Feature preparation'],['trend','Gradient boosting','scikit-learn · MLflow'],['mlops','FastAPI','Predictions · Assistant']].map(([i,t,n])=>`<div class="step"><div class="tile">${icon(i,21)}</div><div><strong>${t}</strong><small>${n}</small></div></div>`).join('')
 ;['quick','full','tool'].forEach(trip)
 $('#scores').innerHTML=Object.entries(d.assistant).map(([k,x])=>row(k[0].toUpperCase()+k.slice(1),x.passed+'/'+x.total)).join('')
 $('#comparison').innerHTML=Object.entries(d.june).map(([k,r])=>row(({global_median:'Median baseline',neural:'PyTorch MLP',hist_gradient_boosting_31:'Gradient boosting'})[k], 'MAE '+r.mae_minutes.toFixed(3)+' · P90 '+r.p90_absolute_error_minutes.toFixed(3))).join('')
 $('#routes').innerHTML=d.march.selected.by_training_route_frequency.map(r=>row(r.route_frequency.replaceAll('_',' '),r.mae_minutes.toFixed(3)+' min MAE')).join('')
 $('#history').innerHTML=[
 ['01 · Candidate rejected',`The neural candidate passed latency but missed both accuracy gates. June MAE was ${d.rejection.candidate_mae.toFixed(3)} vs ${d.rejection.comparator_mae.toFixed(3)} minutes for boosting. The neural model was never served.`],
 ['02 · Release B verified',`All ${d.phases.healthy_B.successful} historical requests matched the frozen model. Both releases used identical weights. B allowed two outstanding requests.`],
 ['03 · Artifact corruption detected',`A byte changed in a disposable copy. The service remained live. Prediction and readiness checks returned HTTP 503 twice, triggering ${d.alerts} local alert.`],
 ['04 · Release A restored',`Restart and verification took ${d.recovery.toFixed(2)} seconds. All ${d.phases.restored_A.successful} predictions matched exactly. The service returned to four request slots. The demo processes then stopped.`]
 ].map(([t,n])=>`<div class="line"><strong>${t}</strong><p>${n}</p></div>`).join('')
 chart()
}).catch(e=>$('#error').textContent='Could not load project reports. '+e.message)
