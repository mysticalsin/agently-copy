// A job stores the target revision. Render the earlier text directly from
// the visible record, never a stale copy in an approval or a receipt.
import {roomReview} from './room-review.js'
import {folderReview} from './save-file.js'
import {get,action} from './state.js'
import {h,button,dialog,area,footer,rev} from './ui.js'

export function review(j){
  if(!j.proposal)return null
  if(j.roomRequest)return roomReview(j)
  if(j.followupFor){
    const item=get(j.followupFor)
    if(!item?.available||item.version!==j.followupVersion||item.state!=='open'||item.followup!==j.id)
      return {stale:true,extra:'<p role="status">This promise changed. Dismiss this draft and open the current promise.</p>'}
  }
  if(j.folderTarget)return folderReview(j)
  if(j.pageTarget&&j.proposal.tool==='revise'){
    const pin=j.pageTarget, page=get(pin.id)
    const operation='Page revision'
    if(page?.version!==pin.version||page.scope!==pin.scope)
      return {stale:true,operation,extra:'<p role="status">This page changed or is unavailable. Decline this request and start with the current page.</p>'}
    const audience=page.scope==='workspace'?'<p class="danger">Everyone in the workspace will see this new version. The chat stays private.</p>':''
    const extra=`<p><strong>${h(page.name)}</strong> · Version ${pin.version}</p>${audience}
      <div>${button('View current page','preview',page.id,'quiet')}</div>`
    return {extra,operation,verdict:'Update page',text:j.proposal.text}
  }
  if(!j.noteTarget)return null
  const spec=j.noteTarget, note=get(spec.id), source=get(spec.source)
  if(note?.version!==spec.version || source?.version!==spec.sourceVersion || !source?.enabled){
    return {stale:true,operation:'Brain',extra:'<p role="status">This note changed or is unavailable. Decline the request and review it again in Brain.</p>'}
  }
  const forget=j.proposal.tool==='forget'
  const title=`<p><strong>${h(note.title)}</strong> · Version ${spec.version}</p>`
  const warning=forget?`<p class="danger">${h(j.proposal.text)}</p>`:note.inferred?
    '<p>This change returns the note to To review before agents can use it.</p>':''
  const text=forget?note.text:`Saved note\n${note.text}\n\nProposed replacement\n${j.proposal.text}`
  return {extra:title+warning,text,operation:'Brain',verdict:forget?'Forget…':'Update note',locked:forget}
}

export function confirmRemoval(j,key){
  const note=get(j.noteTarget.id)
  if(!note||review(j).stale)return
  dialog('Forget this note?',`<div data-decision="${h(key)}" class="review-target">
    <strong>${h(note.title)}</strong><p>${h(j.proposal.text)}</p><p>You can’t undo this.</p>
    </div>`+footer('Forget permanently','Keep note'),
    {init:panel=>panel.querySelector('[type=submit]').classList.add('destructive'),submit:async(_,panel)=>{
      panel.querySelector('.review-target').dataset.sending='true'
      try{
        await action('job.respond',{...rev(j),choice:'forget'})
        document.dispatchEvent(new CustomEvent('sent'))
      }finally{delete panel.querySelector('.review-target').dataset.sending}
    }})
}

export function editReplacement(j,key){
  const details=review(j)
  if(!details||details.stale||details.locked)return
  dialog(j.folderTarget?'Edit proposed file':'Edit replacement',`<div data-decision="${h(key)}" class="review-target">${details.extra}</div>`+
    area('text',j.folderTarget?'File contents':'Full replacement',j.proposal.text,'autofocus rows="8" required maxlength="50000"')+footer('Save edits'),
    {submit:async({text},panel)=>{
      panel.querySelector('.review-target').dataset.sending='true'
      try{return await action('job.respond',{...rev(j),choice:'edit',text,name:j.proposal.name})}
      finally{delete panel.querySelector('.review-target').dataset.sending}
    }})
}
