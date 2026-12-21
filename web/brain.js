import {s,all,get,draw,action} from './state.js'
import {$,h,on,button,ib,selected,searchField,guard,segment} from './ui.js'
import {icon,face} from './icons.js'
import {frame} from './shell.js'
import {areas,known,pending,folderCount,readers,sourceCount,summary,relations,knowledgeLine,sourceIcons,mayReview} from './brain-data.js'
import {website} from './site-reader.js'
import {folderList,folderView} from './folders.js'
import {sources} from './sources.js'
import {review} from './knowledge.js'
import {organization} from './organization.js'

function nav(){
  const touch=(glyph,label,key,count=0)=>{
    const id=['website','folder','folders'].includes(s.id)?'sources':s.id||'overview'
    return button(`${icon(glyph)}<span class="clip">${label}</span>${count?`<small>${count}</small>`:''}`,'go','brain'+(key==='overview'?'':'/'+key),'brain-nav-link'+selected(id===key),id===key?'aria-current="page"':'')
  }
  return `<nav class="brain-nav" aria-label="Brain areas" data-scroll="brain-nav">
    ${button(icon('Search',15)+'Ask the Brain<kbd>⌘K</kbd>','search','','ask-brain')}
    ${touch('House','Overview','overview')}
    <h4>Areas</h4>
    ${touch('Network','Org chart','org',s.ws.members.length)}
    ${Object.entries(areas).map(([name,a])=>touch(a.icon,name,name.toLowerCase(),known(name).length)).join('')}
    <h4>Upkeep</h4>
    ${touch('Inbox','To review','review',pending().length)}
    ${touch('Library','Sources','sources',sourceCount())}
  </nav>`
}
const add=()=>button(icon('Plus',15)+'Add a source','source-picker','','btn')
function entry(content,title,detail,command,key,cls=''){
  return button(`${content}<span class="fill"><b class="clip">${h(title)}</b>${detail?`<small class="clip">${h(detail)}</small>`:''}</span>`,command,key,'map-node '+cls)
}
const symbol=glyph=>`<span class="map-badge">${icon(glyph,15)}</span>`
function lines(n,reverse=false){
  const total=Math.max(1,n)
  return `<svg aria-hidden="true" class="map-lines ${reverse?'reverse':''}" height="${Math.max(total*44,310)}" width="80">
    ${Array.from({length:n},(_,i)=>{
      const y=22+44*i,z=n===1?155:14+282*i/(n-1)
      return `<path d="M0 ${y}C45 ${y} 35 ${z} 80 ${z}"/>`
    }).join('')}</svg>`
}
function overview(){
  const items=known(),people=readers(),count=pending().filter(mayReview).length
  const sources=all('source').slice(-6).reverse()
  const total=sourceCount()
  const columns=Object.entries(areas).map(([key,area])=>{
    const n=items.filter(i=>i.area===key).length
    return button(`${icon(area.icon)}${key}<span class="fill"></span><small>${n||'Nothing yet'}</small>`,'go','brain/'+key.toLowerCase(),'map-area')
  }).join('')
  return `<div class="brain-overview">
    <div class="line"><h1>${h(s.ws.name)}’s Brain</h1>${add()}</div>
    <p>Where it learns, what it knows, and which agents read it.</p>
    <small>${items.length} ${items.length===1?'thing':'things'} from ${total} ${total===1?'source':'sources'}</small>
    <div class="brain-map">
      <div><div class="map-title">Sources${button('All '+total+icon('ChevronRight',12),'go','brain/sources')}</div>
        ${entry(symbol('Folder'),'Folders on this computer',folderCount(),'folder-source','')}
        ${sources.map(i=>entry(symbol(sourceIcons[i.type]),i.title,i.enabled?i.type:'Disabled','source',i.id)).join('')}
        ${entry(symbol('Plus'),'Add a source','','source-picker','','map-new')}
      </div>
      ${lines(sources.length+1)}
      <div><div class="map-title">What it knows<span>${items.length}</span></div><div class="map-core">${columns}</div></div>
      ${lines(people.length,true)}
      <div><div class="map-title">Agents</div>
        ${people.map(a=>entry(face(a,22),a.name,a.lead?'':a.title,'agent',a.id)).join('')}
        ${entry(symbol('Plus'),'Connect another AI','','go','settings/connected','map-new')}
      </div>
    </div>
    ${count?`<div class="line card review-line"><span class="flex">${icon('Inbox',17)}${count} ${count===1?'thing':'things'} to review</span>
      ${button('Review','go','brain/review','btn')}</div>`:''}</div>`
}
function accounts(items){
  const records=items.filter(k=>k.slot==='Accounts')
  const rows=records.map(k=>button(`<b class="clip">${h(k.title)}</b><span class="clip">${h(k.description)}</span><span class="clip">${h(k.text.split('\n')[0])}</span>`,'knowledge',k.id,'account-row')).join('')
  return `<section class="brain-slot accounts ${records.length?'':'vacant'}"><div class="line"><h3>Accounts</h3>
    ${ib('Plus','Add account information','brain-new','Customers|Accounts')}</div>
    <div class="account-row"><small>Company</small><small>Plan</small><small>A year</small></div>
    ${rows||`<div class="flex">${symbol('Building2')}Your customers will be listed here</div>`}</section>`
}
function slot(name,title,help,items){
  const own=items.filter(i=>i.slot===title)
  const cmd=name+'|'+title
  const add=button('Add it','brain-new',cmd,'btn')
  const hint=`<div class="vacant-row">
    <div>Nobody has written this yet.<p>${h(help)}</p></div>
    ${add}${button(face('orbit',14)+'Draft it with Linus','brain-new',cmd,'btn','disabled')}</div>`
  return `<section class="brain-slot"><div class="line"><h3>${h(title)}</h3>${own.length?ib('Plus','Add another','brain-new',cmd):''}</div>
    ${own.length?own.map(k=>button(`<b>${h(k.title)}</b><p>${h(k.text.slice(0,320))}</p>`,'knowledge',k.id,'slot-item')).join(''):hint}</section>`
}
function area(name){
  const spec=areas[name],items=known(name)
  return `<div class="brain-area">
    <div class="area-heading">
      <span class="symbol">${icon(spec.icon,23)}</span>
      <div class="fill"><h1>${name}</h1>
        <p>${h(spec.intro())}</p>
        <small>${items.length?items.length+' saved':'Nothing here yet'}</small>
      </div>${button(face('orbit',14)+'Edit with Linus','brain-new',name,'btn','disabled')}
    </div>
    <div class="area-content">
      <div>
        ${name==='Customers'?accounts(items):''}
        ${Object.entries(spec.slots).map(([title,help])=>slot(name,title,help,items)).join('')}
      </div>
      <aside>
        <div class="flex"><h4>Saved here</h4><small>${items.length}</small></div>
        ${items.length?items.map(knowledgeLine).join(''):'<small>Nothing saved yet.</small>'}
        <div class="area-users"><div class="line"><h4>Who uses it</h4><span class="pill">Soon</span></div>
          ${readers().filter(a=>!a.lead).map(a=>`<div class="flex">${face(a,26)}${h(a.name)}</div>`).join('')}
        </div>
      </aside>
    </div></div>`
}
function directory(){
  const list=known('People'),q=s.filters.contacts||'',type=s.filters.relation||'Everyone'
  const select=k=>type==='Everyone'||k.slot===type
  const matches=list.filter(k=>select(k)&&[k.title,k.text,k.description].some(v=>v.toLowerCase().includes(q.trim().toLowerCase())))
  const labels=['Everyone',...relations].map(v=>{
    const count=v==='Everyone'?list.length:list.filter(k=>k.slot===v).length
    return [v,h(v)+' <small>'+count+'</small>']
  })
  return `<div class="brain-directory">
    ${summary('People',areas.People.intro())}
    ${searchField('Search '+list.length+' people',`value="${h(q)}" data-focus="directory"`)}
    ${segment(labels,type,'directory-filter','Relationship','directory-filters')}
    ${matches.length?matches.map(knowledgeLine).join(''):`<p class="upkeep-empty">${list.length?'No matching people.':'No one here yet. Add people in Sources › Company profile, or connect your mail and calendar.'}</p>`}
    </div>`
}
on('directory-filter',key=>{s.filters.relation=key;draw()})
document.addEventListener('input',event=>{
  if(event.target.dataset.focus==='directory'){s.filters.contacts=event.target.value;draw()}
})
function imports(){
  return all('import').map(item=>{
    const label=`${item.processed} of ${item.total} · ${item.added} new · ${item.skipped} skipped`
    const op=(caption,action)=>button(caption,'import-control',item.id+'|'+action,'quiet')
    const controls=item.status==='queued'?op('Pause','pause')+op('Cancel','cancel'):
      ['paused','failed'].includes(item.status)?op('Resume','resume')+op('Cancel','cancel'):op('Dismiss','dismiss')
    return `<div class="import-notice card flex wrap" role="status"><div class="fill"><b>Import ${h(item.status)}</b>
      <small>${h(label)}</small>${item.error?`<p class="danger">${h(item.error)}</p>`:''}</div>
      ${item.added?button('To review','go','brain/review','btn'):''}${controls}</div>`
  }).join('')
}
on('import-control',key=>{
  const [id,operation]=key.split('|')
  return action('import.control',{id,operation})
})
export function brainPage(){
  const name=Object.keys(areas).find(k=>k.toLowerCase()===s.id)
  const views={people:directory,review,sources,website,org:organization,folders:folderList,folder:folderView}
  const view=Object.hasOwn(views,s.id)?views[s.id]:null
  const body=typeof view==='function'?view():name?area(name):overview()
  return frame(nav(),`<div class="brain-scroll" data-scroll="brain-${h(s.id)}-${h(s.sub)}">${imports()}${body}</div>`,'brain')
}
