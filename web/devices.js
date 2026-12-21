import {api} from './api.js'
import {s,all,path,afterDraw,draw,refresh} from './state.js'
import {on,h,button,clock,date,toast} from './ui.js'
import {block,setting,open,toggle,inactiveSwitch,muted} from './settings-ui.js'
import {bannerStatus} from './notifications.js'

const groups={
  uploads:'Original uploads',library:'Pages, drafts and file details',chats:'Conversations and runs',
  brain:'Brain and sources',imports:'Pending imports',revisions:'Previous versions',other:'Other records'
}
function bytes(n){
  if(n==null)return 'Unknown'
  if(n<1000)return n+' B'
  const unit=Math.min(4,Math.floor(Math.log10(n)/3))
  return (n/(1000**unit)).toFixed(2)+' '+['B','KB','MB','GB','TB'][unit]
}
function storage(){
  const {data,error,busy}=s.filters.measurement||{}
  const hint=error || (busy||!data?'Measuring…':[
    data.count+' owned records',date(data.measured)+' at '+clock(data.measured),
    data.revision===s.ws.revision?'':'Workspace changed'
  ].filter(Boolean).join(' · '))
  const summary=data?bytes(data.total):'—'
  const control=button(busy?'Measuring…':error?'Try again':'Measure again','measure','','btn',busy?'disabled':'')
  const lines=data?Object.entries(groups).map(([key,label])=>
    `<div class="line"><span>${label}</span><span>${bytes(data.sizes[key])}</span></div>`).join(''):''
  return block('Storage on this computer',
    `<div class="setting-row" aria-live="polite" aria-busy="${!!busy}"><div class="fill">
      <h4>Here in ${h(s.ws.name)} · ${summary}</h4><p class="${error?'danger':''}">${h(hint)}</p></div>${control}</div>`+
    (data?`<div class="storage-list">${lines}<div class="line"><b>Free on this device</b>${bytes(data.free)}</div>
    <p>Sizes include your visible records in this workspace. Database overhead, account exports and the original files outside this app are excluded.</p></div>`:'')+
    setting('Old copies of Claude Code and Codex','The local server manages no runtime installations.',
      '<button type="button" class="btn" disabled>Clear</button>')+
    setting('Logs and caches','No persistent app logs or page preview caches to clear.',
      '<button type="button" class="btn" disabled>Clear</button>'))
}
async function measure(redraw=true){
  if(s.filters.measurement?.busy)return
  const result=s.filters.measurement={busy:true,data:s.filters.measurement?.data}
  if(redraw)draw()
  try{result.data=await api(path()+'/storage')}
  catch(error){result.error=error.message}
  finally{
    result.busy=false
    if(s.filters.measurement===result&&s.page==='settings'&&s.id==='devices')draw()
  }
}
afterDraw(()=>{
  if(s.page==='settings'&&s.id==='devices'&&s.ws){
    if(!s.filters.measurement)measure(false)
  }else delete s.filters.measurement
})
on('measure',()=>measure())
on('check-service',async()=>{
  await refresh(true)
  if(s.page!=='settings'||s.id!=='devices')return
  toast('Local server reachable. Notifications · '+bannerStatus())
})

function folders(){
  const {folders=[],saveFolders=[]}=s.session.capabilities
  const plans=all('folder')
  const running=plans.filter(f=>folders.includes(f.name)&&!f.paused)
  const destinations=running.filter(f=>saveFolders.includes(f.name))
  const enabled=folders.length||plans.length
  const label=enabled?open('Manage folders','go','brain/folders',true):muted('No folder access')
  const intro=enabled?`${folders.length} enabled here · ${running.length} active · ${destinations.length} set up to save new files. Sync reads the folders you choose. Every new file needs a separate review.`:
    'Only files you add are available here. This browser cannot grant general access to your computer. To sync a private folder, start the local server with a dedicated folder enabled and choose its files in Brain. File saves need separate setup and your approval each time.'
  return setting('Use files outside uploads',intro,label,'','HardDrive')
}
export function devices(){
  return block('This computer',
    setting('Open when you log in','Requires a native app. Closing the window leaves the local server running.',inactiveSwitch('Open when you log in'))+
    setting('Keep this computer awake','This server cannot prevent sleep. Work stops while your computer sleeps.',
      '<select disabled aria-label="Keep this computer awake"><option>Off</option></select>')+
    setting('Ask before quitting','Warn before leaving this page while jobs are active.',toggle('quitWarning','Ask before quitting')),'browser session')+
    block('Permissions',[
      ['MousePointer2','Accessibility','Point to elements in other apps.'],
      ['Mic','Microphone','Talk to Linus using a connected dictation service.'],
      ['Monitor','Screen Recording','Share a screen with an agent.']
    ].map(([glyph,key,detail])=>setting(key,detail,muted('No app access'),'',glyph)).join('')+
      folders()+
      setting('Notifications','For notices outside this window.',`<div class="flex">${muted(bannerStatus())}${open('Preferences','go','settings/notifications')}</div>`,'','Bell')+
      setting('Local service','Check the connection and notification access again.',open('Check again','check-service')),
      'this browser and local service')+
    block('Updates',setting('Local build','Update manually from the Git project.',muted('No automatic downloads')))+
    storage()+
    block('Your phone',setting('Pair a device','Requires a connected service.',muted('Unavailable')))+
    block('Signed in on',setting('This computer',s.ws.actor,muted('Local only')))
}
