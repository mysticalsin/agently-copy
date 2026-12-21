import {ValidationError} from './validation.js'
import {s,action,all,get,afterDraw,switchWorkspace} from './state.js'
import {icon} from './icons.js'
import {$,$$,h,on,fire,button,ib,row,menu,dialog,dismiss,field,area,select,checkbox,footer,confirmAction,toast,guard,rev,disabled} from './ui.js'
import {block,setting,open,muted,imageInput} from './settings-ui.js'

function person(m) {
  const manage=s.ws.role==='owner' && m.address!==s.ws.actor || s.ws.role==='admin' && m.role==='member'
  return `<div class="setting-row"><span class="avatar">${h(m.name[0]?.toUpperCase())}</span>
    <div class="fill"><h4>${h(m.name)}${m.address===s.ws.actor?' (you)':''}</h4><p>${h(m.address)}</p></div>
    <span class="pill">${h(m.role)}</span>${manage?ib('Ellipsis','Manage '+m.name,'manage-person',m.address):''}</div>`
}
export function workspaceSettings(){
  const w=s.ws, admin=w.admin, logo=w.workspace.logo, groups=all('group')
  return block('Workspace',
    setting('Logo','',`<div class="flex">${logo?`<img class="logo" src="${h(logo)}" alt="">`:''}
    ${admin?open('Choose logo','logo')+(logo?ib('X','Remove logo','setting','workspace|logo|'):''):''}</div>`)+
    setting('Name','',admin?`<input value="${h(w.name)}" aria-label="Workspace name" data-focus="workspace-name" data-rename maxlength="80" required>`:muted(w.name))+
    setting('Company website',w.workspace.website||'No website yet',admin?open('Edit','site-url'):'')+
    setting('Plan','No paid plan is connected.',open('Billing','go','settings/billing',true)))+
    block('Teams',groups.length?groups.map(g=>setting(g.name,g.people.length+' people',admin?open('Manage','group',g.id):'')).join(''):
      setting('No teams yet','Organize people into groups without changing access.'),'',admin?open('New team','group'):'')+
    block('People',w.members.map(person).join(''),'',admin?button(icon('UserPlus',14)+' Invite','invite','','btn'):'')+
    (w.invitations.length?block('Invitations',w.invitations.map(i=>setting(i.address,'Invited · '+i.role,
      w.role==='owner'||i.role==='member'?`<div class="flex">${open('Change','invite',i.address)}${open('Cancel','revoke',i.address)}</div>`:'')).join('')):'')+
    block('Danger zone',setting('Delete workspace','Permanently remove agents, chats, files, schedules and Brain records.',
      w.role==='owner'?button('Delete workspace…','delete-workspace','','quiet danger'):muted('Owner only')))
}
on('logo',()=>imageInput('logo','workspace'))
document.addEventListener('keydown',e=>{
  if(!e.target.matches('[data-rename]'))return
  if(e.key==='Escape')e.target.value=s.ws.name
  if(e.key==='Enter'||e.key==='Escape')e.target.blur()
})
document.addEventListener('change',guard(async e=>{
  if(!e.target.matches('[data-rename]'))return
  const name=e.target.value.trim(), previous=s.ws.name
  if(!name){e.target.value=previous;return toast('Enter a workspace name.',true)}
  if(name===previous) return
  const key=s.ws.id
  try{await action('workspace.rename',{name,previous},{session:true})}
  catch(err){e.target.value=previous;throw err}
  const el=document.createElement('div')
  el.className='toast flex'
  el.innerHTML='Workspace renamed <button class="link">Undo</button>'
  $('button',el).onclick=guard(async()=>{
    el.remove()
    if(key===s.ws.id)await action('workspace.rename',{name:previous,previous:name},{session:true})
  })
  $('#alerts').append(el)
  setTimeout(()=>el.remove(),4500)
}))
on('invite',address=>{
  const item=s.ws.invitations.find(i=>i.address===address)
  dialog(item?'Change invitation':'Invite people',field('address','Email address',item?.address,'type="email" required autofocus maxlength="200" '+(item?'readonly':''))+
    select('role','Role',s.ws.role==='owner'?[['member','Member'],['admin','Admin']]:[['member','Member']],item?.role)+
    '<p class="dialog-hint">This creates an invitation in the local database. No email is sent. Only the matching server identity can see and accept it.</p>'+footer(item?'Save':'Invite'),{
      submit:async values=>{await action('people.invite',values);toast('Local invitation saved')}
    })
})
on('revoke',address=>confirmAction('Cancel invitation?',address+' will lose this pending invitation.','Cancel invitation',()=>action('people.revoke',{address}),true))
on('manage-person',(address,el)=>{
  const member=s.ws.members.find(m=>m.address===address)
  const next=member.role==='admin'?'member':'admin'
  menu(el,(s.ws.role==='owner'?row('UserRoundCog','Make '+next,'change-role',next+'|'+address)+row('Star','Make owner','change-role','owner|'+address):'')+
    row('Trash2','Remove from workspace','remove-person',address),{align:'end',width:240})
})
on('change-role',key=>{
  const [role,...pieces]=key.split('|')
  const address=pieces.join('|')
  confirmAction('Change role?',role==='owner'?'Transfer ownership to '+address+'? You will become an admin.':address+' will be an '+role+'.',
    'Make '+role,()=>action('people.role',{address,role},{session:true}))
})
on('remove-person',address=>confirmAction('Remove from workspace?',address+' will lose access. Their active jobs will stop.','Remove',()=>action('people.remove',{address}),true))
const choicesForTeam=selected=>s.ws.members.map(m=>checkbox('people',
  h(m.name)+' <small>'+h(m.address)+'</small>',selected.includes(m.address),m.address)).join('')
