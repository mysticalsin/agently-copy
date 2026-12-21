import {portrait,tones} from './portraits.js'

// Original face shapes with Lucide symbols for the more literal job badges.
export function icon(name, size=16, weight=1.7) {
  if (!/^[A-Za-z0-9]+$/.test(name)) return ''
  return `<svg class="ico" aria-hidden="true" focusable="false" width="${size}" height="${size}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="${weight}" stroke-linecap="round" stroke-linejoin="round"><use href="/symbols.svg#${name}"></use></svg>`
}
export const faces = {
  orbit:['#8da3be','Bot'],support:['#b980dc','Headphones'], search:['#388ad9','Search'], pen:['#ed82aa','PenTool'],
  calendar:['#ffbc5d','CalendarDays'], shield:['#99acff','Shield'], megaphone:['#ec8775','Megaphone'],
  tag:['#a294ec','Tag'], receipt:['#63b7a3','ReceiptText'], calculator:['#83bbd7','Calculator'],
  clipboard:['#efaf65','Clipboard'], badge:['#de92cf','BadgeCheck'], heart:['#fa828e','Heart'],
  inbox:['#76bcd7','Inbox'],chart:['#6cceb2','ChartColumn'],bug:['#b0c96c','Bug'],
  camera:['#f499b8','Camera'], bank:['#6cc2a0','Landmark'], bubble:['#8cbbea','MessageCircle'],
  cup:['#f1b864','Trophy'],page:['#7dadf4','FileText'],plane:['#a894f7','Send'],star:['#e6bb6d','Star']
}
export const mark = (size=20)=>`<span class="mark" aria-hidden="true" style="--size:${size}px"><svg viewBox="0 0 40 40"><path d="M7 18 31 8 18 33l-1-11 9-10-12 9Z M25 27l6-12v12Z" fill="currentColor"/></svg></span>`
export function face(agent, size=26) {
  const key = (typeof agent === 'string' ? agent : agent?.face) || 'orbit'
  const [fallback,glyph] = faces[key] || faces.star
  const tint=tones[key]||fallback
  const head = `<span aria-hidden="true" style="--size:${size}px;--tone:${tint}" class="face`
  if (key === 'orbit') return head+' orbit"><i></i></span>'
  const eyes = (x,y)=>`<ellipse fill="#201c25" cx="${x}" cy="${y}" rx="2.6" ry="3.9"/><ellipse fill="#201c25" cx="${x+10}" cy="${y}" rx="2.6" ry="3.9"/>`
  if (key === 'search' || key === 'pen') {
    const drawing = key === 'search'
      ? `<path d="m32 32 14 14" stroke-width="7" stroke="currentColor" stroke-linecap="round"/><circle cx="21" cy="21" r="17" fill="currentColor"/><circle cx="21" cy="21" r="13.5" stroke="#1a1a1a" stroke-opacity=".35" stroke-width="2.2" fill="none"/>${eyes(16,21)}`
      : `<path d="M24 2C13 10 5 25 12 33l12 13 12-13C43 25 35 10 24 2Z" fill="currentColor"/><path d="M24 45V31" stroke="#311b35" stroke-opacity=".45" stroke-width="2"/><circle cx="24" cy="31" r="2" fill="#311b35" fill-opacity=".45"/>${eyes(19,21)}`
    return `${head}"><svg viewBox="0 0 50 50">${drawing}</svg></span>`
  }
  if(tones[key]) return `${head}">${portrait(key)}</span>`
  return `${head} badge-face">${icon(glyph,Math.round(size*.66),2.2)}</span>`
}
