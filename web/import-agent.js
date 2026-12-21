import {ValidationError} from './validation.js'
import {s,action,get} from './state.js'
import {face,icon} from './icons.js'
import {openDiscovery} from './discovery.js'
import {readAgents,pasted,reviewLines,hasSensitive} from './import-reader.js'
import {$,$$,h,field,area,button,checkbox,select,dialog,footer,guard,disabled,on} from './ui.js'

function pick(){
  const form=dialog('Import agents',`<p class="dialog-hint">Review a local copy before hiring. Keep personal details, keys and account files out of the selection.</p>
    <h3>A file or folder</h3>
    <input type="file" name="source" accept=".md,.txt,.json,.yaml,.yml,.zip" hidden>
    <input type="file" name="folder" webkitdirectory hidden>
    <div class="flex wrap">
      ${button(icon('FileUp')+' Choose a file','choose-agent-file','source','btn')}
      ${button(icon('Folder')+' Choose a folder','choose-agent-file','folder','btn')}
    </div>
    <small>Use Markdown, text, agent JSON, Claude projects, a simple agents.yaml or a ZIP up to 50 MB. Scripts and account settings stay out.</small>
    <p role="status" data-read-state hidden></p>
    <hr>
    ${field('name','Name','Imported agent','required maxlength="64"')}
    ${area('instructions','Paste instructions','','rows="5" required maxlength="50000"')}
    <div class="flex wrap">${button('Your AI history','find-agents','','quiet')}
      ${button('Keep it running there','outside-setup','','quiet')}</div>
    ${footer('Review agent')}`,{
      width:534,
      submit:values=>review(pasted(values.instructions,values.name))
    })
  for(const input of $$('input[type="file"]',form)){
    input.onchange=guard(async()=>{
      if(!input.files.length||!form.isConnected)return
      const folder=input.name==='folder'
      const selected=Array.from(input.files)
      const output=$('[data-read-state]',form)
      output.hidden=false
      output.textContent='Reading selected files in this window…'
      $('.form-error',form).hidden=true
      for(const b of $$('[data-cmd="choose-agent-file"],[type="submit"]',form))b.disabled=true
      try{
        const report=await readAgents(selected,folder)
        if(form.isConnected)review(report,!folder&&selected[0])
      }catch(e){
        if(form.isConnected)throw new ValidationError(e instanceof ValidationError||e.constructor===Error?e.message:'Could not load this file. Try a UTF-8 text file.')
      }finally{
        input.value=''
        output.hidden=true
        for(const b of $$('[data-cmd="choose-agent-file"],[type="submit"]',form))b.disabled=false
      }
    })
  }
}
on('agent-import',pick)
on('choose-agent-file',(name,el)=>el.form.elements[name].click())

