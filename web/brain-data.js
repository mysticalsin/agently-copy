import {s,all,get,agents,mine} from './state.js'
import {h,button,date} from './ui.js'
import {icon} from './icons.js'

export const relations=['Team','Customers','Prospects','Partners','Investors','Vendors']
export const areas={
  Business:{icon:'Briefcase',intro:()=>`What ${s.ws.name} sells, what it costs and why people buy. Agents read it before they write anything about you.`,slots:{
    'What we sell':'Describe your products or services, the problem they solve, and current pricing.',
    'Why customers choose us':'Explain your differentiators and add examples of when customers choose you.'
  }},
  Customers:{icon:'Target',intro:()=>'Who buys, who you sell against, and every account you have.',slots:{
    'Who we target':'Describe your ideal customer, their problems, and what qualifies a good prospect.',
    'Who we compete with':'Name the alternatives your customers consider and explain how you compare.'
  }},
  People:{icon:'UsersRound',intro:()=>`Anyone ${s.ws.name} works with: the team, customers, prospects, partners, investors and vendors. Agents check here before they write to someone.`,
    slots:Object.fromEntries(relations.map(k=>[k,'Add the name, role and context that will help your team work with this person.']))},
  Voice:{icon:'PencilLine',intro:()=>`How ${s.ws.name} sounds. Every agent writes this way, and every send still waits for you.`,slots:{
    'How we sound':'Describe your writing voice and paste an example that sounds like you.',
    'Preferences and things to avoid':'List preferred formats, corrections, and wording or approaches to avoid.'
  }},
  Playbooks:{icon:'BookOpen',intro:()=>'How the work gets done here, step by step, and what good looks like.',slots:{
    'How to do the work':'Describe the steps for a repeatable job, such as researching prospects or drafting outreach.',
    'What good work looks like':'Add your quality checklist, qualification criteria, or review requirements. App approval settings still govern actions.'
  }},
  Learnings:{icon:'Lightbulb',intro:()=>'What you’ve found out and what you’ve decided, with dates.',slots:{
    'What we have learned':'Save research findings, audit results, or experiment outcomes with their date and source.',
    'What we have decided':'Record a decision, when it was made, and the reasoning behind it.'
  }}
}
export const sourceIcons={Memory:'FileText',Webpage:'Globe',File:'Files',Imported:'Download'}
export const known=area=>all('knowledge').filter(k=>(!area||k.area===area)&&k.state==='approved'&&get(k.source)?.enabled).sort((a,b)=>b.updated-a.updated)
export const pending=()=>all('knowledge').filter(k=>k.state==='pending')
export const mayManage=k=>k.scope==='workspace'?s.ws.admin:mine(k)
export const mayReview=k=>mayManage(k)||k.room&&mine(get(k.room))
export const folders=()=>new Set([...all('source').map(v=>v.folder).filter(Boolean),...all('folder').map(f=>f.name)])
export const folderCount=()=>folders().size+' '+(folders().size===1?'folder':'folders')
export const sourceCount=()=>all('source').length+1
export const readers=()=>agents().sort((a,b)=>Number(b.lead)-Number(a.lead)||b.created-a.created)
export function summary(title,detail='',cls='') {
  return `<header class="brain-section ${cls}"><h1>${h(title)}</h1><p>${h(detail)}</p></header>`
}
export function knowledgeLine(k){
  const enabled=get(k.source)?.enabled
  const stamp=enabled?k.state==='approved'?date(k.updated):k.state:'disabled'
  return button(`${icon(areas[k.area].icon)}<span class="clip">${h(k.title)}</span><small>${h(stamp)}</small>`,'knowledge',k.id,'knowledge-line')
}
export function line(glyph,title,detail,cmd,key,tail=''){
  return button(`${icon(glyph)}<span class="fill"><b class="clip">${h(title)}</b><small class="clip">${h(detail)}</small></span>${tail}`,cmd,key,'brain-line')
}
