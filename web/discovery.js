import {s,action,draw,afterDraw} from './state.js'
import {$,$$,button,dialog,h,on,select,toast,rev,confirmAction} from './ui.js'
import {editor} from './editor.js'
import {details,results,specFor,report,available,bulkRows} from './discovery-view.js'

let task
function release(state){
  state?.worker?.terminate()
  state?.unlock?.()
}
function clear(){
  release(task)
  task=null
}
window.addEventListener('workspace-changing',clear)
export const reading=()=>task?.running&&task.workspace===s.ws?.id
export function discoveryStatus(){
  if(task?.workspace===s.ws?.id&&task){
    if(task.error)return 'Read failed'
    if(task.saving)return 'Saving matches…'
    if(task.paused)return 'Paused · offline'
    if(task.running)return 'Reading '+task.progress+' of '+task.total
    return task.ready?'Choose how many to read':'Opening export…'
  }
  const last=report()
  if(last){
    const n=last.rows.filter(available).length
    return n+' suggestion'+(n===1?'':'s')
  }
  return ''
}
function readState(){
  if(task.error)return `<p role="alert" class="danger">${h(task.error)}</p>
    <div class="flex end">
      ${task.saved?button('Retry save','discovery-retry','','btn'):''}
      ${button(task.saved?'Close':'Retry','find-reset','','btn')}</div>`
  if(task.running||!task.ready)return `<div role="status" aria-live="polite">${h(discoveryStatus())}</div>
    <progress aria-label="Reading chats" ${task.total?`value="${task.progress}" max="${task.total}"`:''}></progress>
    <small>Only catalog matches, counts and predefined choices can be saved. Closing this tab before the review finishes cancels the reader.</small>
    <div class="flex end">${task.saving?'':button('Stop','find-reset','','quiet')}${button('Run in background','dismiss','','btn')}</div>`
  return `<h3>${task.ready} conversations in your export</h3>
    ${select('count','How many to read',[['recent','The newest ones · '+Math.min(1000,task.ready)],['all','Read all · '+task.ready]],'recent')}
    <p class="dialog-hint">This browser will look for recurring work in your messages. It removes links, email addresses and numbers before matching a fixed list of topics. There is no model call.</p>
    <p>Save suggestions privately in this local workspace for 30 days. Linus can offer one a week. Reading again replaces the previous suggestions.</p>
    <small>Only catalog names, counts, suggested rule labels and frequency choices go to the local app. The original messages stay in the reader.</small>
    <div class="flex end">${button('Cancel','find-reset','','quiet')}${button('Read my chats','discovery-read','','primary')}</div>`
}
function choose(){
  return `<h3>Your chats on this computer</h3>
    <p class="dialog-hint">Automatic history access and plan-based analysis are disconnected. Choose a ChatGPT or Claude export to look for recurring work locally.</p>
    <label class="field">Upload an export<input type="file" accept=".json,.zip"></label>
    <small>Choose conversations.json or an export ZIP up to 50 MB. This tab checks the chat count first. Choose Read my chats to start matching.</small>
    ${report()?button('Back to suggestions','find-agents','','quiet'):''}`
}
function populate(box,fresh=false){
  box.innerHTML=task?readState():report()&&!fresh?results(report()):choose()
  box.dataset.revision=fresh?'new':report()?.id+'|'+report()?.version
  const input=$('input[type=file]',box)
  if(input)input.onchange=()=>read(input.files[0])
}
function render(){
  const box=$('#dialog[open] .discover-body')
  if(box){
    const hadFocus=box.contains(document.activeElement)
    populate(box)
    if(hadFocus)($('select,.primary',box)||$('button',box))?.focus({preventScroll:true})
  }
  const text=$('[data-discovery-status]')
  if(text)text.textContent=discoveryStatus()||'From your chats'
}
afterDraw(()=>{
  const box=$('#dialog[open] .discover-body')
  if(!box||task||box.dataset.revision==='new')return
  if(box.dataset.revision!==report()?.id+'|'+report()?.version)render()
})
export function openDiscovery(file,fresh=false){
  if(file&&task)clear()
  const form=dialog('Find your agents','<div class="discover-body stack"></div>',
    {width:548,form:false,cls:'discovery'})
  populate($('.discover-body',form),fresh)
  if(file)read(file)
}
function read(file){
  if(!file)return
  clear()
  const worker=new Worker('/history-worker.js',{type:'module'})
  const state=task={worker,progress:0,workspace:s.ws.id,previous:report()?.id||'',version:report()?.version||0}
  worker.onmessage=e=>{
    if(task!==state)return
    Object.assign(state,e.data)
    if(state.error)failRead(state,state.error)
    else if(state.results){
      release(state)
      state.progress=state.total
      state.saved={total:state.total,rows:state.results,previous:state.previous,version:state.version}
      if(!state.paused)persist(state)
    }else if(state.running){
      // Keep keyboard focus on Stop or Run in background as progress changes.
      for(const item of $$('[data-discovery-status],.discover-body [role=status]'))item.textContent=discoveryStatus()
      const bar=$('.discover-body progress')
      if(bar)bar.value=state.progress
    }else render()
  }
  worker.onerror=()=>failRead(state,'Could not open the local reader.')
  worker.postMessage({file})
  render()
}
function failRead(state,message){
  if(task!==state)return
  release(state)
  state.error=message
  state.saving=state.running=false
  draw()
  render()
}
async function persist(state){
  if(task!==state||state.saving)return
  state.saving=true
  state.error=''
  render()
  try{
    await action('discovery.save',state.saved)
    if(task!==state)return
    clear()
    draw()
    render()
    if(!$('.discover-body'))toast('Agent suggestions ready in Marketplace')
  }catch(e){
    if(e.status===409)state.saved=null
    failRead(state,e.message)
  }
}
on('find-agents',()=>openDiscovery())
on('discovery-new',()=>openDiscovery(null,true))
on('find-reset',()=>{clear();draw();openDiscovery()})
on('discovery-retry',()=>persist(task))
on('discovery-read',async()=>{
  const state=task
  if(!state?.ready||state.running)return
  const recent=$('.discover-body select').value==='recent'
  state.total=recent?Math.min(state.ready,1000):state.ready
  state.running=true
  state.paused=!navigator.onLine
  draw()
  render()
  function start(){
    if(state.paused)state.worker.postMessage({pause:true})
    state.worker.postMessage({recent})
  }
  if(!navigator.locks)return start()
  try{
    await navigator.locks.request('agently-local-history',{ifAvailable:true},lock=>{
      if(state!==task)return
      if(!lock)return failRead(state,'A read is already running in another tab. Try again once it finishes.')
      return new Promise(resolve=>{state.unlock=resolve;start()})
    })
  }catch{failRead(state,'Could not reserve this browser’s history reader.')}
})
function pause(paused){
  if(!reading()||task.saving)return
  task.paused=paused
  if(task.saved&&!paused)return persist(task)
  task.worker.postMessage({pause:paused})
  render()
}
window.addEventListener('offline',()=>pause(true))
window.addEventListener('online',()=>pause(false))

