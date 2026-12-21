import {s,draw,path} from './state.js'
import {api,download} from './api.js'
import {$,button,clock,confirmAction,date,dialog,h,on,toast} from './ui.js'
import {setting} from './settings-ui.js'

const active=item=>['queued','preparing'].includes(item?.state)
const size=bytes=>bytes>1048576?(bytes/1048576).toFixed(1)+' MiB':Math.max(1,Math.ceil(bytes/1024))+' KiB'
const when=stamp=>date(stamp)+' · '+clock(stamp)
const count=(value,label)=>value+' '+label+(value===1?'':'s')
export function exportSetting(){
  const item=s.archive
  const label=item?.state==='ready'?'Download':active(item)?'View progress':
    item?.state==='failed'?'Retry':'Request export'
  const hint=item?.state==='ready'?`Your private ZIP is ready. Download by ${when(item.expires)}.`:
    active(item)?'Preparing your local archive…':'Your chats, notes, pages and uploaded files in one local ZIP. Available for seven days.'
  return setting('Export everything',hint,button(label,'export-data','','btn'))
}
function show(){
  const item=s.archive||{state:'none'}
  const pending=active(item),ready=item.state==='ready'
  const message=ready?`<strong>Your export is ready</strong><p>${count(item.records,'record')} · ${count(item.files,'file')} · ${size(item.size)}</p>
    <small>Available until ${when(item.expires)}</small>`:
    pending?`<strong>${item.state==='queued'?'Queued':'Preparing your ZIP'}…</strong>
      <p>You can close this window. This computer needs to be running to finish the export.</p>`:
    item.state==='failed'?`<strong>Export failed</strong><p>${h(item.error)}</p>`:
    item.state==='expired'?'<strong>The last export has expired.</strong>':''
  const submit=ready?`<a class="primary" href="/api/exports/${item.id}" download>Download ZIP</a>`:
    pending?'':button(item.state==='failed'?'Retry export':'Request export','export-request',item.id||'','primary')
  dialog('Export everything',`
    <p>Get the current records you own in your local workspaces. Your ZIP includes JSON, Markdown and original files.</p>
    <p class="dialog-hint">This archive can contain private information. It is stored locally without encryption for seven days. Keep downloaded copies private. No email will be sent.</p>
    <div class="stack" role="status">${message}</div>
    <div class="line"><small>Only this workspace, without files</small>${button('Download JSON','export-current','','quiet')}</div>
    <footer class="flex wrap">
      ${pending||ready?button(ready?'Remove export':'Cancel export','export-remove',item.id,'quiet danger'):''}
      <div class="fill"></div>${button('Close','dismiss','','quiet')}${submit}</footer>`,
    {form:false,width:520,cls:'export-detail',showClose:false})
}
on('export-data',show)
on('export-current',async()=>{
  const id=s.ws.id
  const payload=await api(path()+'/export')
  if(id===s.ws?.id)download('workspace.json',JSON.stringify(payload,null,2),'application/json')
})
function update(archive){
  s.archive=archive
  if(s.page==='settings'&&s.id==='privacy')draw()
  if($('#dialog.export-detail[open]'))show()
}
on('export-request',async(previous,el)=>{
  el.disabled=true
  const current=s.archive,actor=s.ws.actor
  try{
    const result=await api('exports',{previous})
    if(s.ws?.actor===actor&&s.archive===current)update(result)
  }finally{el.disabled=false}
})
on('export-remove',key=>{
  const pending=active(s.archive)
  confirmAction(pending?'Cancel this export?':'Remove this export?',
    'This removes the local archive. Your workspace and any downloaded copies stay unchanged.',
    pending?'Cancel export':'Remove export',async()=>{
      const result=await api('exports/'+key+'/remove',{})
      if(key===s.archive?.id)update(result)
    },true)
})
window.addEventListener('export-status',()=>{
  if(!s.ws||window.agentlyCompanion)return
  if(s.archive.state==='ready')toast('Your export is ready in Settings → Privacy.')
  if(s.archive.state==='failed')toast('Export failed. Open Settings → Privacy to retry.',true)
  update(s.archive)
})
