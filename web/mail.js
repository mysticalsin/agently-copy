import {s,runs,mine,get,action,afterDraw,deferred} from './state.js'
import {icon} from './icons.js'
import {h,$,button,on,fire,dialog,field,area,footer,rev,toast,row,disabled,dismiss} from './ui.js'
import {requestCard,observeRequests} from './decisions.js'

const awaiting=j=>j?.status==='waiting'&&mine(j)&&['draft','email'].includes(j.proposal?.tool)
const pending=(agent,room)=>runs().filter(j=>awaiting(j)&&(room?j.room===room:!j.room&&j.agent===agent))
const addresses=raw=>raw.trim()?raw.split(',').map(value=>value.trim()):[]
function editor(thread,current,replace=false,promise=null){
  const spec=current?.proposal
  const follow=promise?{
    name:('Following up · '+promise.title).slice(0,180),
    text:`Hello,\n\nI’m following up on “${promise.title}”, due ${promise.due}. Could you share an update and let me know when to expect it?\n\nThank you`
  }:null
  const title=promise?'Follow up':replace?'Replace draft':spec?'Edit email draft':'Prepare email draft'
  const message=promise?'A local draft based on your reminder. Review the address and message. Delivery is disconnected.':replace?'This starts with your latest edits. The previous version will close unsent when you replace it.':
    'Enter addresses separated by commas. Delivery is disconnected. Save a local draft after review.'
  const nonce=crypto.randomUUID(), workspace=s.ws.id
  const box=dialog(title,`<p class="dialog-hint">${message}</p>
    ${field('to','To',spec?.to.join(', '),'type="email" multiple required autocomplete="off" autofocus')}
    ${field('cc','Cc',spec?.cc.join(', '),'type="email" multiple autocomplete="off"')}
    ${field('subject','Subject',spec?.name||follow?.name,'required maxlength="180" autocomplete="off"')}
    ${area('text','Message',spec?.text||follow?.text,'required rows="9" maxlength="50000"')}
    ${footer(replace?'Replace draft':spec?'Save edits':'Review in chat')}`,{
    width:550,submit:async values=>{
      const fields={...values,to:addresses(values.to),cc:addresses(values.cc)}
      const job=promise?await action('todo.followup',{...rev(promise),...fields},{nonce}):
        spec?await action(replace?'mail.replace':'mail.edit',{...rev(current),...fields}):
        await action('mail.prepare',{thread,...fields},{nonce})
      if(box.isConnected&&s.ws?.id===workspace){
        if(spec)review(job.id)
        else await fire('job',job.id)
      }
    }
  })
  box.dataset.mailThread=thread
  if(current)box.dataset.mailKey=current.id
  if(promise)box.dataset.promise=promise.id
}
on('mail-new',id=>editor(id))
on('followup-promise',key=>{
  const [id,version]=key.split('|')
  const item=get(id)
  if(!item?.available||item.state!=='open'||item.version!==+version)return toast('Check the latest promise.',true)
  editor(item.thread,null,false,item)
})
function change(key,replace=false){
  const [id,version]=key.split('|')
  const item=get(id)
  if(!awaiting(item)||item.version!==Number(version))return toast('This draft changed. Open the latest version.',true)
  editor(item.thread,item,replace)
}
on('mail-edit',key=>change(key))
on('mail-replace',key=>change(key,true))
afterDraw(()=>{
  const form=$('#dialog[open] [data-mail-thread]')
  if(!form||form.matches('[aria-busy=true]'))return
  if(!get(form.dataset.mailThread)||form.dataset.mailKey&&!awaiting(get(form.dataset.mailKey))||
     form.dataset.promise&&!get(form.dataset.promise)?.available){
    dismiss()
    toast('This draft is no longer available.')
  }
})
export function draftRail(agent,room,files){
  const list=pending(agent.id,room)
  const later=runs().filter(j=>deferred(j)&&j.agent===agent.id&&!room&&mine(j))
  if(!list.length&&!files.length&&!later.length)return `<p class="muted small-copy">Nothing waiting. ${h(agent.name)} never sends on its own.</p>`
  const review=list.length?`<div class="stack">
    <div class="line"><h4>Needs you · ${list.length}</h4>${button('One by one','review-draft',list[0].id,'quiet')}</div>
    ${list.map(j=>`<div class="card stack">
      <strong class="clip">${h(j.proposal.name)}</strong>
      ${j.proposal.to?`<small class="clip">To · ${h(j.proposal.to.join(', '))}</small>`:''}
      <p class="clip">${h(j.proposal.text.split('\n')[0])}</p>
      <div class="line"><small>Needs review</small>${button('Review','review-draft',j.id,'btn')}</div>
    </div>`).join('')}</div>`:''
  const aside=later.length?`<div class="stack"><h4>Set aside · ${later.length}</h4>
    ${later.map(j=>`<div class="line"><span class="fill clip">${h(j.proposal.name)}</span>
      ${button('Restore','restore-decision',j.id+'|'+j.version,'btn')}</div>`).join('')}</div>`:''
  return review+aside+`<div class="stack"><h4>Saved locally · ${files.length}</h4>
    ${files.map(f=>row('Mail',f.name,'preview',f.id,f.mail?'<small>Not sent</small>':'')).join('')}
    <p class="muted small-copy">Mail providers are disconnected. Nothing is sent from this workspace.</p></div>`
}
function review(id){
  const item=get(id)
  if(!awaiting(item))return toast('This request is no longer waiting.')
  const list=pending(item.agent,item.room)
  const index=list.findIndex(i=>i.id===item.id)
  const next=list[(index+1)%list.length]
  const panel=dialog('Review draft',`
    <div class="line"><small>${h(item.agentName)} · ${index+1} of ${list.length}</small>
    ${button('Next'+icon('ChevronRight',14),'review-draft',next.id,'quiet',disabled(list.length<2))}</div>
    ${requestCard(item,true,true)}
    ${button('Open conversation','job',item.id,'quiet')}`,{width:590,form:false,cls:'draft-queue'})
  observeRequests(panel)
  $('pre',panel).focus({preventScroll:true})
}
on('review-draft',review)
