import {s} from './state.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,$$,h,button,on,dialog} from './ui.js'
import {block,setting,open,muted} from './settings-ui.js'

const localPlan='OpenCode free models, Ollama'
const providers={
  'Your Claude plan':['Claude Code','Sun','Claude plans use Claude Code, Anthropic’s command-line app. No Claude account is connected here.'],
  'Your ChatGPT plan':['Codex','Sparkles','ChatGPT plans use Codex, OpenAI’s coding agent. This workspace has no access to a ChatGPT account.'],
  [localPlan]:['OpenCode','SquareTerminal','OpenCode is disconnected. This build can use an existing local Ollama server without OpenCode. No models are downloaded and no hosted plan is connected.'],
  'Your Google AI plan':['Antigravity CLI','Star','Gemini uses the Antigravity CLI with a Google AI account. That integration is unavailable here.'],
  'Your Grok plan':['Grok Build','X','Grok uses Grok Build with a Grok plan or xAI key. Neither is connected to this local server.']
}
const keys=['OpenCode Zen','OpenCode Go','OpenAI','Anthropic','Google Gemini','OpenRouter','xAI','Groq','DeepSeek','Mistral']
const accountLimit='This app does not sign into external accounts. Sign-in requires an authorized desktop integration and secure account storage. Existing sign-ins in other apps are unaffected.'
const symbol=glyph=>`<span class="symbol">${icon(glyph,16)}</span>`
const modelNames=()=>s.session.capabilities.models.slice(1)
const ollamaDescription=()=>modelNames().length?
  modelNames().length+' local model choices configured. Check availability before use.':'No local Ollama models configured'
export function plans(){
  const rows=Object.entries(providers).map(([name,[,glyph,desc]])=>{
    const local=name===localPlan
    return button(`${symbol(glyph)}<div class="fill"><h4>${h(name)}</h4>
      <p>${h(local?ollamaDescription():desc)}</p></div>
      ${local?'':'<span class="btn">Set up</span>'}${icon('ChevronRight',15)}`,
    'provider',name,'setting-row provider-row'+(local?' local':''),'aria-haspopup="dialog"')
  }).join('')
  return block('Your plans',rows+setting('Add an account','Claude, ChatGPT or Google AI.',open('Add','account-info'),'','Plus'),
    'for agents on this computer',open('Check again','check-models'),'provider-list')+
    block('Your API keys',setting('No API keys connected','Key storage is unavailable on this server.',open('Providers','provider',localPlan)),'your provider bills you')+
    block('On Agently',setting('Cloud models','Hosted runs and plan credits require a connected account.',open('Billing','go','settings/billing')),'remote services')+
    block('When your plan runs out',setting('Fallback','Failed runs stay visible with a retry option. There is no automatic provider switch.',muted('Off')))
}
function report(data){
  const captions={
    ready:'All configured Ollama models were listed on this computer.',
    partial:'Some configured models were absent from the local server.',
    disabled:'No Ollama models are enabled.',
    missing:'None of the configured models were listed on the local server.',
    disconnected:'Could not reach the local Ollama service.',
    invalid:'The local service returned an unreadable model list.'
  }
  return `<p>${h(captions[data.status]||captions.invalid)}</p>
    ${(data.available||[]).map(m=>`<p>${icon('Check',14)} ${h(m)}</p>`).join('')}
    ${(data.missing||[]).map(m=>`<p>${icon('CircleHelp',14)} ${h(m)} · unavailable</p>`).join('')}`
}
async function inspect(box){
  const out=$('.model-state',box)
  const control=$('[data-cmd=recheck]',box)
  out.setAttribute('aria-busy','true')
  control.disabled=true
  out.textContent='Checking providers…'
  try{
    const data=await api('models')
    if(out.isConnected)out.innerHTML=report(data)
  }catch(error){
    out.textContent=error.message
  }finally{
    out.setAttribute('aria-busy','false')
    control.disabled=false
  }
}
function checkRow(){
  return `<div class="setting-row"><div class="fill"><h4>Ollama</h4>
    <div class="model-state" role="status"></div></div>${open('Check again','recheck')}</div>`
}
on('recheck',(_,el)=>inspect(el.closest('.dialog-body')))
on('check-models',()=>inspect(dialog('Local models',checkRow()+
  '<p class="dialog-hint">Local tools are built in. The server only checks the list of explicitly configured Ollama models. This check does not run a model.</p>',{form:false})))

