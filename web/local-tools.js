// Server-defined descriptions are inert text. A tool review never includes the
// composer draft, previous replies, attachments or a generated model request.
import {s,all,get,mine,path,refresh,action,afterDraw} from './state.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,on,h,fire,button,dialog,dismiss,field,select,row,disabled,confirmAction,footer,rev,date,clock,toast} from './ui.js'
import {block,setting,open} from './settings-ui.js'

const enabledNote='Only exact local URLs enabled by the operator are reachable. Never enter secrets or sign-in links.'
const offNote='Local service access is off. The operator must enable one exact loopback URL with --tool-url before you can connect.'
const limited='Only stateless, no-auth JSON services with explicitly local read tools are supported.'
const title=server=>!server.available?'Access off':server.failure?'Error':'Connected'
const live=server=>server?.available&&!server.failure

export function localTools(){
  return block('Custom MCP servers',setting('This computer only',
    'A tool running on this computer can read the arguments you approve in your own agent chats. Review each request, even with Just do it. Read only mode, schedules and rooms have no access. Only connect a service you trust. Check each tool’s description and arguments. The server labels its own tools and can be wrong.','','','Laptop')+
    all('toolServer').map(server=>setting(server.name,server.failure||server.url,open(title(server),'tool-detail',server.id,true),'','Plug')).join('')+
    setting('Connect a custom MCP','Add a local service by its URL and choose which read tools to show in your agents’ Apps panel.',open('Connect','tool-connect'),'','Plus'),
    'extra tools your agents can use')
}
on('tool-connect',()=>{
  const can=s.session.capabilities.localTools
  const wid=s.ws.id
  const form=dialog('Connect a custom MCP',`<p class="dialog-hint">${h(limited)}</p>
    ${field('name','Name','','required maxlength="80" autocomplete="off" autofocus')}
    ${field('url','Server URL','','type="url" required maxlength="255" placeholder="http://127.0.0.1:8000/mcp" autocomplete="off"')}
    ${select('auth','Authentication',['No sign-in','Sign in (OAuth)','API key header'],'No sign-in')}
    <p class="auth-note" role="status"></p>
    ${footer('Connect','Cancel','disabled')}`,{submit:async({url,name,auth},box)=>{
      if(!can||auth!=='No sign-in'||s.ws.id!==wid)return false
      const data=await api(path()+'/local-tools',{url,name})
      if(wid!==s.ws?.id)return
      await refresh(true)
      if(box.isConnected && wid===s.ws?.id)show(data.id)
    }})
  function check(){
    const e=form.elements, auth=e.auth.value==='No sign-in'
    $('.auth-note',form).textContent=auth?(can?enabledNote:offNote):
      'Sign-in and secure credential storage are unavailable. Do not paste keys into the address.'
    $('[type=submit]',form).disabled=!auth||!can||!e.name.value.trim()||!e.url.value.trim()
  }
  form.oninput=check
  check()
})

function show(id,focus=''){
  const server=get(id)
  if(!server)return dismiss()
  const status=server.available?server.failure:offNote
  const list=server.tools.map(spec=>{
    const hint=spec.unavailable||'Read-only · Asks first'
    return `<div class="card stack">
      <div class="line"><strong>${h(spec.name)}</strong>
        ${button('<i></i>','tool-switch',spec.name,'switch',`role="switch" aria-label="${h(spec.name)}" aria-checked="${server.enabled.includes(spec.name)}" ${disabled(!live(server)||spec.unavailable)}`)}
      </div>
      ${spec.description?`<p class="prewrap">${h(spec.description)}</p>`:''}
      <small>${h(hint)}</small>
    </div>`
  }).join('')
  const box=dialog(server.name,`
    <p>${h(server.url)}</p>
    <div class="line"><span class="pill">${title(server)}</span><small>Checked ${date(server.checked)} · ${clock(server.checked)}</small></div>
    ${status?`<p role="status">${h(status)}</p>`:''}
    <div class="line"><h3>Tools</h3>${button(icon('RefreshCw',14)+' Refresh tools','tool-refresh',id,'quiet',disabled(!server.available))}</div>
    ${list||'<small>No tools available.</small>'}
    <p class="dialog-hint">Find enabled tools in a private chat’s Apps panel. Refreshing, switching or disconnecting cancels outstanding local reviews. A request already sent may still finish.</p>
    <footer class="line">${button('Disconnect','tool-disconnect',id,'quiet danger')}${button('Done','dismiss','','primary')}</footer>
  `,{width:490,form:false,cls:'tool-detail'})
  box.dataset.server=id
  box.dataset.version=server.version
  if(focus)$('[data-key="'+CSS.escape(focus)+'"]',box)?.focus()
}
on('tool-detail',id=>show(id))
async function edit(el,callback){
  const box=el.closest('.dialog-body'), id=box.dataset.server
  const before={id,version:Number(box.dataset.version)}
  box.setAttribute('aria-busy','true')
  el.disabled=true
  try{
    await callback(before)
    if(box.isConnected)show(id,el.dataset.key)
  }finally{
    box.removeAttribute('aria-busy')
    el.disabled=false
  }
}
on('tool-switch',(name,el)=>edit(el,versions=>action('tool.switch',{
  ...versions,name,enabled:el.getAttribute('aria-checked')!=='true'
})))
on('tool-refresh',(_,el)=>edit(el,async values=>{
  const wid=s.ws.id
  await api(path()+'/local-tools/refresh',values)
  if(wid===s.ws?.id)await refresh(true)
}))
on('tool-disconnect',id=>{
  const versions=rev(get(id))
  confirmAction('Disconnect this server?','Pending requests will be cancelled. Previous receipts stay in your private chats.',
    'Disconnect',()=>action('tool.disconnect',versions),true)
})

