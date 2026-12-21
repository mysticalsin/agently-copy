// Personal ordering of actionable records. Never copy a job body into the drag state.
import {s,action} from './state.js'
import {$,on,h,ib,guard,fire,announce,disabled} from './ui.js'

let drag,saving
const sel='[data-priority]'
const rows=()=>s.ws.inbox.ids
const order=()=>({version:s.ws.inbox.version,previous:rows()})

export function movable(item,content,index,total,buttons=false){
  const label=item.question||item.title||item.agentName||item.spec?.name||item.field||'Request'
  const tools=buttons?`<div class="flex">
    ${ib('ArrowUp','Move up '+label,'move-up',item.id,'',16,disabled(!index))}
    ${ib('ArrowDown','Move down '+label,'move-down',item.id,'',16,disabled(index===total-1))}</div>`:''
  const active=total>1 && (buttons||!s.filters.customize)
  return `<div class="ranked-row" role="group" aria-label="${index+1} of ${total}" data-priority="${h(item.id)}"
    draggable="${active}" ${active?'aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown"':''}>
    ${content}${tools}</div>`
}
function focus(id,cmd){
  const container=$('#dialog[open] .attention-list')||$('.attention-tickets')
  const group=container&&$('[data-priority="'+CSS.escape(id)+'"]',container)
  if(!group?.offsetHeight){
    $('[data-cmd="attention-list"].all-needs')?.focus()
    return
  }
  const preferred=cmd&&$('[data-cmd="'+cmd+'"]:not(:disabled)',group)
  const control=preferred||$('button:not(:disabled)',group)
  control?.focus({preventScroll:true})
  group.scrollIntoView({block:'nearest'})
}
async function move(id,position,cmd,prior=order()){
  if(saving||position<0||position>=prior.previous.length||prior.previous[position]===id)return
  const task=saving={workspace:s.ws.id}
  try{
    await action('attention.move',{id,position,...prior})
    if(saving!==task||s.ws?.id!==task.workspace)return
    focus(id,cmd)
    const next=rows().indexOf(id)
    if(next!==-1)announce(`Moved to ${next+1} of ${rows().length} for one day.`)
  }finally{if(saving===task)saving=null}
}
on('move-up',id=>move(id,rows().indexOf(id)-1,'move-up'))
on('move-down',id=>move(id,rows().indexOf(id)+1,'move-down'))
on('attention-reset',async()=>{
  const wid=s.ws.id
  await action('attention.reset',{version:s.ws.inbox.version})
  if(s.ws?.id===wid){
    announce('Default ranking restored.')
    if($('#dialog[open] .attention-list'))await fire('attention-list','reorder')
  }
})

document.addEventListener('keydown',event=>{
  if(!event.altKey||event.ctrlKey||event.metaKey||event.defaultPrevented)return
  const group=event.target.closest('[data-priority][draggable=true]')
  if(!group || !['ArrowUp','ArrowDown'].includes(event.key))return
  event.preventDefault()
  const id=group.dataset.priority
  guard(move)(id,rows().indexOf(id)+(event.key==='ArrowUp'?-1:1),event.target.dataset.cmd)
})
function highlight(target){
  $('.ranked-row.over')?.classList.remove('over')
  target?.classList.add('over')
}
function end(){
  highlight()
  drag=null
}
window.addEventListener('workspace-changing',()=>{end();saving=null})
document.addEventListener('dragstart',event=>{
  const item=event.target.closest('[data-priority][draggable=true]')
  if(!item||saving)return
  drag={id:item.dataset.priority,prior:order(),list:item.parentElement}
  event.dataTransfer.effectAllowed='move'
  event.dataTransfer.setData('application/x-agently-item',drag.id)
})
document.addEventListener('dragover',event=>{
  if(!drag)return
  const item=event.target.closest(sel)
  if(!item||item.parentElement!==drag.list)return highlight()
  event.preventDefault()
  event.dataTransfer.dropEffect='move'
  highlight(item)
})
document.addEventListener('drop',event=>{
  const item=event.target.closest(sel)
  if(!drag||!item||item.parentElement!==drag.list)return
  event.preventDefault()
  const {id,prior}=drag
  end()
  guard(move)(id,prior.previous.indexOf(item.dataset.priority),'',prior)
})
document.addEventListener('dragend',end)
