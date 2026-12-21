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
const labels={
  HubSpot:['Network','#fa764c','Contacts, companies, deals and notes from your CRM.'],
  Slack:['Hash','#59cbaa','Read, search and post in your channels, threads and DMs.'],
  Outlook:['Mail','#4899ea','Read and manage your Outlook email and calendar.'],
  Superhuman:['Zap','#bdbdbd','Triage threads and manage calendar items. Superhuman keeps control of sending mail.'],
  Gmail:['Mail','#eb766b','Read, draft and send email from Gmail.'],
  Notion:['Notebook','#cdcdcd','Pages and databases from your workspace.'],
  'Google Calendar':['CalendarDays','#72aff7','Review events and find time for meetings on your calendars.'],
  Stripe:['ReceiptText','#a395ff','Customers, invoices, subscriptions and payment records.'],
  Linear:['ChartNoAxesColumn','#9998f6','Issues and project updates from the team’s workspace.'],
  Intercom:['Headphones','#5fa9fa','Support conversations and customer conversation transcripts.'],
  'Google Drive':['Folder','#8fc58a','Review shared documents, spreadsheets and other files.'],
  GitHub:['GitBranch','#c3c4c6','Repositories, issues and pull requests in the projects you select.'],
  'X (Twitter)':['AtSign','#c4c5c7','Search posts and mentions, draft replies and publish updates.'],
  LinkedIn:['BriefcaseBusiness','#62abf5','Publish posts and manage professional content.'],
  Jira:['ListChecks','#579fff','Review tickets, status and project activity in Jira Cloud.'],
  'Jira Data Center':['Server','#66a6ff','Self-hosted Jira issues, comments and transitions.'],
  Confluence:['BookOpen','#659cfc','Find pages, team spaces and guides in your organization’s wiki.'],
  Asana:['CircleDot','#f08798','Tasks and projects from your teams.'],
  Attio:['Contact','#c9c4bd','People, accounts, deal records and company notes.'],
  Dropbox:['Box','#6ba7fd','Shared files and folders across a Dropbox workspace.']
}
export function appMeta(app){
  const [glyph,tint,summary]=labels[app.name]||categories[app.category]||['Plug','#999',app.category]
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
