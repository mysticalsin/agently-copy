import {api} from './api.js'
import {s,navigate,switchWorkspace} from './state.js'
import {pruneDrafts} from './session-drafts.js'
import {$,button,dialog,dismiss,field,footer,h,on} from './ui.js'

const tabs=window.BroadcastChannel?new BroadcastChannel('agently.account'):null
function closeLocalSession(broadcast=true){
  if(s.closed)return
  s.closed=true
  const user=s.session?.user
  if(user&&broadcast)tabs?.postMessage(user.instance)
  window.dispatchEvent(new Event('workspace-changing'))
  pruneDrafts({workspaces:[]})
  if(user)try{localStorage.removeItem('workspace-'+user.address)}catch{}
  s.drafts.clear()
  if(window.agentlyCompanion)return window.agentlyCompanion.close()
  location.replace('/closed.html')
}
window.addEventListener('account-closed',()=>closeLocalSession())
tabs?.addEventListener('message',event=>{
  if(event.data&&event.data===s.session?.user.instance)closeLocalSession(false)
})

function spaces(list){
  return list.map(w=>`<div class="line"><strong class="fill">${h(w.name)}</strong>
    ${w.action==='blocked'?button('Manage people','resolve-owner',w.id,'btn'):
      `<span class="${w.action==='delete'?'danger':''}">${w.action==='delete'?'Delete workspace':'Leave workspace'}</span>`}</div>`).join('')
}
on('resolve-owner',async wid=>{
  dismiss()
  if(wid!==s.ws?.id)await switchWorkspace(wid)
  if(wid===s.ws?.id)navigate('settings/workspace')
})

on('delete-account',async()=>{
  const actor=s.session.user.instance
  const body=dialog('Delete your local account?',`<p role="status">Checking your workspaces…</p>`,{form:false})
  const review=await api('account/removal')
  if(!body.isConnected || !$('#dialog[open]') || actor!==review.instance)return
  if(review.blocked){
    return dialog('Transfer ownership first',`
      <p>You own workspaces with other people. Choose a new owner or delete each workspace in Workspace settings before deleting this account.</p>
      ${spaces(review.spaces.filter(w=>w.action==='blocked'))}
      <footer class="form-end">${button('Cancel','dismiss','','quiet')}</footer>`,{form:false,width:486})
  }
  dialog('Delete your local account?',`
    <p>Deleting this account permanently removes your profile, private chats, notes, files, agents and invitations from this local database. This can’t be undone.</p>
    <div class="stack">${spaces(review.spaces)}</div>
    <p class="dialog-hint">${review.spaces.some(w=>w.action==='leave')?`Shared work stays with its audience. Your shared schedules pass to the workspace or room owner, paused. Private schedules are deleted. `:''}Downloaded copies, existing files on disk and external accounts are unaffected. Requests already sent may finish.</p>
    ${field('email','Type '+review.email+' to confirm','','autocomplete="off" required autofocus spellcheck="false"')}
    ${footer('Delete local account','Cancel','disabled')}`,{
    width:520,cls:'account-removal',
    init:form=>{
      const submit=$('[type=submit]',form)
      submit.classList.add('destructive')
      form.oninput=()=>{submit.disabled=form.elements.email.value!==review.email}
    },
    submit:async({email},form)=>{
      const result=await api('account/removal',{email,review}).catch(err=>{
        if(err.status===409){
          form.oninput=null
          const button=$('[type=submit]',form)
          button.replaceWith(Object.assign(document.createElement('button'),{type:'button',textContent:'Review again',className:'primary'}))
          $('.primary',form).dataset.cmd='delete-account'
        }
        throw err
      })
      if(result.deleted)closeLocalSession()
    }
  })
})
