import {marketplacePage} from './marketplace.js'
import {brainPage} from './brain.js'
import {pageChat} from './page-chat.js'
import {artifactPage} from './artifacts.js'
import {settingsPage} from './settings.js'
import {canvasPage} from './canvas.js'
import './editor.js'
import './import-agent.js'
import {dock} from "./dock.js"
import {s,start} from './state.js'
import {host,showCompanion} from './companion.js'
import {guard} from './ui.js'
import {shell,welcome,applyTheme} from './shell.js'
import {chatPage} from './agents.js'

const pages={pages:pageChat,marketplace:marketplacePage,brain:brainPage,artifacts:artifactPage,settings:settingsPage,canvas:canvasPage,agents:chatPage, rooms:chatPage}
function render() {
  if(!s.ws || s.busy) return welcome()
  if(host) {
    applyTheme(s.ws.personal)
    return dock()
  }
  return shell((Object.hasOwn(pages,s.page)?pages[s.page]:chatPage)(),dock())
}
start(render).then(guard(showCompanion))
