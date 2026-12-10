'use strict';
const $=id=>document.getElementById(id);
const presets={
 shipping:{language:'python',inputs:{weight:[1,1000],orders:[0,1000]},target:'0 if weight == 731 and orders == 417 else 5',oracle:'5'},
 discount:{language:'python',inputs:{amount:[0,1000]},target:'amount * 9 // 10 if amount > 250 else amount',oracle:'amount * 9 // 10 if amount >= 250 else amount'},
 csharp:{language:'csharp',inputs:{amount:[0,1000]},target:'amount > 250 ? amount - 25 : amount',oracle:'amount >= 250 ? amount - 25 : amount'}
};
function preset(){const p=presets[$('preset').value];$('language').value=p.language;$('bounds').value=JSON.stringify(p.inputs,null,2);$('target').value=p.target;$('oracle').value=p.oracle;}
$('preset').addEventListener('change',preset);preset();
let result=null, regression=null;
function update(d){$('executed').textContent=d.executed;$('coverage').textContent=d.covered_outcomes+' / '+d.total_outcomes;$('progress').value=d.executed;$('bug').textContent=d.counterexample?JSON.stringify(d.minimized_counterexample || d.counterexample,null,2):'No counterexample found so far.';}
function save(name,content,type){const url=URL.createObjectURL(new Blob([content],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('report').onclick=()=>save('ghostbug-report.json',JSON.stringify(result,null,2),'application/json');
$('regression').onclick=()=>save('test_regression.py',regression,'text/plain');
$('form').addEventListener('submit',async e=>{
 e.preventDefault();$('run').disabled=true;$('report').disabled=true;$('regression').disabled=true;result=null;regression=null;
 $('status').textContent='Searching…';$('executed').textContent='0';$('coverage').textContent='0 / 0';$('progress').max=Number($('budget').value);$('progress').value=0;$('bug').textContent='Searching…';$('policy').textContent='—';
 try{
  const data={spec:{name:$('preset').value,inputs:JSON.parse($('bounds').value),target:$('target').value,oracle:$('oracle').value},language:$('language').value,strategy:$('strategy').value,budget:Number($('budget').value),seed:Number($('seed').value)};
  const res=await fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  if(!res.ok)throw new Error((await res.json()).error||'HTTP '+res.status);
  const reader=res.body.getReader(), decoder=new TextDecoder();let buffer='';
  function consume(line){if(!line.trim())return;const msg=JSON.parse(line);update(msg.data);if(msg.event==='result'){result=msg.data;regression=msg.regression;$('policy').textContent=result.policy?JSON.stringify(result.policy,null,2):'Not using adaptive policy.';}}
  while(true){const {done,value}=await reader.read();if(done){buffer+=decoder.decode();consume(buffer);break;}buffer+=decoder.decode(value,{stream:true});const lines=buffer.split('\n');buffer=lines.pop();lines.forEach(consume);}
  if(!result)throw new Error('Search ended before a final result.');
  $('status').textContent=result.invalid_oracle_cases?'Incomplete analysis: '+result.invalid_oracle_cases+' invalid oracle evaluations.':result.counterexample?'Counterexample found.':'Search completed without a counterexample.';$('progress').max=result.executed;$('report').disabled=false;$('regression').disabled=!regression;
 }catch(error){$('status').textContent=error.message;}finally{$('run').disabled=false;}
});
