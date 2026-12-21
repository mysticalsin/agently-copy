import {s,all,get,draft,mine} from './state.js'
import {ValidationError} from './validation.js'
import {h,on,row,select,dialog,field,area,footer} from './ui.js'
import {focusComposer} from './conversation.js'

function available(id,agent){
  const item=get(id),pending=draft(id)
  if(!item||item.room||item.type==='page'||pending.delegate||pending.handoff||pending.skill||
      !mine(agent)||agent.scope!=='private'||agent.permission==='Read only'||
      !agent.tools.includes('Artifacts'))return []
  const labels=s.session.capabilities.saveFolders||[]
  return all('folder').filter(f=>!f.paused&&labels.includes(f.name)&&mine(f))
}
export function saveChoice(id,agent){
  return available(id,agent).length?row('Folder','Save to a folder…','prepare-save',id):''
}
on('prepare-save',id=>{
  const folders=available(id,get(get(id).target))
  if(!folders.length)throw new ValidationError('No private folder is available for saving.')
  const message=draft(id).text
  dialog('Save to a folder',`<p class="dialog-hint">Prepare a new file in a connected folder on this computer. Send the message to request a separate review.</p>
    ${select('destination','Folder',folders.map(f=>[f.id,f.name]),folders[0].id)}
    ${field('filename','New file name','','required autofocus maxlength="175" placeholder="Meeting notes.md"')}
    <small>Text, Markdown, PDF or Word. Existing names cannot be replaced.</small>
    ${area('contents','Contents',message,'rows="7" maxlength="32000" placeholder="Leave blank to use attached text or answer in chat."')}
    ${footer('Add to message')}`,{width:530,submit:({destination,filename,contents})=>{
      const f=folders.find(f=>f.id===destination)
      const name=filename.trim()
      if(!f||get(f.id)?.paused||!get(f.id))throw new ValidationError('Reopen the folder list.')
      if(!/^[\p{L}\p{N}_][\p{L}\p{N}_. ()-]{0,169}\.(md|txt|pdf|docx)$/iu.test(name))
        throw new ValidationError('Use a simple name ending in .txt, .md, .pdf or .docx.')
      if(message!==draft(id).text)throw new ValidationError('Your message changed elsewhere. Reopen the form first.')
      const command=`/save ${f.name} | ${name} | ${contents}`
      if(command.length>32000)throw new ValidationError('Shorten the message to 32,000 characters.')
      requestAnimationFrame(()=>focusComposer(id,'main',command))
    }})
})

export function folderReview(job){
  const pin=job.folderTarget,folder=get(pin.id)
  const operation='New file on this computer'
  if(!folder||folder.paused||pin.control!==(folder.control||0)||
    !s.session.capabilities.saveFolders?.includes(folder.name)){
    return {stale:true,operation,extra:'<p role="status">This folder changed or is unavailable. Decline this request and review the folder settings.</p>'}
  }
  const extra=`<p><strong>${h(folder.name)} / ${h(job.proposal.name)}</strong></p>
    <small>Create once in this folder. An existing file will stay untouched. New files can sync into your private Brain for review.</small>`
  return {extra,operation,text:job.proposal.text,verdict:'Create file'}
}
