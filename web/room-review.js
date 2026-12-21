import {get,all,s,action} from './state.js'
import {h,field,footer,dialog,button,rev} from './ui.js'
import {icon} from './icons.js'

export function roomLink(j){
  const room=get(j.roomLink)
  if(!room)return '<small>Room unavailable</small>'
  const first=get(j.briefJob)
  return button(icon('UsersRound',16)+'Open room','agent',room.id,'btn document-chip')+
      (first?button('First request · '+h(first.status),'job',first.id,'btn'):'')
}
export function roomReview(j){
  const pin=j.roomRequest
  const operation={create:'Create room',change:'Change room',delete:'Delete room'}[pin.operation]
  const verdict={create:'Create and post',change:'Apply changes',delete:'Delete room…'}[pin.operation]
  const body={operation,locked:true,verdict,text:j.proposal.text}
  const changed=Object.entries(pin.agents||{}).some(([id,version])=>get(id)?.version!==version)
  const content=pin.contents&&s.ws.entries.filter(item=>item.scope==='room'&&item.room===pin.id&&item.id!==j.id)
  const staleContent=content&&(Object.keys(pin.contents).length!==content.length||
    content.some(item=>pin.contents[item.id]!==item.version))
  const staleRoom=pin.id?get(pin.id)?.version!==pin.version:
    all('room').some(room=>room.name.toLowerCase()===j.proposal.name.toLowerCase())
  if(staleRoom||staleContent||changed){
    return {...body,stale:true,extra:'<p role="status">This room request is out of date. Decline and start again to review current details.</p>'}
  }
  return body
}

export function confirmRoomDeletion(j,key){
  if(roomReview(j).stale)return
  const name=j.proposal.name
  dialog('Delete room?',`<div data-decision="${h(key)}" class="review-target">
    <strong>${h(name)}</strong><p>${h(j.proposal.text)}</p></div>
    ${field('name','Type '+name+' to confirm','','required autofocus maxlength="100" autocomplete="off"')}
    ${footer('Delete room','Keep room','disabled')}`,{
    init:form=>{
      const submit=form.querySelector('[type=submit]')
      submit.classList.add('destructive')
      form.elements.name.oninput=()=>{submit.disabled=form.elements.name.value!==name}
    },
    submit:async({name},panel)=>{
      const marker=panel.querySelector('[data-decision]')
      marker.dataset.sending='true'
      try{
        await action('job.respond',{...rev(j),choice:'delete-room',name})
        document.dispatchEvent(new CustomEvent('sent'))
      }finally{delete marker.dataset.sending}
    }
  })
}
