import {h} from './ui.js'

// Logical bar widths measured at the default 380-point rail. Clamp to the
// available row at narrow widths. The status is the only accessible content.
const standard=[[167,150],[109,126],[150,175]]
const layouts={
  Files:['files',[[230,115],[207,115],[184,115],[161,115]]],
  Drafts:['drafts',[[128,80],[107,59],[86,80]]],
  'Side chat':['side',[[190,170],[124,144],[170,200],[144,131]]],
  Schedules:['schedules',[[115,149],[115,149],[115,149]]],
  Memory:['memory',[[197],[129],[177]]]
}
export function panelLoading(name){
  const [type,rows]=layouts[name]||['regular',standard]
  return `<div class="skeleton loading-${type}" role="status" aria-label="Loading ${h(name)}">
    ${rows.map(([top,bottom])=>`<div aria-hidden="true"><i></i>
      <div><span style="width:${top}px"></span>${bottom?`<span style="width:${bottom}px"></span>`:''}</div>
      ${type==='schedules'?'<b></b>':''}</div>`).join('')}</div>`
}
