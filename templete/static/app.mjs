const $ = id => document.getElementById(id);
const form=$("profile"), controls=form.elements;
const tabs=[...document.querySelectorAll('[role=tab]')];
const addOns=['OnlineSecurity','OnlineBackup','DeviceProtection','TechSupport','StreamingTV','StreamingMovies'];
const numeric=['tenure','MonthlyCharges','TotalCharges'];
const contracts=['Month-to-month','One year','Two year'];
const bool=['No','Yes'];
let examples=[], initial;
let pending, debounce, revision = 0;
const sample = {
  "gender": "Female",
  "SeniorCitizen": 0,
  "Partner": "Yes",
  "Dependents": "No",
  "tenure": 1,
  "PhoneService": "No",
  "MultipleLines": "No phone service",
  "InternetService": "DSL",
  "OnlineSecurity": "No",
  "OnlineBackup": "Yes",
  "DeviceProtection": "No",
  "TechSupport": "No",
  "StreamingTV": "No",
  "StreamingMovies": "No",
  "Contract": "Month-to-month",
  "PaperlessBilling": "Yes",
  "PaymentMethod": "Electronic check",
  "MonthlyCharges": 29.85,
  "TotalCharges": 29.85
};
const paths=[];
for(let i=0;i<31;i++){
  paths.push('<path d="M-10 '+(128+i*3.6)+' C60 '+(149+i*4.3)+' 48 '+(280+i*2)+' 184 '+(298+i*.9)+' S342 '+(104+i*5.8)+' 502 '+(176+i*3.4)+'"/>');
}
document.querySelector('.mesh').innerHTML='<g fill="none" stroke="#ad90ff" stroke-opacity=".26" stroke-width=".85">'+paths.join('')+'</g>';
$('ticks').innerHTML=Array.from({length:41},(_,i)=>'<path d="M42 156h'+(i%4===0?9:4)+'" stroke="#ece8ff" stroke-opacity="'+(i%4===0?.75:.38)+'" stroke-width="1.3" transform="rotate('+i*4.5+' 160 156)"/>').join('');
function dropdown(parent,id,title,options,labels=options){
  const wrap=document.createElement('div'),label=document.createElement('label'),select=document.createElement('select');
  select.name=select.id=label.htmlFor=id;
  label.textContent=title;
  options.forEach((v,i)=>select.add(new Option(labels[i],v)));
  wrap.append(label,select);$(parent).append(wrap);
}
dropdown('contract','Contract','Contract type',contracts);
dropdown('payment','PaymentMethod','Payment method',['Electronic check','Mailed check','Bank transfer (automatic)','Credit card (automatic)'],['Electronic check','Mailed check','Bank transfer (auto)','Credit card (auto)']);
dropdown('services','PhoneService','Phone service',bool);
dropdown('services','MultipleLines','Multiple lines',[...bool,'No phone service']);
dropdown('services','InternetService','Internet service',['DSL','Fiber optic','No']);
const titles=['Online security','Online backup','Device protection','Tech support','Streaming TV','Streaming movies'];
addOns.forEach((id,i)=>dropdown('services',id,titles[i],[...bool,'No internet service']));
dropdown('personal','gender','Gender',['Female','Male']);
dropdown('personal','SeniorCitizen','Senior citizen',[0,1],bool);
dropdown('personal','Partner','Partner',bool);
dropdown('personal','Dependents','Dependents',bool);
const inputs = Array.from(controls).filter(field => field.name);
function tab(active) {
  for (const t of tabs) {
    const on=t===active;
    t.setAttribute('aria-selected',on);
    t.tabIndex=on?0:-1;
    $(t.getAttribute('aria-controls')).hidden=!on;
  }
}
tabs.forEach((t,i)=>{
  t.onclick=()=>tab(t);
  t.onkeydown=e=>{
    const j=({ArrowLeft:(i+2)%3,ArrowRight:(i+1)%3,Home:0,End:2})[e.key];
    if(j!==undefined){e.preventDefault();tab(tabs[j]);tabs[j].focus();}
  };
});
function sync(parent,names,offLabel){
  const off=$(parent).value==='No';
  for(const name of names){
    const field=$(name);
    for(const option of field.options)option.disabled=(option.value===offLabel)!==off;
    if(off) field.value=offLabel;
    else if(field.value===offLabel||!field.value)field.value='No';
    field.disabled=off;
  }
}
const bars=contracts.map(c=>{
  const b=document.createElement('button');b.className='bar';
  b.innerHTML='<span>'+c+'</span><span class="track"><i></i></span><span>—</span>';
  b.onclick=()=>{$('Contract').value=c;refresh();};
  $('barsList').append(b);return b;
});
const percent=n=>Number((n*100).toFixed(1)).toString();
function refresh(){
  // Edits, example changes and reset all invalidate the previous request.
  const token = ++revision;
  clearTimeout(debounce);
  pending?.abort();
  $('problem').hidden = true;
  sync('PhoneService',['MultipleLines'],'No phone service');
  sync('InternetService',addOns,'No internet service');
  const data={};
  for(const f of inputs){
    const name = f.name;
    data[name]=f.type==='checkbox'?(f.checked?'Yes':'No'):f.type==='number'||name==='SeniorCitizen'?Number(f.value):f.value;
  }
  let valid=true;
  for(const name of numeric){
    const f=$(name);
    const ok=f.validity.valid;
    if(!ok){f.setAttribute('aria-invalid',true);valid=false;}
    else f.removeAttribute('aria-invalid');
    $(name+'Error').textContent=ok?'':name==='tenure'?'Enter 0–72 whole months.':'Enter $0–$99,999,999 with up to two decimals.';
  }
  if($('tenure').validity.valid)$('term').value=data.tenure;
  $('term').style.setProperty('--fill',100*$('term').value/72+'%');
  render(data, null, valid ? 'Updating' : 'Check billing');
  if (valid) debounce = setTimeout(() => requestScores(data, token), 160);
}

