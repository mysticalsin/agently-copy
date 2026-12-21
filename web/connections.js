import {s,all,get,action,navigate,refresh,path} from './state.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,$$,h,button,ib,on,fire,field,area,select,footer,disabled,dialog,confirmAction,menu,row,guard,rev,toast} from './ui.js'
import {block,setting,open,muted} from './settings-ui.js'

const providers={
  'Your Claude plan':['Claude Code','Claude models use the official Claude Code app.'],
  'Your ChatGPT plan':['Codex','OpenAI models use Codex and your ChatGPT account.'],
  'OpenCode free models, Ollama':['OpenCode','Run an existing local Ollama model or connect through OpenCode.'],
  'Your Google AI plan':['Antigravity CLI','Gemini models use the Google Antigravity CLI.'],
  'Your Grok plan':['Grok Build','Grok models use Grok Build.']
}
const keyLabels=['OpenCode Zen','OpenCode Go','OpenAI','Anthropic','Google Gemini','OpenRouter','xAI','Groq','DeepSeek','Mistral']
function info(title,message) {
  dialog(title,`<p class="dialog-hint">${h(message)}</p>${button('Close','dismiss','','btn')}`,{form:false})
}
const disconnected='Account linking, software installation and key storage require an authorized native provider integration. This local server does not collect credentials.'
export function plans(){
  return block('Your plans',Object.entries(providers).map(([name,[cli,desc]])=>
    button(`<span class="symbol">${icon('SquareTerminal')}</span><div class="fill"><h4>${name}</h4><p>${h(desc)}</p></div>${muted('Set up')}${icon('ChevronRight',15)}`,'provider',name,'setting-row')).join('')+
    setting('Add an account','Another Claude, ChatGPT or Google AI login.',open('Add','account-info')),
    'for agents on this computer',open('Check again','check-models'))+
    block('Your API keys',setting('No API keys connected','Your provider bills you. Key entry is disabled on this server.',open('Providers','provider','OpenCode free models, Ollama')))+
    block('On Agently',setting('Cloud models','Hosted runs and plan credits require a connected account.',open('Billing','go','settings/billing')))+
    block('When your plan runs out',setting('Fallback','Failed runs stay visible with a retry option. There is no automatic provider switch.',muted('Off')))
}
on('provider',name=>{
  const [cli,desc]=providers[name], openCode=cli==='OpenCode'
  const models=s.session.capabilities.models.slice(1)
  const setup=`<p class="dialog-hint">${h(desc)}</p>
    ${openCode?`<div class="setting-box">
      ${setting('OpenCode free models','Hosted models may share submitted content with providers.',muted('Disconnected'))}
      ${setting('Ollama',models.length?models.join(', '):'No local models configured.',open('Check again','check-models'))}
      ${setting('GitHub Copilot','Browser sign-in required.',open('Sign in','account-info'))}
      ${keyLabels.map(k=>setting(k,'Provider API key.',open('Add key','key-info',k))).join('')}
      ${setting('Agent browser','Read-only pages on permitted sites.',muted('Local'))}</div>`:
      name!=='Your Grok plan'?button(icon('Plus')+' Add account','account-info','','btn'):''}
    <div class="setting-box">
      ${setting(cli,'On this computer',muted('Not set up'))}
      <div class="stack card"><h4>${cli}</h4>
        <p class="dialog-hint">This build cannot install or sign into ${h(cli)}. No account is connected.</p>
        ${openCode?`<p class="dialog-hint">An operator can expose an existing Ollama model using AGENTLY_OLLAMA_MODELS. Local tools work independently.</p>`:''}
      </div>
      ${setting('Use another installation','Managed by the local server operator.',muted('Unavailable'))}
    </div>`
  dialog(name,setup,{form:false,cls:'side-sheet provider-sheet',width:450})
})
on('check-models',async()=>{
  const result=await api('models')
  info('Local models',result.enabled?result.available.length?'Available through Ollama · '+result.available.join(', '):'No configured models responded.':'No Ollama models are enabled on this server. Local tools are available.')
})
on('account-info',()=>info('Account not connected',disconnected))
on('key-info',key=>info(key+' API key',disconnected))
export function billing(){
  return block('Plan',setting('Local workspace','No billing account or subscription is linked.',muted('Disconnected'))+
    setting('Usage',all('job').filter(j=>j.started).length+' visible runs. Local tools do not use hosted credits.',muted('0 credits')))+
    block('Invoices',setting('No invoices','Billing history, payments and plan changes require an authorized billing provider.'))+
    block('Models',setting('Plans and keys','Review local capabilities.',open('Open','go','settings/plans',true)))
}
export function connected(){
  const outside=all('outside')
  return block('Outside agents',(outside.length?outside.map(a=>setting(a.name,a.operator||a.url,open('Open','outside',a.id))).join(''):
    setting('No outside agents yet','Add a public Agent Card by address. Connections require a server allowlist.')),'',open('Connect your agents','outside-form'))+
    block('Access code',setting('Agent access code','Requests to join require a trusted identity service.',muted('Unavailable')))+
    block('Your AI apps',setting('Connect your AI app','Claude Desktop, ChatGPT and Codex require scoped access grants.',muted('Disconnected')))
}
export function connections(){
  return block('Apps',setting('No app yet','Check which tools are available in Marketplace.',open('Browse apps','go','marketplace/apps'))+
    setting('Import from ChatGPT or Claude','Review memories you paste into the Brain.',open('Import','import-memories')),'each asks before it changes anything')+
    block('Custom MCP servers',setting('This computer only','Local and remote MCP transports require a configured host. Tools, prompts and credentials are unavailable.',muted('Disconnected')),'extra tools your agents can use')+
    block('Tools that read your Brain',setting('Connect a tool','No external AI tool has a grant to read your Brain.',muted('Disconnected')))
}
on('outside-menu',(_,el)=>menu(el,row('Plus','Add an outside agent','outside-setup'),{width:216}))
on('outside-setup',()=>{
  navigate('settings/connected')
  const show=()=>guard(fire)('outside-form')
  window.addEventListener('hashchange',show,{once:true})
})
on('outside-form',()=>{
  const form=dialog('Add an outside agent',`<p class="dialog-hint">Add an agent that runs on another server. Paste its public Agent Card address. Each connection stays private to this workspace identity.</p>
    ${field('url','Agent Card address','','placeholder="https://" type="url" required autofocus maxlength="2048"')}
    <small>Usually ends in /.well-known/agent-card.json</small>
    ${field('operator','Who runs it','','maxlength="100"')}
    <small>Optional. Its card usually says.</small>
    ${select('signIn','How it signs you in',['None','An API key','A bearer token','OAuth client credentials'],'None')}
    <div class="auth-method"></div>
    ${footer('Add agent','Cancel','disabled')}`,{
      cls:'outside-form',width:450,submit:async data=>{
        if(data.signIn!=='None')return false
        await api(path()+'/outside',{url:data.url,operator:data.operator})
        await refresh()
      }
    })
  function update(){
    const auth=form.elements.signIn.value
    const creds=auth!=='None'
    $('.auth-method',form).innerHTML=creds?`<p class="dialog-hint">${disconnected}</p>
      ${(auth==='OAuth client credentials'?['Client ID','Client secret','Token URL']:[auth==='An API key'?'API key':'Bearer token']).map(k=>`<label class="field">${k}<input disabled placeholder="Credential storage unavailable"></label>`).join('')}`:
      '<small>Only enabled origins with no sign-in are available. No conversation history is shared.</small>'
    $('[type=submit]',form).disabled=creds||!form.elements.url.value.trim()
  }
  form.oninput=update
  update()
})
on('outside',id=>{
  const obj=get(id)
  const posts=all('outsideTurn').filter(t=>t.agent===id)
  dialog(obj.name,`<p class="dialog-hint">${h(obj.description)}</p><small>${h(obj.operator||obj.url)}</small>
    ${posts.map(t=>`<div class="card stack"><strong>${h(t.prompt)}</strong><p>${h(t.result)}</p></div>`).join('')}
    ${area('prompt','New message','','required maxlength="6000"')}
    <small>Only the message above goes to ${h(obj.endpoint)}. This agent has no file, Brain, room or tool access.</small>
    <div class="line">${button('Disconnect','outside-delete',id,'quiet danger')}<button type="submit" class="primary">Review message</button></div>`,{
    submit:({prompt})=>confirmAction('Send this message to '+obj.name+'?',prompt,'Send',async()=>{
      await api(path()+'/outside/'+id,{prompt})
      await refresh()
      await fire('outside',id)
    })
  })
})
on('outside-delete',id=>confirmAction('Disconnect agent?','This also removes the local transcript.','Disconnect',()=>action('outside.remove',rev(get(id))),true))
