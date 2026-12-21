import {s,all,get,action,navigate,refresh,path} from './state.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,h,button,on,fire,field,area,footer,disabled,dialog,confirmAction,menu,row,guard,rev} from './ui.js'
import {block,setting,open,muted} from './settings-ui.js'

const methods=['None','An API key','A bearer token','OAuth client credentials']
const disconnected='This host cannot store credentials. Only cards with no sign-in are supported. Do not enter a secret.'

export function billing(){
  return block('Plan',setting('Local workspace','No billing account or subscription is linked.',muted('Disconnected'))+
    setting('Usage',all('job').filter(j=>j.started).length+' visible runs. Local tools do not use hosted credits.',muted('0 credits')))+
    block('Invoices',setting('No invoices','Billing history, payments and plan changes require an authorized billing provider.'))+
    block('Models',setting('Plans and keys','Review local capabilities.',open('Open','go','settings/plans',true)))
}
export function connected(){
  const outside=all('outside')
  return block('Outside agents',(outside.length?outside.map(a=>setting(a.name,a.operator||a.url,open('Open','outside',a.id))).join(''):
    setting('No outside agents yet','These agents run on their operator’s servers. Add a public Agent Card by address. Only servers enabled by your local operator are reachable.')),'',button(icon('Cloud',15)+' Connect your agents','outside-form','','quiet'))+
    block('Access code',setting('Agent access code','Approving requests to join requires a trusted identity service.','<button type="button" disabled class="btn">Make a code</button>'))+
    block('Your AI apps',setting('Connect your AI app','To connect Claude Desktop, ChatGPT or Codex you need a trusted account and a way to grant access to individual rooms. This server has no such grants.',muted('Disconnected'),'','Plus'))
}
export function connections(){
  return block('Apps',setting('No app yet','Check which tools are available in Marketplace.')+
    setting('Import from ChatGPT or Claude','Review memories you paste into the Brain.',open('Import','import-memories'),'','Download'),'each asks before it changes anything')+
    block('Custom MCP servers',setting('This computer only','Connecting a Model Context Protocol server gives a client access to its tools. A private server may only be reachable from this computer or network. Check its address and the data each tool needs before allowing a call. No connected server can see your other conversations.','','','Laptop')+
      setting('Connect a custom MCP','Review a server and the tools it offers. No credentials are stored on this server.',muted('Disconnected'),'','Plus'),'extra tools your agents can use')+
    block('Tools that read your Brain',setting('Connect a tool','This host issues no keys. A trusted local client can read shared knowledge over standard input and output.',s.ws.admin?open('Local setup','brain-client'):muted('Admin only'),'','Plus'),'no hosted grants')
}
on('brain-client',async(_,el)=>{
  const wid=s.ws.id
  const {knowledge,skills,revision}=await api(path()+'/brain-client')
  if(!el?.isConnected||s.ws?.id!==wid||!s.ws.admin)return
  const items=(list,cmd)=>list.map(v=>`<div class="line">${button(h(v.title||v.name),cmd,v.id,'link')}<small>${h(v.type||(v.builtIn?'Built-in':'Workspace'))}</small></div>`).join('')
  dialog('Read the Brain locally',`
    <p class="dialog-hint">A trusted local MCP client can start a read-only process for ${h(s.ws.name)}. Opening this preview connects nothing. Only use a client you trust with all the items below.</p>
    <div class="card stack">
      <strong>Approved knowledge · ${knowledge.length}</strong>
      ${items(knowledge,'knowledge')||'<small>No shared knowledge available.</small>'}
      <strong>Enabled skills · ${skills.length}</strong>
      ${items(skills,'skill')||'<small>No shared skills enabled.</small>'}
    </div>
    <p>Personal notes, room content, agent-specific material and items waiting for review stay out. Future changes apply to the next request.</p>
    <div class="line"><small>Snapshot ${revision}</small>${button(icon('RefreshCw',14)+' Refresh','brain-client','','quiet')}</div>
    <details><summary>Local process details</summary>
      <div class="stack"><p>From the project folder, the operator can run <code>python3 -m app.brain_mcp</code> with these arguments.</p>
      ${field('workspace','Workspace ID',wid,'readonly')}
      <small>Set --workspace to the ID above, --db to the existing local database, --user to the owner or admin address and include --shared-read-only. The app cannot monitor external processes. Stop the client to end its session.</small>
      </div>
    </details>
  `,{form:false,width:490})
})
on('outside-menu',(_,el)=>menu(el,row('Plus','Add an outside agent','outside-setup'),{width:216}))
on('outside-setup',()=>{
  navigate('settings/connected')
  const show=()=>guard(fire)('outside-form')
  window.addEventListener('hashchange',show,{once:true})
})
on('outside-form',()=>{
  const form=dialog('Add an outside agent',`<p class="dialog-hint">Add an agent that runs on another server. Paste its public Agent Card address. Each connection stays private to this workspace identity.</p>
    ${field('url','Agent Card address','','placeholder="https://" type="url" required autofocus maxlength="2048" autocomplete="off" aria-describedby="card-address-help"')}
    <small id="card-address-help">Usually ends in /.well-known/agent-card.json</small>
    ${field('operator','Who runs it','','maxlength="100"')}
    <small>Optional. Its card usually says.</small>
    <input type="hidden" name="signIn" value="None">
    <div class="field"><span id="sign-in-label">How it signs you in</span>
      ${button('<span id="sign-in-value">None</span>'+icon('ChevronDown',13),'outside-methods','','method-choice','aria-labelledby="sign-in-label sign-in-value" aria-haspopup="menu" aria-expanded="false" aria-describedby="sign-in-help"')}</div>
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
    $('#sign-in-value',form).textContent=auth
    $('.auth-method',form).innerHTML=creds?`<small id="sign-in-help">${disconnected}</small>
      ${(auth==='OAuth client credentials'?['Client ID','Client secret','Token URL']:[auth==='An API key'?'API key':'Bearer token']).map(k=>`<label class="field">${k}<input disabled autocomplete="off" aria-describedby="sign-in-help" placeholder="Credential storage unavailable"></label>`).join('')}`:
      '<small id="sign-in-help">Only enabled origins with no sign-in are available. No conversation history is shared.</small>'
    $('[type=submit]',form).disabled=creds||!form.elements.url.value.trim()
  }
  form.oninput=e=>{
    if(e.target.name==='signIn')update()
    else $('[type=submit]',form).disabled=form.elements.signIn.value!=='None'||!form.elements.url.value.trim()
  }
  update()
})
on('outside-methods',(_,el)=>{
  const value=el.form.elements.signIn.value
  const popup=menu(el,methods.map(name=>button(`<span>${h(name)}</span>${name===value?icon('Check',15):''}`,
    'outside-method',name,'menu-item',`role="menuitemradio" aria-checked="${name===value}"`)).join(''),
    {width:el.offsetWidth,label:'How it signs you in'})
  $('[aria-checked=true]',popup).focus()
})
on('outside-method',method=>{
  const control=$('.method-choice')
  const input=control.form.elements.signIn
  input.value=method
  input.dispatchEvent(new Event('input',{bubbles:true}))
  control.focus()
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