export function toolRail(thread,agent){
  const servers=all('toolServer')
  if(!servers.length)return ''
  const blocked=thread.room||!mine(thread)||!mine(agent)||agent.permission==='Read only'||thread.closed
  const note=blocked?'Use a private chat with one of your own agents in Ask me first or Just do it mode.':
    'Each read requires your approval. No other messages or attachments are sent.'
  return `<div class="stack"><p class="small-copy muted">${note}</p>${servers.map(server=>`
    <h4>${h(server.name)}</h4>${live(server)&&server.enabled.length?server.enabled.map(name=>
      row('Plug',name,'tool-form',[server.id,server.version,name,thread.id].join('|'),'<small>Asks first</small>',disabled(blocked))).join(''):
      button(live(server)?'Choose tools':title(server),'tool-detail',server.id,'quiet')}`).join('')}
    ${button('Manage connections','go','settings/connections','quiet')}
    ${button(icon('Plus',14)+' Connect an app','go','marketplace/apps','quiet panel-add')}</div>`
}
function input(spec,i){
  const name='param'+i,label=spec.key+(spec.required?'':' (optional)')
  const attrs=(spec.required?'required ':'')+(i?'':'autofocus ')+'autocomplete="off"'
  if(spec.choices||spec.type==='boolean'){
    const choices=spec.choices||[true,false]
    return select(name,label,[['','Choose…'],...choices.map(c=>[JSON.stringify(c),String(c)])],'',attrs)
  }
  const type=spec.type==='string'?`maxlength="${Math.min(8000,spec.maxLength??8000)}" minlength="${spec.minLength??0}"`:
    `type="number" step="${spec.type==='integer'?'1':'any'}" min="${spec.minimum??''}" max="${spec.maximum??''}"`
  return field(name,label,'',attrs+' '+type)
}
on('tool-form',key=>{
  const [id,version,name,thread]=key.split('|')
  const server=get(id)
  if(!live(server)||String(server.version)!==version)return toast('Reopen the updated tool list.',true)
  const spec=server.tools.find(t=>t.name===name)
  const nonce=crypto.randomUUID()
  const form=dialog(name,`<small>${h(server.name)} · ${h(server.url)}</small>
    <p class="prewrap">${h(spec.description)}</p>
    ${spec.fields.map((f,i)=>input(f,i)+(f.description?`<small>${h(f.description)}</small>`:'')).join('')}
    <p class="dialog-hint">Review the arguments in chat before anything is sent. Do not enter private information or credentials.</p>
    ${footer('Review in chat')}`,{submit:async values=>{
      const args={}
      spec.fields.forEach((f,i)=>{
        const raw=values['param'+i]
        if(raw!=='')args[f.key]=f.choices||f.type==='boolean'?JSON.parse(raw):f.type==='string'?raw:Number(raw)
      })
      const job=await action('tool.review',{...rev(server),name,thread,arguments:args},{nonce})
      if(form.isConnected)await fire('job',job.id)
    }})
  form.dataset.server=id
  form.dataset.version=version
})
afterDraw(()=>{
  const form=$('#dialog[open] [data-server]')
  if(!form || form.matches('[aria-busy=true]'))return
  if(get(form.dataset.server)?.version!==Number(form.dataset.version)){
    dismiss()
    toast('Connection changed. Review the latest tool list.')
  }
})