const rosterKey=()=>JSON.stringify(s.ws.members.map(m=>[m.name,m.address]))
afterDraw(()=>{
  const el=$('#dialog[open] [data-team-roster]')
  if(!el)return
  if(!s.ws?.admin){dismiss();return}
  if(el.dataset.teamRoster===rosterKey())return
  const focused=el.contains(document.activeElement)?document.activeElement.value:null
  const selected=$$('input:checked',el).map(input=>input.value)
  el.dataset.teamRoster=rosterKey()
  el.innerHTML=choicesForTeam(selected)
  if(focused)($$('input',el).find(input=>input.value===focused)||$('input',el))?.focus({preventScroll:true})
})
on('group',id=>{
  const group=get(id)
  dialog(group?'Manage team':'New team',field('name','Name',group?.name,'required autofocus maxlength="80"')+
    `<div class="stack" data-team-roster="${h(rosterKey())}">${choicesForTeam(group?.people||[])}</div>
    ${group?button('Delete team','group-delete',id,'quiet danger'):''}${footer()}`,{
      submit:({name},form)=>action('group.save',{name,people:new FormData(form).getAll('people'),...(group?rev(group):{})})
    })
})
on('group-delete',id=>confirmAction('Delete team?','The group is removed. Members keep their workspace access.','Delete',()=>action('group.delete',rev(get(id))),true))
on('delete-workspace',()=>{
  const w=s.ws
  const form=dialog('Delete workspace?',`<p>Everyone will lose access to ${h(w.name)}. This permanently deletes its conversations, files and settings.</p>
    ${field('name','Type '+w.name+' to confirm','','required autocomplete="off"')}
    ${footer('Delete workspace','Cancel','disabled')}`,{
      submit:async ({name})=>{
        if(s.ws.id!==w.id) throw new ValidationError('Workspace changed.')
        await action('workspace.delete',{name,revision:w.revision},{reload:false})
        localStorage.removeItem('workspace-'+s.session.user.address)
        await switchWorkspace()
      }
    })
  const btn=$('[type=submit]',form)
  btn.classList.add('destructive')
  form.oninput=()=>btn.disabled=form.elements.name.value!==w.name
})
