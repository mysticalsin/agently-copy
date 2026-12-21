// Original small, single-colour silhouettes. The same geometry scales from
// a 14 point maker mark to a conversation header and honours the user's tint.
export const tones={
  calendar:'#659eb6',shield:'#948dfa',megaphone:'#3888da',tag:'#3682cd',
  receipt:'#10bed4',calculator:'#10bdd1',clipboard:'#639db9',badge:'#b46ab9',
  heart:'#af65b5',inbox:'#b266b7',chart:'#9892fb',bug:'#928dfa',camera:'#ef7ca9',
  bank:'#16bdd8',bubble:'#af68ba',cup:'#408de0',page:'#438ed9',plane:'#418fdc',
  star:'#eac071',support:'#b87dd1'
}
const shadow='<g fill="#171827" fill-opacity=".42">'
const light='<g fill="white" fill-opacity=".47">'
const rect=(x,y,w,d,r=2)=>`<rect x="${x}" y="${y}" width="${w}" height="${d}" rx="${r}"/>`
const path=d=>`<path d="${d}"/>`
const ring=(x,y,r)=>`<circle cx="${x}" cy="${y}" r="${r}"/>`
const strokes=(d,b=2,opacity=.6,tint='#141526')=>`<path d="${d}" stroke-width="${b}" stroke-linecap="round" fill="none" stroke="${tint}" opacity="${opacity}"/>`
const eyes=(x,y,white=false)=>`<g fill="${white?'#fff':'#141720'}"><ellipse cx="${x}" cy="${y}" rx="2.7" ry="3.9"/><ellipse cx="${x+10}" cy="${y}" rx="2.7" ry="3.9"/></g>`
const shade=mark=>shadow+mark+'</g>'
const shine=mark=>light+mark+'</g>'
const panel=rect(9,6,32,39,5)
const design={
  calendar:rect(6,10,38,34,5)+rect(14,4,4,9)+rect(32,4,4,9)+shade(path('M6 19v-4q0-5 5-5h28q5 0 5 5v4Z')+rect(14,4,4,9)+rect(32,4,4,9))+eyes(20,29),
  clipboard:panel+shade(panel)+rect(14,11,22,29,3)+rect(20,3,10,8)+shade(rect(20,3,10,8))+eyes(20,21)+shade(rect(17,31,16,2)+rect(17,35,10,2)),
  badge:panel+shine(rect(19,1,12,7))+shade(rect(19,10,12,2)+rect(15,34,20,2)+rect(20,39,10,2))+eyes(20,23),
  shield:path('M25 2 45 9v14q0 15-20 24Q5 38 5 23V9Z')+strokes('M25 8 40 13v10q0 11-15 18-15-7-15-18V13Z',2,.34)+eyes(20,22),
  megaphone:path('M5 18h8L41 6v35L13 29H5q-2 0-2-2v-7q0-2 2-2Z')+rect(40,4,5,39)+shine(rect(40,4,5,39)+path('M13 29h6l5 14h-6Z'))+eyes(22,23),
  tag:path('M3 24 16 7h26q4 0 4 4v26q0 4-4 4H16Z')+shade(ring(14,24,2.5))+eyes(24,24),
  receipt:path('M8 46V5q0-2 2-2h30q2 0 2 2v41l-5-4-4 4-4-4-4 4-4-4-4 4-4-4Z')+shade(rect(15,32,20,2)+rect(15,36,12,2))+eyes(20,18),
  calculator:rect(10,2,30,46,6)+shade(rect(14,6,22,14,3)+Array.from({length:9},(_,i)=>rect(15+7*(i%3),24+7*Math.floor(i/3),5,5,1)).join(''))+eyes(20,13,true),
  bank:path('M3 16 25 3l22 13q3 3-2 3H5q-5 0-2-3Z')+rect(4,39,42,6)+[8,18,28,38].map(x=>rect(x,22,5,15,1)).join('')+eyes(20,13),
  chart:rect(4,4,42,42,8)+shade(rect(11,30,7,10)+rect(21,25,7,15)+rect(31,20,7,20))+eyes(20,15),
  heart:path('M25 46Q2 30 2 17C2 2 20 1 25 13 30 1 48 2 48 17Q48 31 25 46Z')+eyes(20,22),
  inbox:rect(11,4,28,33,5)+path('M3 27h12l5 6h10l5-6h12v12q0 6-6 6H9q-6 0-6-6Z')+shade(path('M3 27h12l5 6h10l5-6h12v12q0 6-6 6H9q-6 0-6-6Z'))+eyes(20,16),
  bug:strokes('M12 21 3 17m9 11H2m10 6-9 5m35-18 9-4m-9 11h10m-10 6 9 5M21 9l-4-7m12 7 4-7',2.4,.8,'white')+shine(ring(25,13,8))+`<ellipse cx="25" cy="29" rx="15" ry="17"/>`+strokes('M25 13v32',1.5,.34)+eyes(20,26),
  camera:shine(path('M13 12 17 5h16l4 7Z'))+rect(3,10,44,33,6)+shade(ring(25,27,12)+ring(40,16,2))+eyes(20,27,true),
  cup:strokes('M12 11H7Q-1 11 4 20q3 4 10 4M38 11h5q8 0 3 9-3 4-10 4',3,.6,'white')+rect(21,30,8,12)+rect(14,38,22,8)+path('M11 7h28v11q0 15-14 15T11 18Z')+eyes(20,17),
  page:path('M7 9q0-5 5-5h19l11 11v27q0 4-4 4H12q-5 0-5-5Z')+shade(path('M31 4v11h11Z'))+strokes('M15 37q3-5 7 0t7 0',2,.4)+eyes(19,23),
  plane:path('M3 22 46 4 35 44 21 31Z')+shade(path('m46 4-11 40-12-12Z'))+eyes(16,22),
  bubble:rect(3,6,44,30,6)+path('M13 34v10l12-10Z')+eyes(20,21),
  star:path('M25 3 32 16 47 19 36 30 39 45 25 38 11 45 14 30 3 19 18 16Z')+eyes(20,24),
  support:ring(25,25,21)+shade(ring(25,25,13))+eyes(20,22,true)
}
export const portrait=key=>`<svg viewBox="0 0 50 50" fill="currentColor">${design[key]}</svg>`
