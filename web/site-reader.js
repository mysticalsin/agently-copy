import {s,get,all,mine,navigate,action} from './state.js'
import {h,on,button,select,dialog,confirmAction,footer,date,clock,disabled,empty} from './ui.js'
import {mayManage,summary} from './brain-data.js'
import {icon} from './icons.js'
import {scopeLabel} from './records.js'
import {enabledSite} from './websites.js'

const time=n=>date(n,{month:'short',day:'numeric'})+' · '+clock(n)
const status={reading:'Reading website…',queued:'Queued',paused:'Paused',cancelled:'Cancelled',
  completed:'Check finished',partial:'Check finished with limits',failed:'Couldn’t read the website'}
const sourceRows=plan=>{
  const sources=all('source').filter(s=>s.site===plan.id)
  const facts=all('knowledge')
  return plan.addresses.map(url=>{
    const result=plan.report.find(r=>r.url===url)
    const source=sources.find(s=>s.url===url)
    const item=source&&facts.find(k=>k.source===source.id)
    const outcome=plan.excluded.includes(url)?'Removed':result?.outcome||
      (plan.status==='reading'&&url===plan.todo[0]?'Checking…':plan.todo.includes(url)?'Queued':'Skipped')
    return {url,result,source,item,outcome}
  })
}
function pageRow({url,result,source,item,outcome}){
  const link=source?button(h(source.title),'source',source.id,'link clip'):icon('Globe',16)
  const state=item?.state==='approved'?'Approved':item?.state==='pending'?'Review':'Rejected'
  const detail=result?.detail||(!source?.enabled&&source?'Disabled':'')
  return `<li class="site-row">
    <div class="fill">${link}<small class="site-address">${h(url)}</small>
    ${detail?`<small class="danger">${h(detail)}</small>`:''}</div>
    <div class="site-outcome"><span>${h(outcome)}</span>${result?`<small>${time(result.checked)}</small>`:''}</div>
    ${item?button(state,'knowledge',item.id,item.state==='pending'?'btn':'quiet'):''}</li>`
}
function controls(site,connected){
  if(!mayManage(site))return ''
  const owner=mine(site), reading=['reading','queued'].includes(site.status), paused=site.status==='paused'
  const key=site.id+'|'+site.version+'|'+site.passId+'|'
  const btn=(label,op,cls='btn',off=false)=>button(label,'manage-website',key+op,cls,disabled(off))
  return `<div class="site-actions flex wrap">
    ${reading?btn('Pause','pause'):paused&&owner?btn('Resume','resume','btn',!connected):''}
    ${reading||paused?btn('Cancel read','cancel','quiet'):owner?
      btn('Check now','refresh','btn',!connected)+btn('Change frequency','cadence','quiet',!connected&&site.cadence==='By hand'):''}
    <div class="fill"></div>${btn('Disconnect','disconnect','quiet danger')}</div>`
}
export function website(){
  const site=get(s.sub)
  const back=button(icon('ChevronLeft',14)+'Sources','go','brain/sources','quiet')
  if(site?.kind!=='website')return empty('Globe','Website unavailable','Check this workspace and your access.',back)
  const rows=sourceRows(site)
  const pending=rows.filter(row=>row.item?.state==='pending').length
  const connected=enabledSite(site.url)
  const running=['reading','queued','paused'].includes(site.status)
  return `<div class="brain-upkeep site-reader">
    ${back}${summary(site.title,site.url)}
    <section class="card stack">
      <div class="line wrap"><h3 role="status">${h(status[site.status])}</h3><span class="pill">${h(scopeLabel(site))}</span></div>
      <div class="line wrap"><p>${site.report.length} of ${rows.length} checked · ${pending} to review</p>
      ${pending?button('To review','go','brain/review','btn'):''}</div>
      ${running?`<progress aria-label="Website pages checked" value="${site.report.length}" max="${rows.length}"></progress>`:''}
      <small>${h(site.cadence)}${site.due?' · Next check '+time(site.due):''}${site.checked?' · Last check '+time(site.checked):''}</small>
      ${site.error?`<p class="danger">${h(site.error)}</p>`:''}
      ${connected?'':'<p class="danger">Reads are off for this website on the current server.</p>'}
      ${site.capped?'<p class="muted">The local limit of 20 addresses was reached. This is a partial result.</p>':''}
      ${controls(site,connected)}
    </section>
    <h3>Pages</h3>
    <p class="muted">Only permitted public links on this website are followed. Changed pages wait for review before agents can use them.</p>
    <ul class="site-pages">${rows.map(pageRow).join('')}</ul>
  </div>`
}
on('manage-website',async value=>{
  const [id,version,passId,operation]=value.split('|')
  const plan=get(id)
  if(!plan)return
  const change=cadence=>action('website.control',{id,version:+version,passId,operation,cadence})
  if(operation==='disconnect')return confirmAction('Disconnect website?',
    'Stop all checks. Individual sources and their review decisions will stay in the Brain. You can remove those sources separately.',
    'Disconnect',async()=>{
      await change()
      if(s.ws?.id===plan.workspace)navigate('brain/sources')
    },true)
  if(operation==='cancel')return confirmAction('Cancel this read?',
    'New pages already saved will remain. This also turns off scheduled checks.',
    'Cancel read',()=>change())
  if(operation==='cadence')return dialog('Keep it up to date',
    select('cadence','Check for changes',enabledSite(plan.url)?['By hand','Daily','Weekly']:['By hand'],plan.cadence)+
    '<p class="dialog-hint">The reader skips pages still waiting for review. Changes appear in To review.</p>'+
    footer(),{submit:values=>change(values.cadence)})
  await change()
})
