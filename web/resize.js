// Coalesce repeated keystrokes through the same optimistic version check as
// other preferences. Redraws during a drag must not reset width or focus.
import {s,action,afterDraw} from './state.js'
import {$,clamp,guard} from './ui.js'

const pending=new Map()
let drag
const sign=name=>name==='listWidth'?1:-1
const handle=name=>$('[data-resize="'+name+'"]')
function paint(name,value){
  const el=handle(name)
  if(!el)return
  const n=clamp(value,Number(el.getAttribute('aria-valuemin')),Number(el.getAttribute('aria-valuemax')))
  el.parentElement.style.setProperty(name==='listWidth'?'--list':'--width',n+'px')
  el.setAttribute('aria-valuenow',n)
  el.setAttribute('aria-busy',String(pending.has(name)))
  return n
}
function save(name,value){
  const width=paint(name,value)
  if(width===undefined)return
  let item=pending.get(name)
  if(item){item.width=width;return}
  item={width,previous:s.ws.member[name]}
  pending.set(name,item)
  paint(name,width)
  guard(async()=>{
    try{
      while(pending.get(name)===item && item.width!==item.previous){
        const next=item.width
        await action('settings',{group:'member',values:{[name]:next},previous:{[name]:item.previous}})
        item.previous=next
      }
    }finally{
      if(pending.get(name)===item){
        pending.delete(name)
        if(s.ws && drag?.name!==name)paint(name,s.ws.member[name])
      }
    }
  })()
}
window.addEventListener('workspace-changing',()=>{pending.clear();drag=null})
afterDraw(()=>{
  for(const [name,item] of pending)paint(name,item.width)
  if(drag)paint(drag.name,drag.value)
})
document.addEventListener('pointerdown',e=>{
  const el=e.target.closest('[data-resize]')
  if(!el || e.button!==0 || drag)return
  // Resizing can move a draggable roster row under the original hit point.
  // Prevent native text selection and HTML drag from cancelling this gesture.
  e.preventDefault()
  const name=el.dataset.resize,initial=+el.getAttribute('aria-valuenow')
  drag={name,id:e.pointerId,start:e.clientX,initial,value:initial}
  el.focus()
  document.body.setPointerCapture(e.pointerId)
})
function update(e){
  drag.value=Math.round(drag.initial+sign(drag.name)*(e.clientX-drag.start))
}
document.addEventListener('pointermove',e=>{
  if(drag?.id!==e.pointerId)return
  update(e)
  paint(drag.name,drag.value)
})
document.addEventListener('pointerup',e=>{
  if(drag?.id!==e.pointerId)return
  update(e)
  save(drag.name,drag.value)
  drag=null
})
function cancel(){
  if(!drag)return
  const {name,id}=drag
  drag=null
  paint(name,pending.get(name)?.width??s.ws.member[name])
  if(document.body.hasPointerCapture(id))document.body.releasePointerCapture(id)
}
document.addEventListener('pointercancel',cancel)
document.addEventListener('keydown',e=>{
  if(e.key==='Escape' && drag){
    e.preventDefault()
    cancel()
    return
  }
  const el=e.target.closest('[data-resize]')
  if(!el||e.altKey||e.ctrlKey||e.metaKey)return
  const name=el.dataset.resize
  const step=e.shiftKey?4:16
  const current=+el.getAttribute('aria-valuenow')
  const options={ArrowLeft:current-step*sign(name),ArrowRight:current+step*sign(name),
    Home:+el.getAttribute('aria-valuemin'),End:+el.getAttribute('aria-valuemax')}
  if(Object.hasOwn(options,e.key)){
    e.preventDefault()
    save(name,options[e.key])
  }
})
