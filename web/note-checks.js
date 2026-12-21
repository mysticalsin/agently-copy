import {action,get,afterDraw} from './state.js'
import {icon} from './icons.js'
import {$,on,h,button,date,clock,dialog,dismiss,toast} from './ui.js'

export function noteTicket(check){
  const name=get(check.account)?.title
  return button(`${icon('BookOpen',20)}<span class="fill"><strong>Out-of-date note</strong>
    <span class="clip">${h(name)} · ${h(check.field)}</span></span><small>Review</small>${icon('ChevronRight',14)}`,
    'note-check',check.id,'ticket')
}
on('note-check',id=>{
  const check=get(id)
  if(!check)return toast('This comparison is no longer available.')
  const note=get(check.note), account=get(check.account), source=get(account.source)
  const apply=check.corrected?button('Update the note','update-note',id,'primary'):
    button('Edit note','knowledge-edit',note.id,'primary')
  const link=(obj,cmd)=>button(icon('BookOpen',15)+h(obj.title),cmd,obj.id,'link')
  dialog('Out-of-date note',`
    <p data-note-check="${id}">${h(account.title)} · ${h(check.field)}</p>
    <div class="note-values">
      <section><small>In the note</small><h3>${h(check.previous)}</h3>${link(note,'knowledge')}
        <small>${date(note.updated)} · ${clock(note.updated)}</small></section>
      <section><small>In the account</small><h3>${h(check.current)}</h3>${link(account,'knowledge')}
        <small>${date(account.updated)} · ${clock(account.updated)}</small></section>
    </div>
    <div class="flex"><small>Account source</small>${link(source,'source')}</div>
    <div class="card stack"><small>Current sentence</small><p>${h(check.sentence)}</p>
      ${check.corrected?`<small>Proposed correction</small><p>${h(check.corrected)}</p>`:''}</div>
    <small>Discard leaves your note unchanged. ${note.inferred?'An update will need a new Brain review.':'You can find previous text in the note’s history.'}</small>
    <footer class="form-end">${button('Discard','discard-note',id,'quiet')}${apply}</footer>`,
    {form:false,cls:'note-check',width:520})
})
async function resolve(id,choice,el){
  if(!get(id))return
  el.disabled=true
  try{
    const note=await action('note.decide',{id,choice})
    if(!get(note.id))return
    toast(choice==='discard'?'Suggestion discarded. The note is unchanged.':
      note.state==='pending'?'Updated. Review this note in the Brain.':'Note updated')
  }finally{el.disabled=false}
}
on('discard-note',(id,el)=>resolve(id,'discard',el))
on('update-note',(id,el)=>resolve(id,'update',el))
afterDraw(()=>{
  const open=$('#dialog[open] [data-note-check]')
  if(open&&!get(open.dataset.noteCheck)){
    const changed=!$('#dialog .form-end button:disabled')
    dismiss()
    if(changed)toast('This comparison changed. Review your current items.')
  }
})