on('discovery-clear',()=>{
  const record=report()
  if(!record)return
  confirmAction('Clear results?','Remove these suggestions and reminders. Keep the agents, rooms and schedules you chose to create.',
    'Clear results',()=>action('discovery.clear',rev(record)),true)
})
for(const operation of ['skip','undo','later'])on('discovery-'+operation,async template=>{
  const record=report()
  if(!record)return
  await action('discovery.update',{...rev(record),template,operation})
})
function show(rows,multiple=false){
  const record=report()
  if(!record||!rows.length||rows.some(row=>!row||!available(row)))return openDiscovery()
  dialog(multiple?'Hire all available agents':'Job details',details(rows,multiple),{
    cls:'side-sheet discovery-hire',width:490,submit:async(_,form)=>{
      const choices=$$('[data-found]',form).map(box=>({
        template:box.dataset.found,rules:$$('input[name=rule]:checked',box).map(input=>input.value),
        pausedSchedule:!!$('input[name=paused]:checked',box),zone:s.ws.personal.zone==='Automatic'?
          Intl.DateTimeFormat().resolvedOptions().timeZone:s.ws.personal.zone}))
      await action('discovery.hire',{...rev(record),choices})
      if(form.isConnected)openDiscovery()
    }
  })
}
on('discovery-details',name=>show([report()?.rows.find(row=>row.template===name)]))
on('discovery-all',()=>show(bulkRows(report()),true))
on('discovery-review',name=>{
  const spec=specFor(name)
  const row=report()?.rows.find(r=>r.template===name)
  if(!row||!available(row))return openDiscovery()
  const rules=row.rules.map(k=>s.catalog.discoveryRules[k]).join('\n')
  editor({...spec,rules},spec.name)
})