function extraRow(item,key) {
  const {kind,name,text,lines,plan}=item
  const caption={page:'Private page',skill:'Private skill · off',schedule:'Schedule · paused'}[kind]
  const details=plan?`<p>${h(plan.frequency)} · ${h(plan.at)} · ${h(plan.zone)}
    ${plan.frequency==='Weekdays'?h(' · '+plan.days.map(k=>['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][k]).join(', ')):''}
    ${plan.frequency==='Monthly'?' · Day '+h(plan.monthDay||1):''}
    ${plan.frequency==='Hourly'?' · Every '+h(plan.interval||1)+'h through '+h(plan.endHour??20)+':59':''}</p>`:''
  return `<div class="extra" data-extra="${key}">
    ${checkbox('include-'+key,`${h(name)} <small>${caption}</small>`,false)}
    <details><summary>Read contents${lines.length?' · Check lines '+lines.join(', '):''}</summary>
      ${details}<pre tabindex="0">${h(text)}</pre></details>
    <div data-ack hidden>${checkbox('read-'+key,'I’ve read this '+kind,false)}</div></div>`
}
function candidate(a,i,report) {
  if(!s.catalog.faces.includes(a.face)||a.face==='orbit')a.face='star'
  const flags=reviewLines(a)
  const selected=report.roles.length===1||report.team||i===0
  const choice=report.roles.length===1?`<strong>${h(a.name)}</strong>`:
    `<label class="check"><input type="${report.team?'checkbox':'radio'}" name="role" value="${i}" ${selected?'checked':''}>${h(a.name)}</label>`
  return `<section class="import-record stack" data-role="${i}">
    <div class="line"><div class="flex">${face(a,28)}${choice}</div><small>${h(a.origin)}</small></div>
    <div class="stack" data-fields>
      ${field('display-'+i,'Name',a.name,'required maxlength="64"')}
      <p>${h(a.purpose)}</p>
      <details ${report.roles.length===1?'open':''}><summary>Instructions${a.rules?' and rules':''}</summary>
        <pre tabindex="0">${h(a.instructions)}${a.rules?'\n\n'+h(a.rules):''}</pre></details>
      ${flags.length?`<details class="check-lines" open><summary>Review these lines · ${flags.length}</summary>
        ${flags.slice(0,20).map(([label,line,text])=>`<p><small>${h(label)} · ${line}</small> ${h(text)}</p>`).join('')}
        ${flags.length>20?'<p>Read the complete instructions above before continuing.</p>':''}</details>`:''}
      ${a.model?'<small>Requested model omitted. The workspace default will be used.</small>':''}
      ${a.extras.map((item,n)=>extraRow(item,i+'-'+n)).join('')}
    </div>
  </section>`
}
function review(report,file){
  if(!report.roles.length&&report.history){
    const panel=dialog('Your AI history',`<p>This export has conversations. Find repeated topics on this computer before choosing an agent.</p>
      <div class="flex end">${button('Cancel','dismiss','','quiet')}<button class="primary" type="button">Find my agents</button></div>`,{form:false})
    $('.primary',panel).onclick=()=>openDiscovery(file)
    return
  }
  const count=report.omitted
  const masked=JSON.stringify(report.roles).includes('[sensitive line removed]')
  const form=dialog('Review the import',`<p class="dialog-hint">Only the information below can come over. Read it for names and sensitive details. No apps, permissions, tools, commands or scripts will be imported.</p>
    ${count?`<div class="stack"><strong>${count} ${count===1?'entry':'entries'} omitted</strong>
      ${Object.entries(report.reasons).map(([reason,n])=>`<small>${n} · ${h(reason)}</small>`).join('')}</div>`:''}
    ${masked?'<p role="status" class="danger">Sensitive lines were removed. Check the remaining text.</p>':''}
    ${report.warnings.map(w=>`<small>${h(w)}</small>`).join('')}
    ${report.history?'<small>Conversation history excluded. Use Your AI history to review it separately.</small>':''}
    ${report.roles.map((role,i)=>candidate(role,i,report)).join('')}
    <small>Files become private pages. Imported memories stay outside Brain. Skills start off and schedules stay paused until separately enabled.</small>
    ${footer(report.team?'Bring the team over':'Bring it over')}`,{
    cls:'side-sheet import-sheet',width:594,submit:values=>{
      const selected=[]
      for(const panel of $$('[data-role]',form)){
        const i=Number(panel.dataset.role),pick=$('[name="role"]',panel)
        if(pick&&!pick.checked)continue
        const {extras,model,...spec}=report.roles[i]
        const newRole={...spec,name:values['display-'+i],notes:[],schedules:[]}
        for(const [n,extra] of extras.entries()){
          const key=i+'-'+n
          if(!values['include-'+key])continue
          if(!values['read-'+key])throw new ValidationError('Read each item you selected and confirm the review.')
          if(extra.kind==='schedule')newRole.schedules.push({...extra.plan,reviewed:true})
          else newRole.notes.push({kind:extra.kind,name:extra.name,text:extra.text,reviewed:true})
        }
        selected.push(newRole)
      }
      if(!selected.length||selected.length>12)throw new ValidationError('Choose between one and twelve agents.')
      hire(selected,report.team)
    }
  })
  function update(){
    for(const panel of $$('[data-role]',form)){
      const enabled=$('[name="role"]',panel)?.checked??true
      const section=$('[data-fields]',panel)
      section.hidden=!enabled
      for(const input of $$('input',section))input.disabled=!enabled
      for(const extra of $$('[data-extra]',section)){
        const included=enabled&&$('input',extra).checked
        const ack=$('[data-ack]',extra)
        ack.hidden=!included
        $('input',ack).required=included
        if(included)$('details',extra).open=true
      }
    }
  }
  form.onchange=update
  update()
}
function hire(roles,team) {
  const people=roles.map((r,i)=>[i,r.name])
  const setup=team?field('roomName','Room name','Imported team','required maxlength="100"')+
    field('goal','Goal',roles[0].purpose,'maxlength="1800"')+select('lead','Lead',people,0):''
  const allowed=s.catalog.faces.filter(f=>f!=='orbit')
  const specs=roles.map((a,i)=>`<section class="stack import-record">
    <div class="line"><strong>${h(a.name)}</strong><small>${h(a.origin)}</small></div>
    <div class="field-row">${field('name-'+i,'Name',a.name,'required maxlength="64"')}
      ${field('title-'+i,'Title',a.title,'maxlength="90"')}</div>
    <div class="line">${face(allowed.includes(a.face)?a.face:'star',32)}
      ${select('face-'+i,'Face',allowed,allowed.includes(a.face)?a.face:'star')}</div>
    ${area('purpose-'+i,'Job',a.purpose,'required maxlength="1800" rows="2"')}
    ${area('instructions-'+i,'Instructions',a.instructions,'required maxlength="50000" rows="5"')}
    ${area('rules-'+i,'Rules',a.rules,'maxlength="10000" rows="2"')}
    ${[...a.notes,...a.schedules].map(item=>`<small>${h(item.kind||'schedule')} · ${h(item.name)}</small>`).join('')}
    </section>`).join('')
  const nonce=crypto.randomUUID(),wid=s.ws.id
  const form=dialog(team?'Hire team':'Hire an agent',`<p>Private · Ask me first · ${h(s.ws.workspace.model)}</p>
    <p class="dialog-hint">Your agent starts with tools off. You can choose its tools and add connections after review.</p>
    ${setup}${specs}${footer(team?'Hire team':'Hire')}`,{width:570,cls:'side-sheet import-sheet',submit:async values=>{
      const body=roles.map((a,i)=>{
        const copy={...a}
        for(const k of ['name','title','face','purpose','instructions','rules'])copy[k]=values[k+'-'+i]
        return copy
      })
      for(const text of Object.values(values))if(hasSensitive(text))throw new ValidationError('Remove sensitive lines before hiring.')
      const data=team?{roles:body,roomName:values.roomName,goal:values.goal,lead:Number(values.lead)}:{roles:body}
      const result=await action('agent.import',data,{nonce})
      if(form.isConnected&&s.ws?.id===wid)showReceipt(result)
    }})
  for(const selector of $$('[name^="face-"]',form))selector.onchange=()=>{
    selector.closest('.line').firstElementChild.outerHTML=face(selector.value,32)
  }
}
function showReceipt(record){
  if(!record)return
  const target=get(record.target)
  const cards=record.roles.map(r=>{
    const a=get(r.agent)
    if(!a)return ''
    const items=[...r.pages.map(id=>['page',id,'preview']),...r.skills.map(id=>['skill',id,'skill']),
      ...r.schedules.map(id=>['schedule',id,'schedule'])]
    return `<section class="stack import-record"><div class="flex">${face(a,26)}
        <strong>${h(a.name)}</strong><small>${h(r.origin)}</small></div>
      ${items.map(([category,id,cmd])=>{
        const file=get(id)
        if(!file)return ''
        return `<div class="line"><span>${h(file.name)}</span>${button('Open '+category,cmd,id,'btn')}</div>`
      }).join('')}
      ${button('How it works','agent-details',a.id,'quiet')}</section>`
  }).join('')
  const open=target?button(record.team?'Open the room':'Open '+h(target.name),'agent',target.id,'primary'):''
  dialog('Import summary',`<p class="dialog-hint">Imported privately with Ask me first and no app connections. Skills and schedules begin off.</p>
    ${cards}<div class="flex end">${button('Done','dismiss','','quiet')}${open}</div>`,{form:false,width:528})
}
on('import-summary',id=>showReceipt(get(id)))
