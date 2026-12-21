import {s,action,draw,get,mine,openJob,runs} from './state.js'
import {button,disabled,h,on,rev} from './ui.js'

function reports(){
  return runs().filter(j=>mine(j)&&j.invoiceReport&&j.status==='completed')
}

function available(report){
  return report&&reports().at(-1)?.id===report.id&&
    get(report.agent)?.version===report.configVersion&&
    report.attachments.every(k=>get(k)?.version===report.fileVersions[k])
}

export function invoiceCanRetry(j){
  if(!j.invoiceRequest)return true
  const {report,invoice}=j.invoiceRequest
  if(!available(get(report)))return false
  return runs().filter(i=>i.invoiceRequest?.report===report&&i.invoiceRequest.invoice===invoice).at(-1)?.id===j.id
}

export function invoiceReference(j){
  const ref=j.invoiceRequest
  if(!ref)return ''
  return get(ref.report)?button('Invoice '+h(ref.invoice)+' · source review','job',ref.report,'link'):'<small>Source unavailable</small>'
}

export function invoiceCard(j,compact){
  if(!j.invoiceReport||!mine(j))return ''
  const rows=j.invoiceReport.rows
  const size=compact?3:5
  const slot=j.id+'|'+size
  const offset=s.filters.invoicePage?.[slot]||0
  const agent=get(j.agent)
  const active=available(j)
  const can=active&&agent?.tools.includes('Drafts')&&agent.permission!=='Read only'
  const notice=!active?'Earlier review or changed source. Run a new review to prepare reminders.':
    !can?'Drafts are off or access is read only.':'A reminder opens an unsent draft for your review.'
  const byInvoice=new Map(runs().filter(r=>r.invoiceRequest?.report===j.id).map(r=>[r.invoiceRequest.invoice,r]))
  const held=new Set(reports().flatMap(item=>item.invoiceReport.rows.filter(r=>r.reason==='Disputed').map(r=>r.id.toLowerCase())))
  const pages=rows.length>size?`<div class="line">
    ${button('Previous','invoice-page',slot+'|'+(offset-size),'quiet',disabled(offset===0))}
    <small role="status">${offset+1}–${Math.min(rows.length,offset+size)} of ${rows.length}</small>
    ${button('Next','invoice-page',slot+'|'+(offset+size),'quiet',disabled(offset+size>=rows.length))}
  </div>`:''
  return `<section class="invoice-review stack card" aria-label="Invoice review" tabindex="-1" data-list="${slot}">
    <small>${notice}</small>
    ${rows.slice(offset,offset+size).map(row=>{
      const job=byInvoice.get(row.id)
      const reason=row.reason||(held.has(row.id.toLowerCase())?'Earlier dispute':'')
      const description=row.days>0?row.days+' day'+(row.days===1?'':'s')+' late':'Due '+row.due
      const label=reason||description+' · '+row.tone
      return `<div class="line wrap invoice-row">
        <div class="fill"><strong>${h(row.id)} · ${h(row.account||'No account')}</strong>
          <small>${h(row.currency)} ${h(row.amount)} · ${h(label)} · row ${row.row}</small></div>
        ${job?button(job.status==='waiting'?'Review draft':'Open reminder','job',job.id,'btn'):
          !reason&&can?button('Prepare reminder','invoice-reminder',j.id+'|'+row.id,'btn',
            `aria-label="Prepare reminder for ${h(row.id)}"`):''}
      </div>`
    }).join('')}
    ${pages}
  </section>`
}

on('invoice-page',(key,el)=>{
  const [id,size,page]=key.split('|')
  const job=get(id)
  if(!job?.invoiceReport||+page<0||+page>=job.invoiceReport.rows.length)return
  const slot=id+'|'+size
  const panel=el.closest('.transcript')?.dataset.scroll
  s.filters.invoicePage||={}
  s.filters.invoicePage[slot]=Number(page)
  draw()
  document.querySelector(`[data-scroll="${panel}"] [data-list="${slot}"]`)?.focus()
})

on('invoice-reminder',async(key,el)=>{
  const [id,invoice]=key.split('|')
  const report=get(id)
  if(!report)return
  el.disabled=true
  try{
    const request=await action('invoice.reminder',{...rev(report),invoice},{nonce:crypto.randomUUID()})
    const saved=get(request.id)
    if(saved&&s.id===report.agent&&!el.closest('.float-chat'))openJob(saved)
  }finally{el.disabled=false}
})
