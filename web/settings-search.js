import {s,afterDraw,navigate} from './state.js'
import {$,$$,button,on,h} from './ui.js'
import {icon} from './icons.js'

const targets='.setting-block .block-title h3,.setting-row h4'
const findTarget=(node,index)=>$$(targets,node)[index]?.closest('.setting-row,.setting-block')
const shortMotion=()=>matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'
let renderers,needleRoute

export function registerSettings(pages){
  renderers=pages
}
function search(text){
  const list=$('.settings-menu')
  if(!list)return
  const needle=text.trim().toLowerCase()
  s.filters.settingQuery=text
  for(const group of $$('.settings-menu section'))group.hidden=!!needle
  const results=$('.setting-results',list)
  results.hidden=!needle
  if(!needle){results.replaceChildren();return}
  const matches=[]
  const template=document.createElement('template')
  for(const page of $$('.setting-link',list)){
    const route=page.dataset.key
    const title=page.textContent.trim()
    const key=route.split('/')[1]
    if(title.toLowerCase().includes(needle)){
      matches.push({route,title,tag:'Page',priority:title.toLowerCase()===needle?0:2})
    }else if(page.dataset.search.includes(needle))matches.push({route,title,tag:'Page',priority:4})
    // Index actual setting labels, including currently available per-agent choices.
    // Template contents stay inert and never enter the accessibility tree.
    template.innerHTML=renderers[key]()
    $$(targets,template.content).forEach((el,index)=>{
      const label=el.textContent.trim(),lower=label.toLowerCase()
      if(!lower.includes(needle))return
      matches.push({route:route+'/'+index,title:label,tag:title,priority:lower===needle?1:3})
    })
  }
  matches.sort((a,b)=>a.priority-b.priority)
  results.innerHTML=matches.map(match=>button(`<span>${h(match.title)}<small>${h(match.tag)}</small></span>${icon('ChevronRight',12)}`,
    'setting-result',match.route,'menu-item')).join('')||'<p class="muted">No matching settings.</p>'
  list.scrollTop=0
}
function highlight(el){
  if(!el)return
  el.tabIndex=-1
  el.focus({preventScroll:true})
  el.scrollIntoView({block:'center',behavior:shortMotion()})
  el.classList.add('highlight')
  setTimeout(()=>el.classList.remove('highlight'),2000)
}
function activate(){
  const bar=$('.settings-page .jump')
  if(!bar)return
  const labels=$$('.settings-page .setting-block')
  const scroll=$('.setting-scroll')
  const rect=bar.getBoundingClientRect()
  const pinned=rect.top<=scroll.getBoundingClientRect().top+.5
  bar.classList.toggle('pinned',pinned)
  const offset=rect.bottom+36
  const all=$$('button',bar)
  let current=all.filter(el=>labels[el.dataset.key].getBoundingClientRect().top<=offset).at(-1)
  // The final section is current when every section fits in view, too.
  if(scroll.scrollTop+scroll.clientHeight>=scroll.scrollHeight-1)current=all.at(-1)
  if(!current && all[0]?.dataset.key==='0')current=all[0]
  if(current&&!current.classList.contains('active')){
    const item=current.getBoundingClientRect()
    if(item.left<rect.left||item.right>rect.right)
      bar.scrollLeft+=item.left-rect.left-(rect.width-item.width)/2
  }
  for(const b of all){
    b.classList.toggle('active',b===current)
    if(b===current)b.setAttribute('aria-current','location')
    else b.removeAttribute('aria-current')
  }
}
on('setting-result',route=>{
  s.filters.settingQuery=''
  needleRoute=route
  navigate(route)
})
on('jump',index=>{
  const section=$$('.settings-page .setting-block')[index]
  section.tabIndex=-1
  section.focus({preventScroll:true})
  section.scrollIntoView({block:'start',behavior:shortMotion()})
})
document.addEventListener('input',e=>{if(e.target.dataset.focus==='settings-search')search(e.target.value)})
document.addEventListener('keydown',e=>{
  if(s.page!=='settings'||$('#dialog[open]')||e.defaultPrevented||!$('.settings-menu'))return
  const input=$('.settings-menu input')
  if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.target.matches('input,textarea,select')){
    e.preventDefault()
    input.focus()
    input.select()
    return
  }
  if(!e.target.closest('.settings-menu'))return
  const links=$$('.setting-results button')
  if(e.key==='Escape' && input.value){
    input.value=''
    search('')
    input.focus()
    e.preventDefault()
    return
  }
  if(e.target===input&&e.key==='Enter'){
    e.preventDefault()
    links[0]?.click()
  }
  if(links.length && ['ArrowUp','ArrowDown'].includes(e.key)){
    e.preventDefault()
    const index=links.indexOf(e.target)+(e.key==='ArrowDown'?1:-1)
    if(index<0)input.focus()
    else links[index%links.length].focus()
  }
})
afterDraw(()=>{
  const pane=$('.setting-scroll')
  if(!pane)return
  search(s.filters.settingQuery||'')
  pane.onscroll=activate
  activate()
  if(needleRoute && location.hash==='#'+needleRoute){
    const [,,index]=needleRoute.split('/')
    needleRoute=null
    if(index!=null)requestAnimationFrame(()=>highlight(findTarget(pane,+index)))
  }
})
