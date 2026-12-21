import {s} from './state.js'
import {$,on,h,dialog,footer,button} from './ui.js'
import {block,setting,toggle,open,change} from './settings-ui.js'

const symbols={Control:'⌃',Alt:'⌥',Meta:'⌘',Shift:'⇧'}
export const describeKey=key=>key.split('+').map(k=>symbols[k]||k).join(' ')
const defaultKey='Alt+Space'
function keyName(event){
  const key=event.code==='Space'?'Space':/^[a-z0-9]$/i.test(event.key)?event.key.toUpperCase():
    event.altKey && /^(Key[A-Z]|Digit[0-9])$/.test(event.code)?event.code.at(-1):''
  if(!key||event.isComposing||event.getModifierState('AltGraph'))return ''
  const mods=[event.ctrlKey&&'Control',event.altKey&&'Alt',event.metaKey&&'Meta'].filter(Boolean)
  return mods.length?[...mods,...(event.shiftKey?['Shift']:[]),key].join('+'):''
}
export function matchesNotch(event,p){
  return p.notchShortcut && !event.repeat && keyName(event)===p.notchKey
}
export function shortcutSettings(){
  const p=s.ws.personal
  const key=describeKey(p.notchKey)
  return block('Shortcuts',
    setting('Keyboard shortcuts','Get around without a mouse.',open('View','shortcuts'))+
    setting('Open the notch',p.notch?'Works while this window has focus.':'Turn on the notch in Settings to use this shortcut.',
      `<div class="flex key-settings">
        <kbd>${h(key)}</kbd>${button('Change','key-change','','quiet','data-focus="change-key"')}
        ${p.notchKey!==defaultKey?open('Use default','key-default'):''}
        ${toggle('notchShortcut','Notch shortcut')}</div>`)+
    setting('Talk to Linus','Global shortcuts and voice control require the Mac app.',open('Linus','go','settings/linus',true)))
}
on('key-default',()=>change('personal',{notchKey:defaultKey}))
on('key-change',()=>{
  const previous=s.ws.personal.notchKey
  let next=''
  const form=dialog('Open the notch',`<p class="dialog-hint">Hold Control, Option (Alt) or Command and press a letter, number or Space. Press Esc to cancel.</p>
    <div class="record-key" role="status" tabindex="0" autofocus>Press the new keys</div>
    <small>Some keys are reserved by your browser or system. Choose another combination if nothing appears. This shortcut only works in this window.</small>
    ${footer('Save shortcut')}`,{
    submit:()=>next?change('personal',{notchKey:next},{notchKey:previous}):false
  })
  const save=$('[type=submit]',form),display=$('.record-key',form)
  save.disabled=true
  form.addEventListener('keydown',event=>{
    if(event.key==='Escape'||event.key==='Tab'||(event.key==='Enter'&&!event.metaKey&&!event.ctrlKey)||
        (event.target.matches('button')&&event.code==='Space'&&!event.ctrlKey&&!event.metaKey&&!event.altKey))return
    event.preventDefault()
    event.stopPropagation()
    if(event.repeat||Object.hasOwn(symbols,event.key))return
    next=keyName(event)
    if(/^(Control|Meta)\+[KN1-9]$/.test(next)){
      display.textContent='This key already opens a workspace command.'
      next=''
    }else display.textContent=next?describeKey(next):'Use a modifier with a letter, number or Space.'
    save.disabled=!next
  })
})
on('shortcuts',()=>{
  const p=s.ws.personal
  const keys=[
    ['Search or ask Linus','⌘ K'],['Hire an agent','⌘ N'],['Linus','⌘ 1'],['Specialists in sidebar order','⌘ 2 – 9'],
    ['Hide or show sidebar','⌘ \\'],['Settings','⌘ ,'],['Shortcuts','⌘ /'],
    ['Notch',p.notchShortcut&&p.notch?describeKey(p.notchKey):'Off'],
    ['Send',p.send==='Enter'?'Enter':'⌘ Enter'],['New line','⇧ Enter'],['Confirm a focused proposal','⌘ Enter'],
    ['Decline a focused request','Esc'],['Conversation menu','⇧ F10'],['Close','Esc']
  ]
  dialog('Keyboard shortcuts',`<div class="stack">${keys.map(([label,key])=>`<div class="line">${h(label)}<kbd>${h(key)}</kbd></div>`).join('')}</div>
    <small>Use Ctrl for ⌘ outside macOS. Some shortcuts are reserved by browsers.</small>`,{form:false})
})
