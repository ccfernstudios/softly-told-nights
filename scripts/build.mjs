import fs from 'node:fs'
import assert from 'node:assert/strict'
const read=n=>JSON.parse(fs.readFileSync('content/'+n+'.json','utf8'))
const videos=read('videos'),lists=read('playlists'),names=read('playlist-titles')
const escape=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const channel='https://www.youtube.com/@SoftlyToldNights'
const watch='https://www.youtube.com/watch?v='
const ids=new Set(videos.map(v=>v.id))
assert(ids.size&&ids.size===videos.length)
const moon='<svg viewBox="0 0 48 48" width="42" height="42" fill="currentColor" aria-hidden="true"><path d="M26 4A20 20 0 1 0 44 30A19 19 0 0 1 26 4Z"/><path d="M34 3Q35 12 41 13Q35 14 34 23Q33 14 27 13Q33 12 34 3M22 17L23 21 26 22 23 23 22 27 21 23 18 22 21 21Z"/></svg>'
const brand='<a class="brand" href="#top">'+moon+'Softly Told Nights</a>'
const play='<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M3 1L15 8 3 15Z"/></svg>'
const ambience=new Set((lists.PLRWbzmBgKBWA||[]).map(v=>v.id))
function card(v){
 assert(ids.has(v.id)&&/^[\w-]{11}$/.test(v.id)&&/^(?:\d+:)?\d+:\d\d$/.test(v.duration))
 const sounds=ambience.has(v.id)||/no talking|ambience|sounds for sleep/i.test(v.title)
 const name=escape(v.title.split('|')[0].trim())
 return `<a class="card" data-kind="${sounds?'sounds':'story'}" href="${watch+v.id}" aria-label="${escape(v.title)} on YouTube"><div class="cover"><img loading="lazy" alt="" src="art/watch-${v.id}.webp"><span class="length">${v.duration}</span><span class="start">${play}</span></div><small>${sounds?'Sleep ambience':'Bedtime story'}</small><h3>${name}</h3></a>`
}
const collections=Object.entries(lists).map(([id,items])=>{
 assert(/^PL[\w-]{10,64}$/.test(id)&&items.length)
 const pic=fs.existsSync('art/playlist-'+id+'.webp')?'playlist-'+id:'watch-'+items[0].id
 return `<details><summary><img loading="lazy" alt="" src="art/${pic}.webp"><span>${escape(names[id])}<small>${items.length} video${items.length===1?'':'s'}</small></span></summary><a class="link" href="https://www.youtube.com/playlist?list=${id}">Play on YouTube ↗</a><div class="grid">${items.map(card).join('')}</div></details>`
}).join('')
const html=`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Softly Told Nights | Bedtime Stories for Adults &amp; Sleep Ambience</title>
<meta name="description" content="Settle in with gently narrated bedtime stories for adults, cozy classics, quiet history, soft rain and fireside sounds from Softly Told Nights.">
<link rel="canonical" href="https://softlytoldnights.com/"><meta name="referrer" content="no-referrer"><link rel="stylesheet" href="night.css"><script defer src="night.js"></script></head>
<body id="top"><header><div class="wrap">${brand}<nav><a href="#library">Listen</a><a href="#playlists">Playlists</a><a href="#about">About</a></nav><a class="tube" href="${channel}">${play} YouTube ↗</a></div></header>
<main><section class="hero"><img src="art/canal.webp" fetchpriority="high" alt="A lantern-lit narrowboat moored by a snowy towpath"><div class="wrap"><div class="intro">
<small>✦ &nbsp; Bedtime stories for adults</small><h1>Drift off to a<br><em>quiet story.</em></h1>
<p>A soft British voice, gentle piano and stories that slow down as the night draws in.</p>
<a class="btn" href="${watch}sG3ZZsqGS8o"> ${play} Listen on YouTube</a><div class="caption">A Winter Night on a Canal Boat &nbsp; · &nbsp; 1 hr 21 min</div></div></div></section>
<div class="wrap"><section id="library"><div class="row"><h2>Latest videos</h2><div class="filters" hidden><button data-show="all" aria-pressed="true">All</button><button data-show="story" aria-pressed="false">Stories</button><button data-show="sounds" aria-pressed="false">Ambience</button></div></div>
<div class="grid">${videos.map(card).join('')}</div></section>
<section id="playlists"><h2>Playlists</h2>${collections}</section>
<section id="about">${moon}<h2>About Softly Told Nights</h2><p>Some nights, a familiar story helps. Other nights, all you want is rain against the glass. Here you’ll find gentle retellings of old favorites, original tales and quiet moments from history, all told slowly for adults.</p><p>For a night without words, choose Ambience and settle in with a crackling fire, falling rain or winter wind.</p><a class="link" href="${channel}">Visit Softly Told Nights on YouTube ↗</a></section></div></main>
<footer class="wrap">${brand}<p>This site does not collect any information. Videos open on YouTube.</p><a href="#top">Back to top ↑</a></footer></body></html>`
const feature=videos.find(v=>v.id==='sG3ZZsqGS8o')
const page=feature?html:html.replace(/<a class="btn".*?<\/div>/,'<a class="btn" href="#library">Browse the library</a>')
fs.mkdirSync('dist/art',{recursive:true})
for(const f of new Set(['night.css','night.js',...Array.from(page.matchAll(/src="(art\/[\w-]+\.webp)"/g),m=>m[1])]))fs.copyFileSync(f,'dist/'+f)
fs.writeFileSync('dist/index.html',page)
console.log(videos.length,'videos',Object.keys(lists).length,'playlists')
