import {s,all,get} from './state.js'
import {button,checkbox,date,h} from './ui.js'
import {icon,face} from './icons.js'

export const report=()=>all('discovery')[0]
export const specFor=name=>s.catalog.agents.find(r=>r.name===name)||s.catalog.teams.find(r=>r.name===name)
export const installed=row=>get(row.target)||[...all('agent'),...all('room')].find(a=>a.template===row.template)
export const available=row=>!row.target&&!installed(row)&&!row.skipped&&specFor(row.template)
export const bulkRows=record=>record.rows.filter(row=>available(row)&&!specFor(row.template).apps.length)
const rhythm={daily:'Every day',weekdays:'Every weekday',weekly:'Every Monday'}
function line(row){
  const name=row.template
  const spec=specFor(name)
  const match=installed(row)
  const team=!!spec?.agents
  const missing=spec?.apps?.length>0
  const short=`<p>${h(spec?.purpose)}</p>`
  const counted=`<small>${team?'Team · ':''}${row.count} conversations${missing?' · Apps disconnected':''}</small>`
  const text=match?`<p>${h(match.name)} · ${match.archived?'Archived':'In your workspace'}</p>`:row.target?'':short
  const open=match?.archived?button('Manage','go','marketplace/yours','btn'):match?
    button(team?'Open room':'Open chat','agent',match.id,'btn'):'<small>Removed</small>'
  const actions=match||row.target?open:row.skipped?button('Undo skip','discovery-undo',name,'btn'):
    button('Skip','discovery-skip',name,'quiet')+button('Details','discovery-details',name,'btn')+
    (!team?button('Review agent','discovery-review',name,'quiet'):'')
  return `<section class="found-role card">
    <header class="flex">${team?icon('UsersRound',24):face(spec,28)}<span class="fill">
      <strong>${h(name)}</strong>${counted}</span></header>
    ${row.skipped&&!match?'<small>Skipped</small>':text}
    <div class="flex end wrap">${actions}</div></section>`
}
export function results(record){
  const choices=bulkRows(record)
  const rows=record.rows.filter(r=>specFor(r.template))
  return `<div class="line"><span><b>From your chats</b><small class="block-copy">${record.total} conversations · available until ${date(record.expires)}</small></span>
    ${button('Read again','discovery-new','','btn')}</div>
    ${rows.length?`<p class="dialog-hint">Topics that appeared in at least three chats. Review each match. Hire all leaves out skipped jobs and those that need disconnected apps.</p>
      <div class="found-list">${rows.map(line).join('')}</div>`:`<div class="card">
        <h3>Nothing kept coming up</h3><p class="dialog-hint">No listed job appeared in at least three of your chats. Try reading all of them or use another export.</p></div>`}
    <footer class="line wrap">
      ${button('Clear results','discovery-clear','','quiet danger')}<span class="fill"></span>
      ${button('Close','dismiss','','quiet')}
      ${choices.length?button('Hire all','discovery-all','','primary'):''}
    </footer>`
}
export function details(rows,multiple){
  const selected=rows.map(row=>{
    const spec=specFor(row.template)
    const team=!!spec.agents
    return `<section class="found-detail stack" data-found="${h(row.template)}">
      <div class="flex">${team?icon('UsersRound',24):face(spec,32)}<h3>${h(spec.name)}</h3></div>
      <p>${h(spec.purpose)}</p>
      <small>The local reader matched ${team?'a sequence of related topics':'this topic'} in ${row.count} different conversations. Check the match before hiring.</small>
      ${team?`<div class="card"><strong>Private room · ${h(spec.agents[0].name)} leads</strong>
        ${spec.agents.map(r=>`<div class="flex">${face(r,21)}${h(r.name)}</div>`).join('')}</div>`:''}
      ${spec.apps.length?`<div class="card"><strong>Apps disconnected</strong><p>${h(spec.apps.join(', '))}</p>
        <small>You can hire for work with local files and approved knowledge only.</small></div>`:''}
      ${row.rules.length?`<fieldset><legend>What it already knows</legend>
        <p class="dialog-hint">Common instructions, phrased from a fixed list. Uncheck any you want to leave out.</p>
        ${row.rules.map(id=>checkbox('rule',h(s.catalog.discoveryRules[id]),true,id)).join('')}</fieldset>`:''}
      ${row.cadence?`<fieldset><legend>Suggested schedule</legend>
        ${checkbox('paused','Add a paused schedule',false)}
        <small>${rhythm[row.cadence]} at 9 AM · Most matching chats mention this frequency. The suggested time is adjustable. Review the search and time before resuming.</small>
        <code>/search ${h(spec.name)}</code></fieldset>`:'<small>Runs when you ask. No scheduled work will be added.</small>'}
    </section>`
  }).join('')
  return `<small>Private · ${h(s.ws.workspace.model)} · Ask me first · No connected accounts</small>
    ${selected}
    <footer class="form-end">${button('Back','find-agents','','quiet')}
      <button class="primary" type="submit">${multiple?'Hire '+rows.length:specFor(rows[0].template).agents?'Hire team':'Hire'}</button>
    </footer>`
}
export function suggestion(inChat=false){
  const plan=report()
  const row=plan?.rows.find(r=>r.template===plan.reminder)
  if(!row||!available(row))return ''
  const spec=specFor(row.template)
  const title=`${spec.agents?icon('UsersRound',24):face(spec,24)}<strong class="clip">${h(spec.name)}</strong>`
  if(!inChat)return `<div class="list-head">Linus suggests</div>
    ${button(title,'discovery-details',spec.name,'roster-row found-sidebar')}`
  return `<section class="request setup-card" aria-label="Linus suggests">
    <small>Linus suggests</small><div class="flex">${title}</div>
    <p>${h(spec.purpose)}</p><small>Based on a topic in ${row.count} of your conversations.</small>
    <div class="flex end">${button('Not now','discovery-later',spec.name,'quiet')}
      ${button('Details','discovery-details',spec.name,'btn')}</div></section>`
}