async function requestScores(data, token) {
  const controller = new AbortController();
  pending = controller;
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch('/predict?compare=true', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify(data),
      signal: controller.signal
    });
    const result = await response.json();
    if (token !== revision) return;
    if (response.status === 422) {
      const first = result.detail?.[0];
      const field = first?.loc?.[1];
      const label = controls.namedItem(field)?.labels?.[0]?.textContent ?? 'Profile';
      throw new Error(label + ' — ' + (first?.msg ?? 'Review this field.'));
    }
    const isRisk = n => Number.isFinite(n) && n >= 0 && n <= 1;
    if (!response.ok || !isRisk(result?.probability) ||
        !['Churn', 'No Churn'].includes(result.prediction) ||
        !contracts.every(c => isRisk(result.contracts?.[c])) ||
        result.contracts[data.Contract] !== result.probability) {
      throw new Error('The server did not return a complete prediction.');
    }
    render(data, result, 'Live');
  } catch (err) {
    if (token !== revision) return;
    render(data, null, 'Unavailable');
    $('errorMsg').textContent = err.name === 'AbortError' ? 'The prediction timed out.' :
      err instanceof TypeError || err instanceof SyntaxError ? 'Could not get a prediction from FastAPI.' : err.message;
    $('problem').hidden = false;
  } finally {
    clearTimeout(timeout);
    if (pending === controller) pending = null;
  }
}

function render(data, result, status) {
  const amount = result ? percent(result.probability) : '0';
  const leaving = result?.prediction === 'Churn';
  $('status').textContent = status;
  $('status').classList.toggle('ready', !!result);
  $('value').innerHTML = result ? amount+'<em>%</em>' : '—';
  $('verdict').textContent = result ? (leaving ? 'Likely to leave' : 'Likely to stay') :
    ({'Check billing':'Check billing inputs', 'Updating':'Calculating…', 'Unavailable':'Try again'})[status];
  $('verdict').className = result ? (leaving ? 'leave' : 'stay') : '';
  $('meter').style.strokeDasharray = amount+' 100';
  $('needle').style.transform = 'rotate('+Number(amount)*1.8+'deg)';
  $('needle').style.visibility = result ? 'visible' : 'hidden';
  bars.forEach((b,i) => {
    const c = contracts[i];
    const pct = result ? percent(result.contracts[c])+'%' : '—';
    b.setAttribute('aria-pressed', data.Contract === c);
    b.setAttribute('aria-label', 'Select '+c+', churn risk '+pct);
    b.querySelector('i').style.width = result ? pct : '0';
    b.lastElementChild.textContent = pct;
    b.disabled = !result;
  });
}
$('retry').onclick = refresh;
function load(data){
  if(!data)return;
  for(const [k,v] of Object.entries(data)){
    const f=controls.namedItem(k);
    if(f.type==='checkbox') f.checked=v==='Yes';
    else f.value=k.endsWith('Charges')?Number(v).toFixed(2):v;
  }
  tab(tabs[0]);refresh();
}
form.addEventListener('input',e=>{
  if(e.target===$('term'))$('tenure').value=e.target.value;
  refresh();
});
// Selects and checkboxes also emit input. Do not send a duplicate on blur.
form.onsubmit=e=>e.preventDefault();
$('reset').onclick=()=>load(initial);
function menu(on){
  $('examples').hidden=!on;$('exampleBtn').setAttribute('aria-expanded',on);
}
$('exampleBtn').onclick=()=>menu($('examples').hidden);
document.addEventListener('click',e=>{if(!e.target.closest('.examples'))menu(false);});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('examples').hidden){menu(false);$('exampleBtn').focus();}});
document.addEventListener('focusin',e=>{if(!e.target.closest('.examples'))menu(false);});
function details(model){
  $('dialogTitle').textContent=model?'Model details':'Contract comparison';
  $('modelText').hidden=!model;$('compareText').hidden=model;
  $('dialog').showModal();
}
$('about').onclick=()=>details(true);
$('compareInfo').onclick=()=>details(false);
$('close').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{if(e.target===$('dialog') && !e.target.matches(':hover'))$('dialog').close();};
function start(){
    const s=sample;
    initial={...s,tenure:12,PhoneService:'Yes',MultipleLines:'No',MonthlyCharges:69.5,TotalCharges:834,InternetService:'Fiber optic',OnlineSecurity:'Yes',TechSupport:'Yes'};
    examples=[
      ['New subscriber','1 month · DSL',s],
      ['Fiber subscriber','12 months · Monthly contract',initial],
      ['New fiber household','2 months · Multiple lines',{...s,PhoneService:'Yes',MultipleLines:'Yes',Partner:'No',tenure:2,InternetService:'Fiber optic',OnlineBackup:'No',MonthlyCharges:85,TotalCharges:170}],
      ['Long-term subscriber','60 months · Two-year contract',{...s,tenure:60,Contract:'Two year',PaymentMethod:'Credit card (automatic)',OnlineSecurity:'Yes',TechSupport:'Yes',MonthlyCharges:45,TotalCharges:2700}],
      ['Phone only','24 months · No internet',{...initial,tenure:24,Contract:'One year',MonthlyCharges:20,TotalCharges:480,InternetService:'No'}]
    ];
    for(const [title,text,profile] of examples){
      const b=document.createElement('button');b.innerHTML=title+'<span>'+text+'</span>';
      b.onclick=()=>{load(profile);menu(false);$('exampleBtn').focus();};
      $('examples').append(b);
    }
    load(initial);
}
start();
