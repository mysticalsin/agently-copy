import {s,draw,afterDraw} from './state.js'
import {$,button,dialog,h,on,field,select,footer} from './ui.js'
import {face} from './icons.js'
import {editor} from './editor.js'

let task
function clear(){
  task?.worker?.terminate()
  task=null
}
afterDraw(()=>{
  if(task && task.workspace!==s.ws?.id) clear()
})
export function discoveryStatus(){
  if(!task||task.workspace!==s.ws.id) return ''
  if(task.error) return 'Read failed'
  if(task.results) return task.results.length+' suggestions'
  if(task.running) return 'Reading '+task.progress+' of '+task.ready
  return task.ready?'Choose how many to read':'Opening export…'
}
function summary(){
  if(task.error) return `<p class="danger" role="alert">${h(task.error)}</p>${button('Retry','find-reset','','btn')}`
  if(task.results){
    const rows=task.results.map(([name,n],index)=>{
      const spec=s.catalog.agents.find(x=>x.name===name)
      return `<div class="line card">
        ${face(spec,30)}<span class="fill">${h(name)}<small class="block-copy">${n} conversations</small></span>
        ${button('Skip','discovery-skip',index,'quiet')}${button('Review agent','discovery-review',name,'btn')}</div>`
    })
    return `<p>Checked ${task.total} conversations for repeated topics.</p>
      ${rows.join('')||'<p class="muted">No more matches in the local catalog.</p>'}
      ${button('Clear results','find-reset','','quiet')}`
  }
  if(task.running || !task.ready) return `<p role="status">${discoveryStatus()}</p>
    <progress value="${task.progress}" max="${task.ready||1}"></progress>
    <div class="flex end">${button('Stop','find-reset','','quiet')}${button('Run in background','dismiss','','btn')}</div>`
  return `<p>${task.ready} conversations in your export</p>
    ${select('count','How many to read',[['recent','The newest ones · '+Math.min(100,task.ready)],['all','Read all · '+task.ready]],'recent')}
    <div class="flex end">${button('Cancel','find-reset','','quiet')}${button('Read my chats','discovery-read','','primary')}</div>`
}
function render(){
  const box=$('#dialog[open] .discover-body')
  if(box && task) box.innerHTML=summary()
  const text=$('[data-discovery-status]')
  if(text) text.textContent=discoveryStatus()||'From your chats'
}
export function openDiscovery(exportFile){
  if(exportFile)clear()
  const start=`<h3>Your chats on this computer</h3>
    <p class="dialog-hint">Automatic history access and plan-based analysis are disconnected. To find recurring topics locally, choose a ChatGPT or Claude export.</p>
    <label class="field">Upload an export<input type="file" accept=".json,.zip"></label>
    <small>Use conversations.json or an export ZIP up to 50 MB. The file stays in this browser tab. Only matching catalog roles and counts are shown. Closing this tab clears the results.</small>`
  const form=dialog('Find your agents',`<div class="discover-body stack">${task?summary():start}</div>`,
    {width:548,form:false,cls:'discovery'})
  const input=$('input[type=file]',form)
  if(input)input.onchange=()=>read(input.files[0])
  if(exportFile)read(exportFile)
  function read(file){
    if(!file) return
    clear()
    const worker=new Worker('/history-worker.js',{type:'module'})
    const state=task={worker,progress:0,workspace:s.ws.id}
    worker.onmessage=e=>{
      if(task!==state) return
      Object.assign(task,e.data)
      if(task.results||task.error) worker.terminate()
      render()
    }
    worker.onerror=()=>{
      if(task!==state) return
      worker.terminate()
      task.error='Could not open the local reader.'
      render()
    }
    worker.postMessage({file})
    render()
  }
}
on('find-agents',()=>openDiscovery())
on('discovery-read',()=>{
  task.running=true
  task.worker.postMessage({recent:$('.discover-body select').value==='recent'})
  render()
})
on('find-reset',()=>{clear();openDiscovery();render()})
on('discovery-skip',i=>{task.results.splice(Number(i),1);render()})
on('discovery-review',name=>{
  const spec=s.catalog.agents.find(v=>v.name===name)
  editor(spec,spec.name)
})
