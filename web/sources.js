import {ValidationError} from './validation.js'
import {s,get,all,mine,action,refresh,draw,navigate,path} from './state.js'
import {api,upload} from './api.js'
import {icon} from './icons.js'
import {$,$$,on,fire,h,button,ib,dialog,dismiss,searchField,area,field,select,choices,footer,toast,guard,fields} from './ui.js'
import {summary,line,sourceIcons,folderCount,known,areas,relations} from './brain-data.js'
import {appMeta} from './apps.js'
import {audience,wireAudience,readAudience,scopeLabel} from './records.js'
import {folderStatus} from './folders.js'
import './add-knowledge.js'

function records(items) {
  const q=s.filters.sourceQuery||''
  const filtered=items.filter(src=>[src.title,src.url,src.type].join(' ').toLowerCase().includes(q.toLowerCase()))
  return `${searchField('Search sources',`value="${h(q)}" data-focus="source-query"`)}
    ${filtered.map(src=>line(sourceIcons[src.type],src.title,src.type+' · '+scopeLabel(src),'source',src.id,
      `<small>${src.enabled?'Enabled':'Disabled'}</small>`)).join('')||'<p class="upkeep-empty">Nothing here yet.</p>'}`
}
document.addEventListener('input',event=>{
  if(event.target.dataset.focus==='source-query'){
    s.filters.sourceQuery=event.target.value
    draw()
  }
})
function company(){
  return `<div class="stack">
    ${line('BriefcaseBusiness','Business','Products and positioning','go','brain/business',icon('ChevronRight'))}
    ${line('Target','Customers','Accounts, target audience and competitors','go','brain/customers',icon('ChevronRight'))}
    ${line('UsersRound','People','Team and external contacts','go','brain/people',icon('ChevronRight'))}
    ${button(icon('Plus')+'Add a person','person-form','','btn')}
    ${button(icon('Plus')+'Add an account','brain-new','Customers|Accounts','btn')}
  </div>`
}
export function sources(){
  const items=all('source').sort((a,b)=>b.updated-a.updated)
  const sub={company:'Company profile',docs:'All documents',notes:'Your notes'}
  if(Object.hasOwn(sub,s.sub)){
    const part=s.sub==='notes'?items.filter(v=>v.type==='Memory'):items
    return `<div class="brain-upkeep source-catalog">
      ${button(icon('ChevronLeft',14)+'Sources','go','brain/sources','quiet')}
      ${summary(sub[s.sub])}${s.sub==='company'?company():records(part)}
      ${button(icon('Plus',14)+'Add a source','source-picker','','quiet')}</div>`
  }
  return `<div class="brain-upkeep">${summary('Sources','Where the Brain learns from. Agents only read what’s connected here.')}
    ${line('Folder','Folders on this computer',folderCount(),'folder-source','', `<small>${folderStatus()}</small>`)}
    ${line('Building2','Company profile','Your company, its team and the people around it','go','brain/sources/company')}
    ${line('Files','All documents',known().length+' things saved across every area','go','brain/sources/docs')}
    ${line('FileText','Your notes','Notes you and your agents write','go','brain/sources/notes')}
    ${all('website').map(site=>line('Globe',site.title,site.url,'go','brain/website/'+site.id,`<small>${h(site.status)} · ${h(site.cadence)}</small>`)).join('')}
    ${items.filter(i=>i.type==='Webpage'&&!get(i.site)).map(src=>line('Globe',src.title,src.url,'source',src.id,`<small>${h(src.cadence||'By hand')}</small>`)).join('')}
    ${button(icon('Plus',14)+'Add a source','source-picker','','quiet')}</div>`
}

