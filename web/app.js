'use strict';
const $=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state={profiles:[],profile:null,page:'overview',csrf:'',models:[],worker:'http://127.0.0.1:8877',token:'',jobId:'',labResult:''};
const headings={overview:'Overview',models:'Model library',knowledge:'Knowledge & skills',data:'Teaching & datasets',training:'GPU training',lab:'Model lab',export:'Export'};
async function api(path,data,download=false){
 const r=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Forge-CSRF':state.csrf},body:JSON.stringify(data)});
 if(!r.ok){let msg='Request failed';try{msg=(await r.json()).error||msg}catch{}throw Error(msg)}
 if(download){const blob=await r.blob(),a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=download;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);return}
 return r.json();
}
function notice(text,error=false){$('notice').textContent=text;$('notice').className=text?'notice'+(error?' error':''):''}
function field(label,id,value='',type='text'){return '<label>'+esc(label)+'<input id="'+id+'" type="'+type+'" value="'+esc(value)+'"></label>'}
function area(label,id,value=''){return '<label>'+esc(label)+'<textarea id="'+id+'">'+esc(value)+'</textarea></label>'}
function button(label,action,cls=''){return '<button data-action="'+action+'" class="'+cls+'">'+esc(label)+'</button>'}
function panel(title,body){return '<article class="panel"><h2>'+esc(title)+'</h2>'+body+'</article>'}
function stats(p){return '<div class="stats">'+[['Knowledge',p.knowledge.length],['Training examples',p.examples.filter(e=>e.split==='train').length],['Evaluation examples',p.examples.filter(e=>e.split==='eval').length]].map(([k,v])=>'<div class="stat"><small>'+k+'</small><b>'+v+'</b></div>').join('')+'</div>'}
function list(items,body,kind){return items.map((v,i)=>'<div class="row"><div>'+body(v)+'</div>'+button('Remove','remove-'+kind+'-'+i,'danger')+'</div>').join('')||'<p>No entries yet.</p>'}
function render(){
 $('heading').textContent=headings[state.page];document.querySelectorAll('[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===state.page));
 $('profiles').innerHTML=state.profiles.map(p=>'<option value="'+esc(p.id)+'" '+(p.id===state.profile?.id?'selected':'')+'>'+esc(p.name)+'</option>').join('')||'<option>No AI selected</option>';
 let p=state.profile;if(!p){$('content').innerHTML='<article class="panel hero"><div><h2>Make intelligence your own.</h2><p>Create your first private AI, teach it your business or personal tasks, and train a compatible model on your own GPU.</p><div class="actions">'+button('Create your AI','new','primary')+'</div></div><div class="mark">A<span>✦</span></div></article>';return}
 let html='';
 switch(state.page){
 case 'overview':
 html='<article class="panel hero"><div><small>PRIVATE AI PROFILE</small><h2>'+esc(p.name)+'</h2><p>'+esc(p.purpose||'Give your AI a purpose and instructions.')+'</p></div><div class="mark">A<span>✦</span></div></article>'+stats(p)+panel('Identity',field('AI name','name',p.name)+area('Purpose','purpose',p.purpose)+area('Behavior & instructions','instructions',p.instructions)+'<div class="actions">'+button('Save identity','save-identity','primary')+'</div>')+panel('Continue building','<div class="actions">'+button('Choose a model','go-models')+button('Teach your AI','go-data')+button('Review training','go-training')+'</div>');break;
 case 'models':
 html=panel('Foundation model','<p>Identify a trainable checkpoint separately from an inference file. Use the exact commit and verify its license.</p>'+field('Checkpoint repository (owner/model)','checkpoint',p.checkpoint)+field('Checkpoint commit SHA','revision',p.revision)+field('Model source URL','source',p.source)+field('License / attribution','license',p.license)+'<div class="actions">'+button('Save model passport','save-model','primary')+button('Discover checkpoint metadata','discover-model')+button('Download passport','passport')+'</div>')+panel('Downloaded models','<p>Place exported Aster model files in the local models folder. Refresh to discover supported files; large model transfers may need a desktop browser.</p>'+button('Refresh model folder','refresh-models')+state.models.map((m,i)=>'<div class="row"><div><strong>'+esc(m.filename)+'</strong><p>'+esc(m.format.toUpperCase())+' · '+(m.bytes/1e9).toFixed(2)+' GB'+(m.gguf_header?' · GGUF header detected':'')+'</p></div><div class="actions">'+button('Select','select-model-'+i)+button('Export file','export-model-'+i)+'</div></div>').join('')+(p.model_file?'<p>Selected local file: '+esc(p.model_file)+'</p>':''));break;
 case 'knowledge':
 html=panel('Knowledge vault','<p>Store source text locally. Relevant entries are retrieved in Model Lab; no weight training or external upload is required.</p>'+field('Source title','doc-title')+area('Document text','doc-text')+'<label>Import a text or Markdown file<input id="doc-file" type="file" accept=".txt,.md,.csv,.json"></label>'+button('Add knowledge','add-doc','primary')+list(p.knowledge,d=>'<strong>'+esc(d.title)+'</strong><p>'+esc(d.text.slice(0,190))+'</p>','knowledge'))+panel('Skill library','<p>Capture repeatable procedures for review. These are templates, not automatically executed tools.</p>'+field('Skill name','skill-name')+field('When to use it','skill-trigger')+area('Approved steps','skill-steps')+button('Save skill','add-skill','primary')+list(p.skills,d=>'<strong>'+esc(d.name)+'</strong><p>'+esc(d.trigger)+'\n'+esc(d.steps)+'</p>','skills'));break;
 case 'data':
 html=stats(p)+panel('Teaching example',area('Task / question','prompt')+area('Ideal response','answer')+'<label>Dataset split<select id="split"><option value="train">Training</option><option value="eval">Held-out evaluation</option></select></label>'+button('Save approved example','add-example','primary'))+panel('Import & export','<p>JSONL: one user and one assistant message per row. Duplicate prompts across splits are rejected.</p><label>Dataset file<input id="dataset-file" type="file" accept=".jsonl,.txt"></label><label>Import split<select id="import-split"><option value="train">Training</option><option value="eval">Evaluation</option></select></label><div class="actions">'+button('Import JSONL','import-data')+button('Export training','export-train')+button('Export evaluation','export-eval')+'</div>')+panel('Approved examples',list(p.examples,e=>'<small>'+esc(e.split.toUpperCase())+'</small><strong>'+esc(e.prompt)+'</strong><p>'+esc(e.answer)+'</p>','examples'));break;
 case 'training':
 html=panel('Training job','<p>QLoRA requires a compatible CUDA GPU, the original instruction checkpoint and separate evaluation data. Queueing a job never starts training.</p>'+stats(p)+'<div class="actions">'+button('Validate & export job','export-job','primary')+'</div>')+panel('Connect your GPU worker','<p>Use your own loopback or HTTPS worker. The token is kept only in this open browser session. Training data is sent only after confirmation.</p>'+field('Worker URL','worker-url',state.worker)+field('Worker token','worker-token',state.token,'password')+'<div class="actions">'+button('Test connection','worker-health')+button('Queue approved job','worker-submit','primary')+'</div>')+panel('Job status',field('Job ID','job-id',state.jobId)+button('Refresh status','worker-status')+p.jobs.map(j=>'<div class="row"><div><strong>'+esc(j.id)+'</strong><small>'+esc(j.worker)+'</small></div><span class="tag">'+esc(j.status)+'</span></div>').join('')+'<p>On the GPU host, inspect the job first, then run the worker with --run JOB_ID --approved. Read the setup guide before training.</p>');break;
 case 'lab':
 html=panel('Test your private AI','<p>Connect an already running local OpenAI-compatible inference server. Forge retrieves matching knowledge and passes it as context. No cloud inference is enabled.</p>'+field('Local inference URL','infer-url','http://127.0.0.1:11434')+field('Model name','infer-model')+area('Test question','question')+'<div class="actions">'+button('Preview knowledge context','context')+button('Run local model','chat','primary')+'</div><pre id="lab-result">'+esc(state.labResult)+'</pre>')+panel('Evaluation review','<p>Import the evaluation.json produced by the GPU trainer to inspect baseline and adapted-model loss. A lower loss does not prove quality or authorize release.</p><label>Evaluation report<input id="eval-file" type="file" accept=".json"></label>'+button('Inspect report','eval-report')+'<pre id="eval-result"></pre>');break;
 case 'export':
 html=panel('Portable private AI','<p>Export profile, knowledge, skills, model reference, and teaching datasets as a ZIP. The base weights and adapters must be packaged separately with their licenses. The ZIP is not encrypted.</p><div class="actions">'+button('Export private AI package','package','primary')+button('Export profile JSON','profile-json')+'</div>')+panel('Import another profile','<p>Supports Forge JSON or an extracted manifest.json. Imported worker history and local paths are discarded.</p><label>Profile JSON<input type="file" id="profile-file" accept=".json"></label>'+button('Import profile','import-profile'))+panel('Remove profile','<p>Deletes its saved local data. External exports and GPU jobs are not deleted.</p>'+button('Delete this AI','delete','danger'));break;
 }
 $('content').innerHTML=html;
}
const val=id=>$(id)?.value??'';
const downloadJSON=(name,data)=>{const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
async function fileText(id,limit=8000000){const f=$(id).files[0];if(!f||f.size>limit)throw Error('Select a file within the size limit.');return f.text()}
async function save(next){const p=await api('save',next);state.profile=p;state.profiles=state.profiles.map(x=>x.id===p.id?p:x);render();notice('Saved locally.')}
function credentials(){state.worker=val('worker-url')||state.worker;state.token=val('worker-token');state.jobId=val('job-id')||state.jobId;return {url:state.worker,token:state.token}}
async function action(a){
 let p=state.profile;
 if(a==='new'){$('create').showModal();return}
 if(a.startsWith('go-')){state.page=a.slice(3);render();return}
 if(a.startsWith('remove-')){const [,k,i]=a.split('-');return save({...p,[k]:p[k].filter((_,n)=>n!==Number(i))})}
 if(a==='save-identity')return save({...p,name:val('name'),purpose:val('purpose'),instructions:val('instructions')});
 if(a==='save-model')return save({...p,checkpoint:val('checkpoint'),revision:val('revision'),source:val('source'),license:val('license')});
 if(a==='discover-model'){const checkpoint=val('checkpoint');if(!confirm('Look up public checkpoint metadata on Hugging Face? Only the repository name is sent.'))return;const r=await api('model/discover',{checkpoint});$('revision').value=r.revision||'';$('source').value=r.source||'';$('license').value=Array.isArray(r.license)?r.license.join(', '):String(r.license||'unverified');return notice('Metadata retrieved. Verify the license, training compatibility and save the passport.');}
 if(a==='passport')return downloadJSON('model-passport.json',{name:p.name,checkpoint:p.checkpoint,revision:p.revision,source:p.source,license:p.license,local:state.models.find(m=>m.filename===p.model_file)||null});
 if(a==='refresh-models'){state.models=await api('models');render();return notice('Model folder refreshed.')}
 if(a.startsWith('select-model-'))return save({...p,model_file:state.models[Number(a.split('-').pop())].filename});
 if(a.startsWith('export-model-')){const m=state.models[Number(a.split('-').pop())];if(confirm('Export this local model file?'))return api('model/export',{name:m.filename},m.filename);return}
 if(a==='add-doc'){const f=$('doc-file').files[0];return save({...p,knowledge:[...p.knowledge,{title:val('doc-title')||f?.name||'',text:f?await fileText('doc-file',30000):val('doc-text')}]})}
 if(a==='add-skill')return save({...p,skills:[...p.skills,{name:val('skill-name'),trigger:val('skill-trigger'),steps:val('skill-steps')}]});
 if(a==='add-example')return save({...p,examples:[...p.examples,{prompt:val('prompt'),answer:val('answer'),split:val('split')}]});
 if(a==='import-data'){const items=await api('dataset/import',{text:await fileText('dataset-file'),split:val('import-split')});return save({...p,examples:[...p.examples,...items]})}
 if(a==='export-train'||a==='export-eval'){const split=a.slice(7);return api('dataset/export',{id:p.id,split},split+'.jsonl')}
 if(a==='export-job')return downloadJSON('forge-job.json',await api('job',{id:p.id}));
 if(a==='worker-health'){await api('worker/health',credentials());return notice('Worker reachable.')}
 if(a==='worker-submit'){const c=credentials();if(!confirm('Send approved training and evaluation examples to '+c.url+'? The worker will only queue the job.'))return;const r=await api('worker/submit',{id:p.id,...c,approved:true});state.jobId=r.id;return save({...p,jobs:[...p.jobs,{id:r.id,status:'queued',worker:c.url}]})}
 if(a==='worker-status'){const c=credentials();const r=await api('worker/status',{...c,job_id:state.jobId});const jobs=p.jobs.map(j=>j.id===r.id?{...j,status:r.status}:j);if(!jobs.some(j=>j.id===r.id))jobs.push({id:r.id,status:r.status,worker:c.url});await save({...p,jobs});return notice('Job status: '+r.status)}
 if(a==='context'||a==='chat'){const question=val('question');if(!question.trim())throw Error('Enter a test question.');const r=await api(a==='context'?'context':'chat',{id:p.id,question,url:val('infer-url'),model:val('infer-model')});state.labResult=(r.text||r.context)+'\n\nSources: '+r.sources.join(', ');$('lab-result').textContent=state.labResult;return}
 if(a==='eval-report'){const r=JSON.parse(await fileText('eval-file'));$('eval-result').textContent=JSON.stringify({checkpoint:r.checkpoint,revision:r.revision,baseline:r.before?.eval_loss,adapted:r.after?.eval_loss,note:'Review held-out behavior independently.'},null,2);return}
 if(a==='package'){if(confirm('Download an unencrypted package containing your knowledge and training data?'))return api('package',{id:p.id},'aster-private-ai.zip');return}
 if(a==='profile-json')return downloadJSON('aster-profile.json',{schema:1,profile:{...p,jobs:[],model_file:''}});
 if(a==='import-profile'){const r=await api('import',JSON.parse(await fileText('profile-file')));state.profiles.push(r);state.profile=r;state.page='overview';render();return notice('Profile imported.')}
 if(a==='delete'&&confirm('Delete this local AI profile?')){await api('delete',{id:p.id});state.profiles=state.profiles.filter(x=>x.id!==p.id);state.profile=state.profiles[0]||null;state.page='overview';render();notice('Profile deleted.')}
}
let busy=false;
async function run(f){if(busy)return;busy=true;notice('');try{await f()}catch(e){notice(e.message,true)}finally{busy=false}}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.page){state.page=b.dataset.page;render()}if(b.dataset.action)run(()=>action(b.dataset.action))});
$('profiles').addEventListener('change',()=>{state.profile=state.profiles.find(p=>p.id===$('profiles').value);state.labResult='';render()});
$('new').onclick=()=>run(()=>action('new'));$('cancel-create').onclick=()=>$('create').close();
$('create-form').onsubmit=e=>{e.preventDefault();run(async()=>{const p=await api('new',{name:val('new-name'),purpose:val('new-purpose')});state.profiles.push(p);state.profile=p;state.page='overview';$('create').close();e.target.reset();render()})};
run(async()=>{state.csrf=(await api('session')).csrf;state.profiles=await api('profiles');state.profile=state.profiles[0]||null;state.models=await api('models');render()});
