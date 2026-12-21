import {ValidationError} from './validation.js'
import {readAgents} from './import-reader.js'
import {s,get,all,mine,agents,navigate,action,draw} from './state.js'
import {icon,face} from './icons.js'
import {$,$$,on,h,button,ib,segment,dialog,dismiss,field,area,select,checked,disabled,footer,confirmAction,rev,toast,guard,choices} from './ui.js'

export const selectedSkill=key=>get(key)||{id:key,name:key,instructions:s.catalog.skills[key],scope:'workspace',builtin:true}
export const activeSkill=key=>all('activation').some(v=>v.key===key&&v.enabled)
const canChange=item=>item.scope==='workspace'?s.ws.admin:mine(item)
export const slug=name=>name.toLowerCase().replace(/[^\p{L}\p{N}_]+/gu,'-').replace(/^-|-$/g,'')
export function catalogSkills(){
  return [...Object.keys(s.catalog.skills).map(selectedSkill),...all('skill')]
}
const toggle=(label,on,cmd,value,allow=true)=>button('<i></i>',cmd,value,'switch',`role="switch" aria-label="${h(label)}" aria-checked="${on}" ${disabled(!allow)}`)
function switchFor(item){
  return toggle(item.name,activeSkill(item.id),'skill-toggle',item.id,canChange(item))
}
function assignment(a,item){
  const on=a.skills.includes(item.id)
  const can=mine(a)&&!a.archived&&(on||activeSkill(item.id)&&!(a.scope==='workspace'&&item.scope==='private'))
  return toggle(item.name+' for '+a.name,on,'agent-skill',a.id+'|'+item.id,can)
}
export function skillRail(a){
  const list=catalogSkills().filter(k=>a.skills.includes(k.id)||activeSkill(k.id)&&(k.scope==='workspace'||a.scope==='private'))
  return list.map(item=>`<div class="line skill-rail-item">
    ${button(icon('WandSparkles')+`<span class="clip">${h(item.name)}</span>`,'skill',item.id,'quiet')}
    ${assignment(a,item)}</div>`).join('')
}
export function skillCard(item){
  const a=get(s.filters.skillTarget)
  const offered=item.builtin?'Built-in':item.scope==='workspace'?'Workspace':'Personal'
  const count=agents().filter(v=>v.skills.includes(item.id)).length
  return `<article class="market-card market-skill">
    <div class="line">${button(icon('WandSparkles',20)+`<span><small>${offered}</small><b>${h(item.name)}</b></span>`,'skill',item.id,'market-title')}${switchFor(item)}</div>
    <p>${h(item.instructions)}</p>
    <footer class="line">
      ${button('Details '+icon('ArrowRight',14),'skill',item.id,'link')}
      ${a?`<span class="flex">${face(a,18)}${assignment(a,item)}</span>`:`<small>${count?count+(count===1?' agent':' agents'):'Unassigned'}</small>`}
    </footer>
  </article>`
}
on('skill-market',key=>{
  s.filters.skillTarget=key
  delete s.filters.market
  navigate('marketplace/skills')
})
function detail(id){
  const item=selectedSkill(id),on=activeSkill(id)
  const label=item.builtin?'Built-in':item.scope==='workspace'?'Workspace':'Personal'
  const list=agents().filter(a=>mine(a)&&(item.scope==='workspace'||a.scope==='private'))
  const revenue=item.builtin&&item.name==='Revenue report'
  dialog(item.name,`
    <div class="line"><div class="flex">${icon('WandSparkles')}${label}</div>${switchFor(item)}</div>
    <p class="prewrap">${h(item.instructions)}</p>
    <p class="dialog-hint">Use <code>/${h(slug(item.name))}</code> or choose Use a skill in chat.
      ${revenue?'Stripe is disconnected. Attach a CSV with amount, currency and status (paid, open, failed, refunded). Add account for rankings and date (YYYY-MM-DD) for monthly reports. Try <code>/revenue-report for October</code>. For recurring revenue attach a separate CSV with month (YYYY-MM), account, currency and mrr. Include zeroes for inactive accounts and the previous month to compare.':'Instruction skills require a configured chat model. External apps stay disconnected.'}</p>
    ${item.scope==='workspace'&&!s.ws.admin?'<p class="dialog-hint">An admin controls this workspace skill.</p>':''}
    <h3>Agents</h3>
    ${!on?'<small>Switch the skill on before assigning it.</small>':''}
    <div class="stack skill-assignments">${list.map(a=>`<div class="line"><span class="flex">${face(a,22)} ${h(a.name)}</span>${assignment(a,item)}</div>`).join('')}</div>
    ${item.builtin?button('Create a personal copy','new-skill',id,'btn'):mine(item)?`<div class="flex wrap">
      ${button('Edit','skill-edit',id,'btn')}${button('Earlier versions','history',id,'quiet')}<div class="fill"></div>
      ${button('Remove','skill-remove',id,'quiet danger')}</div>`:''}`,{form:false,width:510,cls:'side-sheet skill-detail'})
}
on('skill',detail)
async function toggleAndReturn(id,el,call){
  el.disabled=true
  const target=$('#dialog.skill-detail[open] .dialog-body')
  try{
    await call()
    if(target?.isConnected) {
      detail(id)
      $$('#dialog .switch').find(input=>input.dataset.key===el.dataset.key)?.focus({preventScroll:true})
    }
  }finally{if(el.isConnected) el.disabled=false}
}
on('skill-toggle',(id,el)=>{
  const previous=activeSkill(id)
  return toggleAndReturn(id,el,()=>action('skill.set',{key:id,enabled:!previous,previous}))
})
on('agent-skill',(key,el)=>{
  const [agent,id]=key.split('|'),a=get(agent)
  const skills=a.skills.includes(id)?a.skills.filter(v=>v!==id):[...a.skills,id]
  return toggleAndReturn(id,el,()=>action('agent.change',{...rev(a),changes:{skills}}))
})
function edit(item,asCopy=false){
  const existing=item.id && !asCopy
  const scope=existing?item.scope:'private'
  dialog(existing?'Edit skill':'New skill',`
    ${field('name','Name',item.name,'maxlength="80" required autofocus')}
    ${area('instructions','Steps and instructions',item.instructions,'rows="14" maxlength="50000" required')}
    ${s.ws.admin&&!existing?select('scope','Visible to',[['private','Just me'],['workspace','Workspace']],scope):''}
    <p class="dialog-hint">Instructions are stored as text. Review confidential details before saving. Saving a new skill switches it on.</p>
    ${footer(existing?'Save changes':'Add skill')}`,{
    width:588,submit:async values=>{
      const itemSaved=await action('skill.save',{scope,...values,...(existing?rev(item):{})})
      detail(itemSaved.id)
    }})
}
on('new-skill',key=>edit(key?selectedSkill(key):{},true))
on('skill-edit',key=>edit(get(key)))
on('skill-remove',key=>{
  const item=get(key)
  confirmAction('Remove '+item.name+'?', 'This deletes the instructions and version history. Turn it off for all assigned agents first.','Remove',()=>action('skill.remove',rev(item)),true)
})
on('import-skill',()=>{
  const box=dialog('Import a skill',`
    <label class="field">Choose SKILL.md<input type="file" accept=".md" required></label>
    <p class="dialog-hint">Only the selected Markdown file will be read. Review its full text before saving. Referenced scripts and tools are excluded.</p>
    ${footer('Review')}`,{submit:async (v,form)=>{
      const file=$('input',form).files[0]
      if(!file||!file.name.toLowerCase().endsWith('.md')||file.size>200000) throw new ValidationError('Choose a Markdown file under 200 KB.')
      try{
        const report=await readAgents([file])
        const {name,instructions}=report.roles[0]
        if(form.isConnected)edit({name,instructions})
      }catch(error){
        if(form.isConnected)throw new ValidationError(error instanceof ValidationError?error.message:'Use UTF-8 skill instructions without sensitive files.')
      }
    }})
})
