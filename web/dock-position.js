// A pointer drag and keyboard movement share the same save queue. The desired
// position survives redraws until the last write and its refresh have finished.
import {s,action,afterDraw} from './state.js'
import {$,clamp,guard} from './ui.js'

let drag,pending,consumed
const position=()=>pending?.value??s.ws.personal.dockY
export function paint(){
  const box=$('.dock-assembly')
  if(!box||!s.ws)return
  const margin=Math.min(innerHeight/2,box.clientHeight/2+10)
  const y=clamp(drag?.to??innerHeight*position()/100,margin,innerHeight-margin)
  box.style.top=y+'px'
  const nav=$('.agent-dock',box)
  nav.setAttribute('aria-busy',String(!!pending||drag?.to!=null))
  const chat=$('.float-chat',box)
  if(!chat)return
  const trigger=$('.dock-face.active',box)?.getBoundingClientRect()
  const origin=box.getBoundingClientRect().top
  const center=trigger?trigger.top+trigger.height/2:y
  const gap=chat.offsetHeight/2+10
  chat.style.top=(clamp(center,gap,innerHeight-gap)-origin)+'px'
}
function save(percent){
  const value=clamp(percent,0,100)
  if(pending){
    pending.value=value
    paint()
    return
  }
  const item=pending={value,previous:s.ws.personal.dockY,wid:s.ws.id}
  paint()
  guard(async()=>{
    try{
      while(pending===item && item.wid===s.ws?.id && item.value!==item.previous){
        const next=item.value
        await action('settings',{group:'personal',values:{dockY:next},previous:{dockY:item.previous}},{session:true})
        item.previous=next
      }
    }finally{
      if(pending===item){
        pending=null
        paint()
      }
    }
  })()
}
function end(){
  const id=drag?.id
  drag=null
  if(id!=null && document.body.hasPointerCapture(id))document.body.releasePointerCapture(id)
}
function cancel(){
  end()
  paint()
}
afterDraw(paint)
// Focus can be restored with preventScroll after a redraw. Scroll the dock
// itself if a pinned face moved outside its bounds, including after a resize.
function reveal(button){
  button?.scrollIntoView({block:'nearest',inline:'nearest'})
}
document.addEventListener('focusin',e=>{
  if(e.target.matches('.agent-dock button'))reveal(e.target)
})
window.addEventListener('resize',()=>{
  reveal($('.agent-dock button:focus')||$('.dock-face.active'))
  paint()
})
window.addEventListener('blur',cancel)
window.addEventListener('workspace-changing',()=>{
  pending=null
  end()
})
document.addEventListener('scroll',event=>{
  if(event.target.matches?.('.agent-dock'))paint()
},true)
document.addEventListener('pointerdown',e=>{
  if(!e.isPrimary||e.button!==0)return
  consumed=null
  const nav=e.target.closest('.agent-dock')
  if(!nav || drag)return
  drag={id:e.pointerId,y:e.clientY,initial:nav.getBoundingClientRect().top+nav.clientHeight/2}
})
document.addEventListener('pointermove',e=>{
  if(drag?.id!==e.pointerId)return
  if(drag.to==null){
    if(Math.abs(e.clientY-drag.y)<5)return
    consumed=e.pointerId
    document.body.setPointerCapture(e.pointerId)
  }
  drag.to=clamp(drag.initial+e.clientY-drag.y,0,innerHeight)
  paint()
})
document.addEventListener('pointercancel',e=>{if(drag?.id===e.pointerId)cancel()})
document.addEventListener('pointerup',e=>{
  if(drag?.id!==e.pointerId)return
  const value=drag.to!=null?Math.round(100*(drag.initial+e.clientY-drag.y)/innerHeight):null
  end()
  if(value!=null)save(value)
})
document.addEventListener('click',e=>{
  if(consumed!=null && e.detail && (e.pointerId==null||e.pointerId===consumed)){
    consumed=null
    e.preventDefault()
    e.stopImmediatePropagation()
  }
},true)
document.addEventListener('keydown',e=>{
  if(e.key==='Escape' && drag){
    e.preventDefault()
    e.stopImmediatePropagation()
    cancel()
    return
  }
  if(e.defaultPrevented||!e.target.closest('.agent-dock')||!e.altKey||e.ctrlKey||e.metaKey)return
  const positions={PageUp:position()-5,PageDown:position()+5,Home:0,End:100}
  if(!Object.hasOwn(positions,e.key))return
  e.preventDefault()
  save(positions[e.key])
},true)