function providerChoices(){
  return `<div class="setting-box">
    ${setting('OpenCode free models','Hosted models may use your prompts to improve their services. For private work, use Local tools or a model already running on your computer.',muted('Disconnected'))}
    ${checkRow()}
    ${setting('GitHub Copilot','Browser sign-in is unavailable on this server.',button('Sign in','account-info','','btn'))}
    ${keys.map(key=>`<section class="key-row"><div class="setting-row">
      <div class="fill"><h4>${h(key)}</h4><p>Requires a key from your provider.</p></div>
      ${button('Add key','key-info',key,'quiet','aria-expanded="false"')}</div>
      <div class="key-controls" hidden></div></section>`).join('')}
    ${setting('LM Studio','This host works with Local tools and Ollama. LM Studio is unavailable.',muted('Disconnected'))}
    ${setting('Models',modelNames().join(', ')||'Local tools only. To enable existing Ollama models, list them in AGENTLY_OLLAMA_MODELS before starting this server. This does not install any model.')}
    ${setting('Agent browser','A read-only local reader is available on approved sites. It has no sign-in session.',muted('Local'))}</div>`
}
function hostSetup(cli,glyph){
  const signedOut=cli==='Codex'
  const hostInfo=signedOut?'This workspace has no Codex installation to manage or remove.':
    'This computer needs a native host to install '+cli+', verify its source and manage updates. This server cannot manage software.'
  return `<div class="setting-box host-setup" data-cli="${h(cli)}">
    ${setting(cli,'On this computer','','',glyph)}
    <p class="dialog-hint flex"><i class="dot"></i> Not set up</p>
    <div class="card">
      ${setting(cli,hostInfo)}
      ${signedOut?'<div class="flex"><button type="button" disabled class="quiet">Remove</button><small>Unavailable on this host</small></div>':'<button type="button" disabled class="btn">Install unavailable</button>'}
      ${setting('Use another installation','Opening an existing executable would require a trusted desktop host.')}
      <button type="button" disabled class="quiet">Choose installation</button>
      ${signedOut?setting('Not signed in','Sign-in requires an authorized desktop host that can store a session securely.',button('Sign in','account-info','','btn'),'plan-signin'):''}
    </div>
  </div>`
}
function accountControls(cli){
  if(cli==='Grok Build')return ''
  const chat=cli==='Codex'
  return `<div class="setting-box">
    ${chat?`<div class="plan-account"><h4>ChatGPT</h4>
      <p class="dialog-hint">Signed out. This host has no connection to a ChatGPT account.</p>
      <div class="flex">${muted('Default')}${button(icon('Ellipsis',15),'account-info','','ib','aria-label="Account details"')}</div>
    </div>`:''}
    ${button(icon('Plus',14)+' Add account','account-info','','quiet add-account')}
    ${chat?setting('Disconnect','No account is connected here. Other apps keep their own sign-ins.',
      '<button type="button" disabled class="quiet">Disconnect</button>','plan-disconnect'):''}</div>`
}
on('provider',name=>{
  const [cli,glyph,desc]=providers[name]
  const local=name===localPlan
  const setup=`<div class="provider-scroll" data-provider="${h(cli)}"><p class="dialog-hint">${h(desc)}</p>
    ${local?providerChoices():accountControls(cli)}${hostSetup(cli,glyph)}</div>`
  const body=dialog(name,setup,{form:false,cls:'side-sheet provider-sheet',width:450})
  if(local)return inspect(body)
})
on('account-info',(_,el)=>{
  if(el.closest('.provider-sheet')){
    let hint=$('.account-hint')
    if(!hint){
      hint=document.createElement('p')
      hint.className='account-hint dialog-hint'
      hint.setAttribute('role','status')
      el.closest('.setting-box').after(hint)
    }
    hint.textContent=accountLimit
    hint.scrollIntoView({block:'nearest'})
  }else dialog('Account not connected',`<p class="dialog-hint">${h(accountLimit)}</p>`,{form:false})
})

function collapse(row){
  const controls=$('.key-controls',row)
  controls.hidden=true
  controls.replaceChildren()
  const add=$('[data-cmd=key-info]',row)
  add.setAttribute('aria-expanded','false')
  add.hidden=false
  return add
}
on('key-info',(key,el)=>{
  const row=el.closest('.key-row')
  const controls=$('.key-controls',row)
  for(const other of $$('.key-row'))collapse(other)
  el.setAttribute('aria-expanded','true')
  el.hidden=true
  // This is deliberately a non-editable disclosure. No password manager can
  // populate it, and there is no credential submission or storage endpoint.
  controls.innerHTML=`<div class="key-readonly" role="textbox" aria-label="${h(key)} API key" aria-readonly="true"
    aria-describedby="key-help" tabindex="0">Key entry unavailable</div>
    <div class="line"><p id="key-help" class="dialog-hint">No secure key storage is connected. Do not paste a key here.</p>${open('Cancel','key-close')}</div>
    <div class="flex end"><button type="button" disabled class="btn">Save key</button></div>`
  controls.hidden=false
  $('.key-readonly',controls).focus({preventScroll:true})
  controls.scrollIntoView({block:'nearest'})
})
on('key-close',(_,el)=>collapse(el.closest('.key-row')).focus({preventScroll:true}))