function pickRow(badge,title,detail,cmd,key='',cta='Add'){
  return button(`${badge}<span class="fill"><b>${h(title)}</b><small>${h(detail)}</small></span><small>${cta}</small>`,cmd,key,'pick-row')
}
on('source-picker',()=>{
  const own=[
    ['FileText','Files and notes','Upload documents and images, or save a note or a page for agents to use.','brain-new',''],
    ['Download','Import from ChatGPT or Claude','Bring over what another AI has learned about you.','import-memories',''],
    ['Globe','Website','Add a public website and check for changes on a schedule.','brain-new','||Webpage']
  ]
  const rows=own.map(([glyph,title,detail,cmd,key])=>pickRow(`<span class="symbol">${icon(glyph)}</span>`,title,detail,cmd,key)).join('')
  const apps=s.catalog.apps.filter(a=>a.sourcePosition).sort((a,b)=>a.sourcePosition-b.sourcePosition)
  const connectors=apps.map(app=>{
    const {badge,summary}=appMeta(app)
    return pickRow(badge,app.name,summary,'app-detail',app.name,'Connect')
  }).join('')
  const box=dialog('Add a source',`<p class="dialog-hint">Pick what the Brain learns from. Apps require a separate, authorized connection.</p>
    ${searchField('Find a source…','autofocus aria-controls="available-sources"')}
    <span class="sr" role="status"></span>
    <div class="source-choices" id="available-sources">
      <section><h4>Add your own</h4><div>${rows}</div></section>
      <section><h4>Apps</h4><div>${connectors}</div></section>
      <p class="upkeep-empty" hidden>No sources found.</p>
    </div>`,{form:false,width:768,cls:'source-picker'})
  const input=$('input',box)
  input.oninput=()=>{
    const q=input.value.trim().toLowerCase()
    for(const row of $$('.pick-row',box)) row.hidden=!row.textContent.toLowerCase().includes(q)
    for(const region of $$('section',box)) region.hidden=!$('.pick-row:not([hidden])',region)
    const count=$$('.pick-row:not([hidden])',box).length
    $('.upkeep-empty',box).hidden=count>0
    $('[role=status]',box).textContent=count===1?'1 result':count+' results'
    $('.source-choices',box).scrollTop=0
  }
  input.onkeydown=e=>{
    if(e.isComposing)return
    if(e.key==='Enter'){e.preventDefault();$('.pick-row:not([hidden])',box)?.click()}
    if(e.key==='ArrowDown'){e.preventDefault();$('.pick-row:not([hidden])',box)?.focus()}
  }
})
on('person-form',()=>dialog('Add a person',`
  ${field('title','Name','','required maxlength="180" autofocus')}
  ${select('slot','Relationship',relations,'Team')}
  ${area('text','Role and context','','required maxlength="250000" rows="5"')}
  ${audience({scope:'workspace'})}
  ${footer('Add person')}`,{init:wireAudience,submit:async vals=>{
    const {title,slot,text}=vals
    const item=await action('brain.add',{title,slot,text,area:'People',...readAudience(vals)})
    navigate(item.state==='pending'?'brain/review':'brain/people')
  }}))
on('source-file',key=>{
  const f=get(key)
  if(!mine(f)) throw new ValidationError('Only the owner can add this file.')
  dialog('Add to Brain',`<p>${h(f.name)}</p>${select('area','Area',s.catalog.areas,'Business')}
    <p class="dialog-hint">${h(scopeLabel(f))} · The file and its knowledge will have the same audience. Review the extracted content before agents use it.</p>${footer('Add to review')}`,{
    submit:async ({area})=>{
      const k=await action('brain.add',{area,sourceType:'File',artifact:key,scope:f.scope,agent:f.agent,room:f.room})
      return fire('knowledge',k.id)
    }
  })
})
const prompt='List what you remember about my working preferences, one self-contained fact per line. Exclude credentials, private details and confidential information.'
on('import-memories',()=>{
  const box=dialog('Import from ChatGPT or Claude',`
    <p class="dialog-hint">Use this prompt in your other assistant. Review the reply and paste only the lines you want to save.</p>
    <pre class="card">${h(prompt)}</pre>
    ${button(icon('Copy')+'Copy prompt','copy-prompt','','btn')}
    ${area('memories','One memory per line','','required rows="8" autofocus')}
    <small role="status" data-count></small>
    ${select('area','Area',s.catalog.areas,'Learnings')}
    ${audience()}
    <p class="dialog-hint">Duplicates are skipped. Imports continue on this computer after you close the window and wait in To review.</p>
    ${footer('Start import')}`,{width:576,cls:'side-sheet',init:wireAudience,submit:async vals=>{
      const memories=splitLines(vals.memories)
      if(!memories.length) throw new ValidationError('Paste at least one memory.')
      await action('import.begin',{memories,area:vals.area,...readAudience(vals)})
      navigate('brain/review')
    }})
  const input=box.elements.memories
  input.oninput=()=>{
    const count=splitLines(input.value).length
    $('[data-count]',box).textContent=count+' '+(count===1?'memory':'memories')
    $('[type=submit]',box).disabled=!count
  }
  input.oninput()
})
function splitLines(value){
  return value.split(/\r?\n/).map(x=>x.trim().replace(/^(?:[•*-]|\d+[.)])\s+/, '')).filter(Boolean)
}
on('copy-prompt',async()=>{await navigator.clipboard.writeText(prompt);toast('Prompt copied')})
