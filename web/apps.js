import {ValidationError} from './validation.js'
import {s} from './state.js'
import {icon} from './icons.js'
import {button,on,h,dialog} from './ui.js'

// Original, category-based badges. No publisher images are loaded.
const categories={
  'CRM, sales & calls':['Contact','#f58a58','Find companies, deals and sales contacts.'],
  'Messaging & social':['MessagesSquare','#bb8ee6','Find discussions in your channels and messages.'],
  'Email & calendar':['Mail','#5babe8','Review email or upcoming events.'],
  'Docs, files & knowledge':['BookOpen','#aaa9a4','Find shared documents and reference material.'],
  'Finance & commerce':['ReceiptText','#73cbac','Work with invoices, orders and payment records.'],
  'Projects & code':['SquareCheck','#ad9bec','Follow issues, tasks and project updates.'],
  'Customer support':['Headphones','#66bce9','Review customer questions and conversations.'],
  'Analytics & SEO':['ChartColumn','#f5a94b','Review traffic and performance reports.'],
  'Automation':['Workflow','#d18acf','Connect workflows across your tools.'],
  'Developer & ops':['Terminal','#90c58c','Review development and service operations.'],
  'HR & recruiting':['UserRoundSearch','#e59698','Find candidate and team details.'],
  'Marketing & email':['Megaphone','#e7ca66','Review campaigns and audience information.']
}
export function appMeta(app){
  const [glyph,tint,summary]=app.sourcePosition?[app.icon,app.tint,app.description]:(categories[app.category]||['Plug','#999',app.category])
  return {glyph,tint,summary,badge:`<span class="app-badge symbol" style="color:${tint}">${icon(glyph,17,2.2)}</span>`}
}
on('app-detail',name=>{
  const app=s.catalog.apps.find(item=>item.name===name)
  if(!app) throw new ValidationError('This connector is unavailable.')
  const meta=appMeta(app)
  dialog(app.name,`<div class="flex">${meta.badge}<span class="fill">${h(app.category)}</span><span class="pill">Disconnected</span></div>
    <p>${h(meta.summary)}</p>
    <p class="dialog-hint">${app.status==='listed'?'This connection needs an authorized provider and a permission review. The local app has no access to this account.':'This integration appears in documentation. Local connection is unavailable.'}</p>
    <div class="flex end">${button('Connections','go','settings/connections','btn')}${button('Close','dismiss','','primary')}</div>`,
    {form:false})
})
