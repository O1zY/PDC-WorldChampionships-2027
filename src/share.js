// Renders docs/ into a 1080x1350 image for LinkedIn: node src/share.js <url> <out.png>
const {chromium}=require('playwright');(async()=>{
const [,,url,out]=process.argv,b=await chromium.launch(),p=await b.newPage({viewport:{width:1280,height:900},deviceScaleFactor:2});
await p.goto(url);await p.waitForSelector('#board .pl');await p.waitForTimeout(800);
await p.evaluate(async()=>{
 const D=await (await fetch('data.json')).json(),M=D.rounds[D.current],sur=n=>n==='Man Lok Leung'?'Leung':n.replace(/^\S+ /,'');
 const RN={3:'last 32',4:'last 16',5:'quarter-finals',6:'semi-finals',7:'final'}[D.current];
 const Z=Math.min(900,680+(8-Math.ceil(M.length/2))*37),lic={};D.credits.forEach(c=>(lic[c.lic]??=new Set()).add(c.by));
 document.querySelectorAll('#board .rim').forEach(e=>{e.setAttribute('stroke','#e9d9b0');e.setAttribute('stroke-width',2.5)});
 const svg=document.getElementById('board').outerHTML,css=[...document.querySelectorAll('style')].map(s=>s.outerHTML).join('');
 const row=m=>{const f=m.prob1>=.5,w=f?m.p1:m.p2,l=f?m.p2:m.p1,q=Math.max(m.prob1,1-m.prob1);const d=m.when&&new Date(m.when).toLocaleString("en-GB",{timeZone:"Europe/London",weekday:"short",hour:"2-digit",minute:"2-digit"}).replace(",","");return`<div class="k"><b>${sur(w)}</b><span>${m.market1!=null?"v":"to beat"} ${sur(l)}</span><i>${d?(m.pre==="from "?d.split(" ")[0]+(+d.split(" ")[1].slice(0,2)>17?" evening":" afternoon"):d.replace(" "," "+(m.pre||""))):""}</i><em>${Math.round(q*100)}%</em>${m.market1!=null?`<em class="b">${Math.round((f?m.market1:1-m.market1)*100)}%</em>`:""}</div>`};
 document.body.innerHTML=css+`<style>body{width:1080px;height:1350px;background:#0d4a2f;color:#f8f0db;overflow:hidden}#S{padding:44px 56px 30px;height:1350px;display:flex;flex-direction:column}
 #S h1{font:800 66px/1 "Barlow Condensed";margin:0;color:#f8f0db}#S .s{font:500 25px/1.35 Barlow;margin:12px 0 0;max-width:none;color:#f8f0db}
 #S #board{width:${Z}px;height:${Z}px;margin:30px auto 24px;flex:none}#S #board .nm{display:block}.g{display:grid;grid-template-columns:1fr 1fr;grid-auto-flow:column;grid-template-rows:repeat(${Math.ceil(M.length/2)},auto);gap:0 52px}
 .k{display:flex;gap:9px;align-items:baseline;font:500 22px/1.62 Barlow;border-bottom:1px solid #ffffff26}.k b{font:700 26px "Barlow Condensed"}.k span{opacity:.8;white-space:nowrap}.k em{font:700 26px "Barlow Condensed";width:56px;text-align:right}.k i{font:500 17px Barlow;opacity:.75;margin-left:auto;white-space:nowrap}
 .k em,.k b{flex:none}.k em.b{opacity:.7;width:62px}.hh{display:flex;justify-content:flex-end;font:600 16px Barlow;opacity:.85}.hh span{width:56px;text-align:right}.hh span+span{width:71px}
 .c{font:400 12.5px/1.35 Barlow;opacity:.75;margin:auto 0 0;max-width:none}</style><div id="S"><h1>World Darts Championship: my model's ${RN} pick${M.length>1?'s':''}</h1><p class="s">The wider a player's slice, the better their chance. All times UK. ${M.some(m=>m.market1!=null)?"Bookies' margin removed.":""}</p>${svg}${M.some(m=>m.market1!=null)?`<div style="display:grid;grid-template-columns:1fr 1fr;gap:0 52px">${`<div class="hh"><span>Model</span><span>Bookies</span></div>`.repeat(M.length>1?2:1)}</div>`:""}<div class="g">${[...M].sort((a,b)=>(a.when||"").localeCompare(b.when||"")).map(row).join('')}</div><p class="c">Photos from Wikimedia Commons, cropped: ${Object.entries(lic).map(([l,s])=>`${[...s].join(', ')} (${l})`).join('; ')}.</p></div>`});
await p.setViewportSize({width:1080,height:1350});await p.waitForTimeout(600);
console.log(await p.evaluate(()=>[document.querySelector('.c').getBoundingClientRect().bottom,document.querySelector('.g').getBoundingClientRect().bottom,document.querySelector('.c').getBoundingClientRect().top]));
await p.screenshot({path:out});await b.close()})()
