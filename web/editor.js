import {api,download} from './api.js'
import {s,action,get,mine,agents,navigate,path,draw} from './state.js'
import {face,icon} from './icons.js'
import {$,$$,area,button,checkbox,checked,choices,confirmAction,dialog,disabled,dismiss,field,fire,footer,guard,h,ib,menu,on,rev,row,select,toast} from './ui.js'

const presets=['Chase late invoices','Find leads in Toronto','Draft this week’s posts','Sort my inbox','Screen applicants','Answer support tickets']
const presetTemplates=['Collections','Research partner','Social','Inbox triage','Recruiter','Customer success']
const tools=['Brain','Attachments','Artifacts','Drafts','Memory','Delegation']
export const permissions=['Ask me first','Read only','Just do it']
export const efforts=['Auto','Low','Medium','High']
on('hire',()=>{
  const form=dialog('Hire an agent',`<textarea name="purpose" aria-label="Describe the job" placeholder="Describe the job, the way you’d tell a person" required maxlength="1800" autofocus></textarea>
    <div class="flex wrap hire-examples">${presets.map(job=>button(h(job),'job-example',job,'quiet')).join('')}</div>
    ${footer('Draft','Not now','disabled')}`,{
    width:582,cls:'hire-prompt',header:false,
    submit:({purpose})=>{
      const index=presets.indexOf(purpose)
      const template=s.catalog.agents.find(a=>a.name===presetTemplates[index])
      const name=template?.name || purpose.split(/[.!?\\n]/)[0].split(' ').slice(0,4).join(' ').slice(0,56)
      editor({...template,name,title:template?.title||'Specialist',purpose})
    }
  })
  form.oninput=()=>{
    const valid=form.elements.purpose.value.trim()
    $('[type=submit]',form).disabled=!valid
    $('.hire-examples',form).hidden=!!valid
  }
})
on('job-example',key=>{
  const input=$('#dialog textarea')
  input.value=key
  input.dispatchEvent(new Event('input',{bubbles:true}))
  input.focus()
})
function agentForm(spec,edit) {
  const lead=spec.lead, canShare=s.ws.admin && !lead
  const look=`<div class="face-grid" role="group" aria-label="Choose a face">${s.catalog.faces.filter(k=>k!=='orbit').map(k=>
    `<label title="${k}"><input type="radio" name="face" value="${k}" aria-label="${h(k)}" ${checked(k===(spec.face||'star'))}>${face(k,28)}</label>`).join('')}</div>`
  return `${!lead?look+field('name','Name',spec.name,'required maxlength="64" autofocus'):''}
    ${field('title','Title',spec.title,'maxlength="90"')}
    ${area('purpose','Job',spec.purpose,'maxlength="1800" required rows="3"')}
    <div class="field-row">${select('location','Runs on',['Local'],'Local')}${select('model','Model',s.session.capabilities.models,spec.model||s.ws.workspace.model)}</div>
    <div class="field-row">${select('effort','Thinking',efforts,spec.effort||s.ws.workspace.effort)}${select('permission','Permission',permissions,spec.permission)}</div>
    ${!lead&&canShare?select('scope','Who can use it',[['private','Just me'],['workspace','Workspace']],spec.scope):''}
    ${select('reports','Reports to',[['','No manager'],...s.ws.members.map(m=>[m.address,m.name])],spec.reports)}
    <small>Owner · ${h(spec.owner||s.ws.actor)}. Sharing exposes instructions and rules to workspace members. Conversations stay separate.</small>
    ${area('instructions','Instructions',spec.instructions,'rows="5" maxlength="50000"')}
    ${area('rules','Rules',spec.rules,'rows="3" maxlength="10000"')}
    <p class="dialog-hint">Instructions and rules are passed to a configured local chat model. Built-in local tools use their own fixed operations.</p>
    <div class="stack"><strong>What it can use</strong><div class="field-row">${tools.map(t=>checkbox('tools',h(t),!spec.tools||spec.tools.includes(t),t)).join('')}</div></div>
    ${footer(edit?'Save':'Hire')}`
}
export function editor(spec={},template='') {
  const edit=!!spec.id
  dialog(edit?'Edit '+spec.name:'Hire an agent',agentForm(spec,edit),{
    width:576,cls:'side-sheet',
    submit:async(values,form)=>{
      values.tools=new FormData(form).getAll('tools')
      const a=edit?await action('agent.change',{...rev(spec),changes:values}):
        await action('agent.hire',{...values,template})
      if(!edit) navigate('agents/'+a.id)
      else toast('Agent updated')
    }
  })
}
on('agent-edit',id=>editor(get(id)))
on('agent-template',key=>{
  const template=s.catalog.agents.find(a=>a.name===key)
  editor(template,template.name)
})
on('agent-details',id=>{
  const a=get(id)
  dialog('How '+a.name+' works',`<div class="line"><div class="flex">${face(a,38)}<div><h3>${h(a.name)}</h3><small>${h(a.title)}</small></div></div>
    ${mine(a)&&!a.archived?button('Edit','agent-edit',a.id,'btn'):''}</div>
    <p>${h(a.purpose)}</p>
    ${[['Instructions',a.instructions],['Rules',a.rules],['Tools',a.tools.join(', ')],['Model',a.model],['Reports to',a.reports],['Owner',a.owner],['Sharing',a.scope==='workspace'?'Workspace':'Just me']].filter(([,v])=>v).map(([label,v])=>`<div><small>${label}</small><p class="prewrap">${h(v)}</p></div>`).join('')}
    ${mine(a)?button('History','history',a.id,'btn'):''}
    ${!a.lead&&mine(a)?button(a.archived?'Restore':'Archive…','archive',a.id,'quiet'):''}`,{form:false,cls:'side-sheet',width:480})
})
on('archive',id=>{
  const a=get(id)
  confirmAction(a.archived?'Restore '+a.name+'?':'Archive '+a.name+'?',a.archived?
    'You can resume paused schedules individually.':'This stops outstanding work and pauses schedules. You can restore this agent in Marketplace.',
    a.archived?'Restore':'Archive',async()=>{
      await action('agent.archive',{...rev(a),archived:!a.archived})
      if(!a.archived && s.page==='agents')navigate('marketplace/yours')
    },!a.archived)
})
on('agent-share',id=>{
  const a=get(id)
  const spec={name:a.name,face:a.face,title:a.title,purpose:a.purpose,instructions:a.instructions,rules:a.rules}
  const content=JSON.stringify(spec,null,2)
  const warning=/(?:@|key|token|secret|password)/i.test(content)||s.ws.members.some(m=>m.name.length>3&&content.includes(m.name))
  dialog('Share a copy',`<p class="dialog-hint">Review the export before sharing. Chats, files, models, connections, private skills and memory are excluded. Public links are disconnected.</p>
    ${warning?'<p class="danger">Check for names, addresses and sensitive instructions before downloading.</p>':''}
    <pre>${h(content)}</pre>${footer('Download copy')}`,{width:540,submit:()=>download('agent.json',content,'application/json')})
})
export function importAgent(){
  const form=dialog('Import agents',`<p class="dialog-hint">Paste instructions or select a Markdown, plain text or exported agent file. From a folder, only a recognized agent instruction file will be read. Review the text for private information before continuing.</p>
    <div class="field-row">${button(icon('FileUp')+' Choose a file','agent-import-file','','btn')}${button(icon('Folder')+' Choose a folder','agent-import-file','folder','btn')}</div>
    ${field('name','Name','Imported agent','required maxlength="64"')}
    ${area('instructions','Paste instructions','','rows="10" required maxlength="50000"')}
    <p class="muted" data-import-hint></p>${footer('Review agent')}`,{
      width:520,submit:values=>{
        const spec=form.parsed || {}
        editor({...spec,...values,purpose:spec.purpose||values.instructions.split('\n')[0].slice(0,240)||values.name})
      }
    })
}
on('agent-import',importAgent)
on('agent-import-file',kind=>{
  const input=document.createElement('input')
  input.type='file'
  input.accept='.md,.txt,.json'
  input.webkitdirectory=kind==='folder'
  const form=$('#dialog form')
  input.onchange=guard(async()=>{
    const files=[...input.files].filter(f=>{
      if (f.size>200000 || /(^|[\/. _-])(key|credentials?|tokens?|pass(word)?s?|secrets?|auth|env|login|private|node_modules|\.git)($|[\/. _-])/i.test(f.webkitRelativePath||f.name)) return false
      return kind==='folder'?/^(agents?|soul|skill)\.md$/i.test(f.name):/\.(md|txt|json)$/i.test(f.name)
    })
    const file=files[0]
    if(!file) throw new Error('Select a small agent instruction file without sensitive data.')
    let text=await file.text()
    const data=form.parsed={}
    if (file.name.toLowerCase().endsWith('.json')){
      let obj
      try {obj=JSON.parse(text)} catch {throw new Error('This file is not valid JSON.')}
      for(const key of ['name','title','face','purpose']) if(typeof obj?.[key]==='string') data[key]=obj[key]
      text=String(obj?.instructions || obj?.purpose || '')
      if(!text) throw new Error('Choose JSON with an instructions field.')
      data.rules=typeof obj.rules==='string'?obj.rules:''
    }
    if(text.length>50000) throw new Error('Use at most 50,000 characters of instructions.')
    form.elements.name.value=data.name || file.name.replace(/\.\w+$/,'')
    form.elements.instructions.value=text
    $('[data-import-hint]',form).textContent=`Read ${file.name} · ${input.files.length-1} other files omitted.`
  })
  input.click()
})
