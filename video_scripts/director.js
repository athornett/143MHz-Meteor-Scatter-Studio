// Video director for the 3D meteor model: VID.render(t) puts the page in the state for time t (seconds) and draws it.
(function(){
'use strict';
// ---- take over time: no animation loop, virtual clock, repeatable randomness ----
window.requestAnimationFrame=()=>0;
let VT=0;performance.now=()=>VT;
let seed=12345;Math.random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};

const TLs=TL.scenes;
const ease=x=>x<=0?0:x>=1?1:x*x*(3-2*x);
const lerp=(a,b,u)=>a+(b-a)*u;
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const fade=(u,a,b,c,d)=>u<a?0:u<b?(u-a)/(b-a):u<c?1:u<d?1-(u-c)/(d-c):0;

// ---- overlay ----
const vo=document.createElement('div');vo.id='vo';vo.innerHTML=`
 <div id="vTitle"><span></span></div>
 <div id="vHud"></div>
 <div id="vCard"><h3></h3><canvas id="vChart" width="1500" height="640"></canvas><div class="foot"></div></div>
 <div id="vStat"></div>
 <div id="vBig"></div>
 <div id="vCap"><span></span></div>
 <div id="vBrand">Lichfield Radio Observatory · GRAVES 143.050 MHz meteor scatter</div>
 <div id="vBlack"></div>`;
document.body.appendChild(vo);
const q=s=>vo.querySelector(s);
const cv=q('#vChart'),cx=cv.getContext('2d');
function show(el,a){el.style.opacity=a;el.style.visibility=a>0.001?'visible':'hidden'}

// ---- camera helpers (spherical around a target) ----
function camAt(tg,dist,az,el){const a=az*D2R,e=el*D2R;
  camera.position.set(tg[0]+dist*Math.cos(e)*Math.sin(a),tg[1]+dist*Math.sin(e),tg[2]+dist*Math.cos(e)*Math.cos(a));
  controls.target.set(tg[0],tg[1],tg[2]);camera.lookAt(controls.target)}
function camPath(keys,u){ // keys: [{u,tg,d,az,el}]
  let i=0;while(i<keys.length-2&&u>keys[i+1].u)i++;const A=keys[i],B=keys[i+1]||A;const w=B===A?0:ease((u-A.u)/(B.u-A.u));
  camAt([0,1,2].map(k=>lerp(A.tg[k],B.tg[k],w)),lerp(A.d,B.d,w),lerp(A.az,B.az,w),lerp(A.el,B.el,w))}
const V3=v=>[v.x,v.y,v.z];

// ---- data for charts ----
const okH=h=>h>=0&&h<NH&&count[h]>=0&&!rfi[h];
const peakIdx=(code,year)=>{const p=D.peaks.find(p=>p.code===code&&p.year===year);return p?p.hour:null};
const dayStart=h=>h-((H0+h)%24);
const fmtN=x=>Number(x).toLocaleString('en-GB');
const COL={obs:'#ff5b3a',phys:'#c9d3e6',nn:'#7fc4ff',grid:'#26314d',mute:'#9fb0c8',ink:'#eef2f8',acc2:'#ffd000'};

function axes(x0,y0,w,h,ymax,yl,ticks){cx.strokeStyle=COL.grid;cx.lineWidth=1.5;cx.fillStyle=COL.mute;cx.font='22px Inter,Segoe UI,sans-serif';cx.textAlign='right';cx.textBaseline='middle';
  for(const t of ticks){const y=y0+h-t/ymax*h;cx.beginPath();cx.moveTo(x0,y);cx.lineTo(x0+w,y);cx.stroke();cx.fillText(String(t),x0-10,y)}
  if(yl){cx.save();cx.translate(x0-62,y0+h/2);cx.rotate(-Math.PI/2);cx.textAlign='center';cx.fillText(yl,0,0);cx.restore()}}
function legend(items,x,y){cx.font='24px Inter,Segoe UI,sans-serif';cx.textBaseline='middle';cx.textAlign='left';
  for(const [c,t,kind] of items){cx.fillStyle=c;cx.strokeStyle=c;if(kind==='line'){cx.lineWidth=4;cx.beginPath();cx.moveTo(x,y);cx.lineTo(x+34,y);cx.stroke()}else cx.fillRect(x+6,y-10,22,20);
    cx.fillStyle=COL.ink;cx.fillText(t,x+46,y);x+=cx.measureText(t).width+90}}

// diurnal profile
const diur=(()=>{const s=new Float64Array(24),n=new Float64Array(24);for(let h=0;h<NH;h++)if(okH(h)){const k=(H0+h)%24;s[k]+=count[h];n[k]++}return [...s].map((v,k)=>v/n[k])})();
function chartDiurnal(prog,hl){cx.clearRect(0,0,cv.width,cv.height);const x0=110,y0=30,w=1360,h=540,ym=3.5;axes(x0,y0,w,h,ym,'Mean echoes per hour',[0,1,2,3]);
  const bw=w/24;for(let k=0;k<24;k++){const a=clamp(prog*24-k,0,1);const v=diur[k]*a;const hot=hl&&(k>=3&&k<=4),cold=hl&&(k>=16&&k<=18);
    cx.fillStyle=hot?COL.acc2:cold?COL.nn:COL.obs;cx.globalAlpha=hl&&!hot&&!cold?0.55:1;cx.fillRect(x0+k*bw+5,y0+h-v/ym*h,bw-10,v/ym*h);cx.globalAlpha=1;
    cx.fillStyle=COL.mute;cx.textAlign='center';cx.textBaseline='top';cx.font='22px Inter,Segoe UI,sans-serif';if(k%3===0)cx.fillText(String(k).padStart(2,'0')+'h',x0+k*bw+bw/2,y0+h+12)}
  if(hl){cx.font='bold 30px Inter,Segoe UI,sans-serif';cx.textAlign='center';cx.fillStyle=COL.acc2;cx.fillText('dawn peak 3.3 / h',x0+4*bw,y0+h-3.3/ym*h-44);cx.fillStyle=COL.nn;cx.fillText('late-afternoon low 0.8 / h',x0+17.5*bw,y0+h-0.92/ym*h-44)}}

// Geminids: three panels of hourly counts, observed bars, physics and network lines
const GEMW=[2024,2025,2026].map(y=>{const pk=peakIdx('GEM',y);return [y,pk-30,pk+10]});
function chartGem(prog){cx.clearRect(0,0,cv.width,cv.height);const ym=50,y0=50,h=420,pw=430,gap=40,x00=110;
  GEMW.forEach(([yr,a,b],i)=>{const x0=x00+i*(pw+gap);if(i===0)axes(x0,y0,pw,h,ym,'Echoes per hour',[0,10,20,30,40,50]);else{cx.strokeStyle=COL.grid;for(const t of [0,10,20,30,40,50]){const y=y0+h-t/ym*h;cx.beginPath();cx.moveTo(x0,y);cx.lineTo(x0+pw,y);cx.stroke()}}
    const n=40,bw=pw/n,a0=a;let so=0,sp=0,sn=0;const vis=clamp(prog*3-i,0,1);
    for(let k=0;k<n;k++){const hh=a0+k;if(hh<0||hh>=NH)continue;if(okH(hh)&&hh>=a){so+=count[hh];sp+=phys[hh];sn+=nn[hh]}
      if(k/n>vis)continue;if(count[hh]>=0){cx.fillStyle=COL.obs;cx.globalAlpha=hh>=a?1:0.45;cx.fillRect(x0+k*bw+1,y0+h-count[hh]/ym*h,bw-2,count[hh]/ym*h);cx.globalAlpha=1}}
    [[phys,COL.phys],[nn,COL.nn]].forEach(([arr,c])=>{cx.strokeStyle=c;cx.lineWidth=3.5;cx.beginPath();let st=false;for(let k=0;k<n;k++){if(k/n>vis)break;const hh=a0+k;if(hh<0||hh>=NH||count[hh]<0){st=false;continue}const x=x0+k*bw+bw/2,y=y0+h-arr[hh]/ym*h;st?cx.lineTo(x,y):cx.moveTo(x,y);st=true}cx.stroke()});
    cx.fillStyle=COL.ink;cx.font='bold 30px Inter,Segoe UI,sans-serif';cx.textAlign='center';cx.textBaseline='top';cx.fillText('Geminids '+yr,x0+pw/2,y0+h+14);
    if(vis>=1){cx.font='26px Inter,Segoe UI,sans-serif';cx.fillStyle=COL.obs;cx.fillText(fmtN(so)+' logged',x0+pw/2,y0+h+56);cx.fillStyle=COL.phys;cx.fillText(Math.round(sp)+' expected · ×'+(so/sp).toFixed(1),x0+pw/2,y0+h+92)}});
  legend([[COL.obs,'Logged','box'],[COL.phys,'Physics model','line'],[COL.nn,'Neural network','line']],x00+20,14)}

// daily totals over the held-out months
const testStart=Math.floor(0.8*NH);
const dailyTest=(()=>{const out=[];for(let d=dayStart(testStart)+24;d+24<=NH;d+=24){let o=0,p=0,q2=0,n=0;for(let h=d;h<d+24;h++)if(okH(h)){o+=count[h];p+=phys[h];q2+=nn[h];n++}if(n>=18)out.push([d,o,p,q2])}return out})();
function chartDaily(prog){cx.clearRect(0,0,cv.width,cv.height);const x0=110,y0=60,w=1360,h=520;const ym=Math.ceil(Math.max(...dailyTest.map(r=>Math.max(r[1],r[2],r[3])))/50)*50;
  axes(x0,y0,w,h,ym,'Echoes per day',[0,50,100,150,200,250,300,350,400,450,500].filter(t=>t<=ym));const N=dailyTest.length,lim=Math.floor(prog*N);
  cx.fillStyle=COL.obs;for(let i=0;i<lim;i++){const r=dailyTest[i];cx.beginPath();cx.arc(x0+i/(N-1)*w,y0+h-r[1]/ym*h,4.5,0,7);cx.fill()}
  [[2,COL.phys],[3,COL.nn]].forEach(([k,c])=>{cx.strokeStyle=c;cx.lineWidth=3;cx.beginPath();for(let i=0;i<lim;i++){const r=dailyTest[i];const x=x0+i/(N-1)*w,y=y0+h-r[k]/ym*h;i?cx.lineTo(x,y):cx.moveTo(x,y)}cx.stroke()});
  cx.fillStyle=COL.mute;cx.font='22px Inter,Segoe UI,sans-serif';cx.textAlign='center';cx.textBaseline='top';
  for(let i=0;i<N;i++){const dt=hourDate(H0+dailyTest[i][0]);if(dt.getUTCDate()===1)cx.fillText(dt.toLocaleString('en-GB',{month:'short',year:'numeric',timeZone:'UTC'}),x0+i/(N-1)*w,y0+h+12)}
  legend([[COL.obs,'Logged (each dot a day)','box'],[COL.phys,'Physics model','line'],[COL.nn,'Neural network','line']],x0+20,22);
  cx.font='bold 28px Inter,Segoe UI,sans-serif';cx.textAlign='left';cx.textBaseline='middle';cx.fillStyle=COL.ink;cx.fillText('Correlation',x0+40,y0+40);cx.font='26px Inter,Segoe UI,sans-serif';cx.fillStyle=COL.phys;cx.fillText('Physics:  daily 0.82 · hourly 0.58',x0+40,y0+80);cx.fillStyle=COL.nn;cx.fillText('Network:  daily 0.72 · hourly 0.60',x0+40,y0+116)}

// clock check: deviance against time shift, summer and winter fitted separately (V1.0 read as UTC; V1.1 converted)
const CK=[{t:'Read as UTC (V1.0)',sh:[-1.5,-1,-0.5,0,0.5],s:[18236,18268,18422,18714,19090],w:[18283,18273,18244,18268,18325],note:'summer best an hour earlier'},
          {t:'Converted from UK time to UTC',sh:[-1,-0.5,0,0.5,1],s:[18404,18240,18271,18425,18715],w:[18275,18247,18271,18324,18410],note:'the seasons agree'}];
function chartClock(p1,p2){cx.clearRect(0,0,cv.width,cv.height);const y0=110,h=400,pw=600,ym=900;
  CK.forEach((c,j)=>{const x0=150+j*(pw+120),prog=j?p2:p1;
    if(j===0)axes(x0,y0,pw,h,ym,'Worse fit (deviance above best)',[0,200,400,600,800]);else{cx.strokeStyle=COL.grid;cx.lineWidth=1.5;for(const t of [0,200,400,600,800]){const y=y0+h-t/ym*h;cx.beginPath();cx.moveTo(x0,y);cx.lineTo(x0+pw,y);cx.stroke()}}
    const X=s=>x0+(s+1.6)/2.7*pw;cx.globalAlpha=prog>0?1:0.25;
    cx.fillStyle=COL.ink;cx.font='bold 30px Inter,Segoe UI,sans-serif';cx.textAlign='center';cx.textBaseline='top';cx.fillText(c.t,x0+pw/2,y0-50);
    cx.fillStyle=COL.mute;cx.font='22px Inter,Segoe UI,sans-serif';[-1.5,-1,-0.5,0,0.5,1].forEach(s=>cx.fillText((s>0?'+':'')+s+' h',X(s),y0+h+12));cx.fillText('time shift',x0+pw/2,y0+h+44);
    cx.strokeStyle='#ffffff55';cx.setLineDash([8,8]);cx.lineWidth=2;cx.beginPath();cx.moveTo(X(0),y0);cx.lineTo(X(0),y0+h);cx.stroke();cx.setLineDash([]);
    [[c.s,COL.acc2],[c.w,COL.nn]].forEach(([arr,col],k)=>{const mn=Math.min(...arr);const vis=clamp(prog*2-k,0,1);if(vis<=0)return;cx.strokeStyle=col;cx.fillStyle=col;cx.lineWidth=5;cx.beginPath();
      arr.forEach((v,i)=>{if(i/(arr.length-1)>vis)return;const x=X(c.sh[i]),y=y0+h-(v-mn)/ym*h;i?cx.lineTo(x,y):cx.moveTo(x,y)});cx.stroke();
      arr.forEach((v,i)=>{if(i/(arr.length-1)>vis)return;const x=X(c.sh[i]),y=y0+h-(v-mn)/ym*h;cx.beginPath();cx.arc(x,y,v===mn?13:8,0,7);cx.fill()})});
    if(prog>=1){cx.fillStyle=j?'#7ee2a8':COL.obs;cx.font='bold 28px Inter,Segoe UI,sans-serif';cx.textBaseline='top';cx.fillText(c.note,x0+pw/2,y0+h+82)}
    cx.globalAlpha=1});
  legend([[COL.acc2,'Summer (Apr–Sep)','line'],[COL.nn,'Winter (Oct–Mar)','line']],150,16)}

// meteor rates over time: daily rate, sporadic background, peaks labelled with their shower
const RR=D.rates,RN=RR.rate.length;
const rDate=i=>new Date((RR.d0+i)*86400e3+EPOCH);
function chartRates(prog,mode2){cx.clearRect(0,0,cv.width,cv.height);const x0=110,y0=70,w=1360,h=480,ym=30;
  axes(x0,y0,w,h,ym,'Echoes per hour',[0,5,10,15,20,25,30]);const X=i=>x0+i/(RN-1)*w,Y=v=>y0+h-Math.min(v,ym)/ym*h,lim=prog*RN;
  cx.fillStyle=COL.mute;cx.font='22px Inter,Segoe UI,sans-serif';cx.textAlign='center';cx.textBaseline='top';
  for(let i=0;i<RN;i++){const dt=rDate(i);if(dt.getUTCDate()===1&&dt.getUTCMonth()%3===0)cx.fillText(dt.toLocaleString('en-GB',{month:'short',year:'numeric',timeZone:'UTC'}),X(i),y0+h+12)}
  cx.strokeStyle=COL.nn;cx.lineWidth=4;cx.beginPath();let pen=false;for(let i=0;i<lim;i++){const b=RR.bg[i];if(b===null){pen=false;continue}pen?cx.lineTo(X(i),Y(b)):cx.moveTo(X(i),Y(b));pen=true}cx.stroke();
  for(let i=0;i<lim;i++){const v=RR.rate[i];if(v===null)continue;const f=RR.bg[i]?v/RR.bg[i]:1,c=heat(Math.min(1,0.3+Math.max(0,f-1)/3));
    cx.fillStyle=`rgb(${c.map(x=>Math.round(x*255)).join(',')})`;cx.beginPath();cx.arc(X(i),Y(v),f>1.5?6:3.5,0,7);cx.fill()}
  cx.textAlign='center';cx.textBaseline='alphabetic';let lastX=-99,lift=0;
  RR.events.forEach(e=>{if(e.day>lim)return;const x=X(e.day),y=Y(e.rate);lift=x-lastX<62?lift+1:0;lastX=x;const ty=Math.max(y0-14,y-16-lift*26);
    const id=!!e.code,on=mode2==='unk'?!id:mode2==='id'?id:true;cx.globalAlpha=on?1:0.25;
    cx.strokeStyle=id?'#ffd9a8':'#c8d2e6';cx.lineWidth=1.5;cx.beginPath();cx.moveTo(x,y-6);cx.lineTo(x,ty+3);cx.stroke();
    cx.fillStyle=id?'#ffd9a8':'#e6ecf7';cx.font=(id?'bold ':'')+'22px Inter,Segoe UI,sans-serif';cx.fillText(id?e.code+(e.match==='possible'?'?':''):'?',x,ty);cx.globalAlpha=1});
  legend([[COL.obs,'Daily rate','box'],[COL.nn,'Sporadic background','line'],['#ffd9a8','Shower matched by date','box']],x0+20,22)}

// ---- HUD for the map scenes ----
function hud(){const hh=H0+cur,o=count[cur];const tot=groupResp.reduce((a,b)=>a+b,0)||1;
  const top=[...groupResp.keys()].sort((a,b)=>groupResp[b]-groupResp[a]).slice(0,3);
  q('#vHud').innerHTML=`<div class="t">${hourStr(hh).slice(0,10)}<b>${hourStr(hh).slice(11)}</b><i>UTC</i></div>
   <div class="r"><span>Logged</span><b class="o">${o<0?'off':o}</b></div><div class="r"><span>Physics</span><b class="p">${phys[cur].toFixed(1)}</b></div><div class="r"><span>Network</span><b class="n">${nn[cur].toFixed(1)}</b></div>
   <div class="s">${top.map(g=>`<span>${esc(M.group_names[g])} <b>${Math.round(100*groupResp[g]/tot)}%</b></span>`).join('')}</div>`}

// ---- scene definitions ----
const GT=V3(local(G.tx_lat,G.tx_lon,0)),RT=V3(local(G.rx_lat,G.rx_lon,0)),MID=V3(local(midLat,midLon,0));
const BAND=V3(local(46.6,4.5,G.h_km));
const gem26=peakIdx('GEM',2026)??NH-1;
let lastSpawn=-1e9,hourSet=-1;
function holdHour(h,t,every){if(h!==hourSet){setHour(h,true);hourSet=h;lastSpawn=t}else if(t-lastSpawn>every){setHour(h,true);lastSpawn=t}}
function setSel(id,v){const e=$(id);if(e.value!==String(v)){e.value=String(v);return true}return false}
function card(title,foot){q('#vCard h3').textContent=title;q('#vCard .foot').innerHTML=foot||''}
function stat(html){q('#vStat').innerHTML=html}
const S={
 title:{enter(){setMode('geo');hourSet=-1},
  update(u,T,t){holdHour(gem26,t,2.2);camPath([{u:0,tg:[0,0.8,0],d:24,az:-40,el:55},{u:T,tg:[0,0.8,0],d:15,az:12,el:35}],u);
   q('#vBig').innerHTML='<h1>Meteor echoes from the GRAVES radar</h1><p>Lichfield Radio Observatory · 143.050 MHz Moxon · August 2024 – December 2026</p>';
   show(q('#vBig'),fade(u,0.6,2,T-3,T-1.5));show(q('#vHud'),0)}},
 geometry:{enter(){setMode('geo');hourSet=-1},
  update(u,T,t,L){holdHour(gem26,t,2.2);const a=L[1].t0-L[0].t0,b=L[2].t0-L[0].t0;
   camPath([{u:0,tg:[0,0.8,0],d:15,az:12,el:35},{u:a-1.5,tg:[GT[0]*0.6,0.5,GT[2]*0.6],d:9,az:35,el:30},{u:a+1,tg:[GT[0]*0.6,0.5,GT[2]*0.6],d:9,az:40,el:28},
    {u:b-1.5,tg:[MID[0],1.2,MID[2]],d:13,az:95,el:8},{u:b+1,tg:[MID[0],1.2,MID[2]],d:13,az:100,el:9},{u:T,tg:[BAND[0],BAND[1],BAND[2]],d:15,az:20,el:62}],u);
   const s=u<a?0:u<b?1:2;
   stat(['<b>GRAVES</b><span>Space-surveillance radar near Dijon</span><span>143.050 MHz, transmitting continuously</span><span>Beams sweep the southern sky</span>',
     '<b>Forward scatter</b><span>Meteor trails ionise at about 100 km</span><span>Height shown ×3</span><span>GRAVES → trail → Lichfield, about 800 km</span>',
     '<b>The specular band</b><span>A trail reflects only at the right angle</span><span>6,825 sky cells × 56 radiant points</span><span>Every hour of two years, in C++</span>'][s]);
   show(q('#vStat'),fade(u-[0,a,b][s],0.3,1,(s<2?[a,b-a][s]:T-b)-1,(s<2?[a,b-a][s]:T-b)-0.2));show(q('#vHud'),0)}},
 day:{enter(){setMode('geo');this.h0=dayStart(gem26)-24},
  update(u,T,t){const h=this.h0+Math.min(23,Math.floor(u/T*24));holdHour(h,t,0.9);camPath([{u:0,tg:[BAND[0]*0.5,0.8,BAND[2]*0.5],d:15,az:20,el:50},{u:T,tg:[0,0.8,0],d:14.5,az:-25,el:42}],u);hud();show(q('#vHud'),1)}},
 cloud:{enter(){setMode('cloud');$('hideRfi').checked=false;buildCloud();this.hid=false},
  update(u,T,t,L){const b=T*0.5;camPath([{u:0,tg:[2.2,1,0],d:16,az:-20,el:32},{u:T,tg:[2.2,1,0],d:14,az:12,el:26}],u);
   if(!this.hid&&u>b+3.5){$('hideRfi').checked=true;buildCloud();this.hid=true}
   stat(u<b?'<b>40,079 echoes</b><span>12 Aug 2024 – 14 Dec 2026</span><span>Receiver on 17,657 of 20,489 hours</span><span>Along: date · across: hour · up: duration</span>'
           :'<b>Interference removed</b><span>18 hours of bursts</span><span>2,963 false echoes</span><span>'+(this.hid?'now hidden':'shown in the cloud: watch them go')+'</span>');
   show(q('#vStat'),fade(u,0.5,1.3,T-1.2,T-0.3));show(q('#vHud'),0)}},
 dawn:{enter(){setSel('surf','obs');setSel('smooth','3');setMode('land');buildLand()},
  update(u,T,t,L){const a=1.4;camPath([{u:0,tg:[0,0.5,0],d:15,az:-15,el:42},{u:a,tg:[0,0.8,0],d:15,az:-55,el:24},{u:T,tg:[0,0.8,0],d:15.5,az:-80,el:16}],u);
   card('Mean echoes per hour of the day (UTC)','Interference hours removed · 17,639 hours');chartDiurnal(clamp((u-a+0.5)/2.5,0,1),u>a+2.6);show(q('#vCard'),fade(u,a-0.6,a+0.2,T-0.8,T-0.1));show(q('#vHud'),0)}},
 showers:{enter(){setSel('surf','obs');setSel('smooth','1');setMode('land');buildLand()},
  update(u,T){camPath([{u:0,tg:[-4,0.6,0],d:12,az:-28,el:38},{u:T,tg:[3,0.6,0],d:12,az:-8,el:34}],u);
   stat('<b>Shower peaks (echoes per hour)</b><span>Perseids, Aug 2024: <b>56</b></span><span>Quadrantids, Jan 2025: <b>47</b></span><span>Geminids, Dec 2026: <b>49</b></span><span>Background: about 2 an hour</span>');
   show(q('#vStat'),fade(u,0.8,1.6,T-1,T-0.2));show(q('#vCard'),0)}},
 rates:{enter(){setSel('surf','obs');setSel('smooth','1');setMode('land');buildLand()},
  update(u,T,t,L){const a=L[1].t0,b=L[3].t0;camPath([{u:0,tg:[-4,0.6,0],d:12,az:-28,el:38},{u:T,tg:[3,0.6,0],d:12,az:-8,el:34}],u);
   card('Daily meteor rate at Lichfield, with the shower matched to each peak',u<b?'QUA Quadrantids · PER Perseids · GEM Geminids · URS Ursids · ORI Orionids · DSX Sextantids · ? possible':'? : 9 peaks with no shower on that date');
   chartRates(clamp((u-0.6)/(a-0.4),0,1),u<a?'all':u<b?'id':'unk');show(q('#vCard'),fade(u,0.1,0.7,T-0.8,T-0.1));show(q('#vStat'),0)}},
 yearly:{enter(){setMode('years')},
  update(u,T,t,L){const a=L[1].t0;
   camPath([{u:0,tg:[0.6,0.9,0],d:16,az:-12,el:34},{u:a-1.5,tg:[0.6,0.9,0],d:14.5,az:8,el:28},{u:a+1.5,tg:[6.2,1.6,2.2],d:7.5,az:-28,el:20},{u:T,tg:[6.4,1.6,2.2],d:7,az:-12,el:22}],u);
   stat(u<a?'<b>Showers seen by radio</b><span>Quadrantids · Jan 2025, Jan 2026</span><span>Perseids · Aug 2024, Aug 2026</span><span>Geminids · Dec 2024, 2025, 2026</span><span>Daytime: June 2025 · Sextantids Sep 2024, 2025</span>'
     :'<b>14 Dec 2026 · Geminids</b><span><b>28</b> echoes an hour, all day</span><span><b>8×</b> the sporadic background</span><span>the busiest day in the logs</span>');
   show(q('#vStat'),fade(u-(u<a?0:a),0.6,1.3,(u<a?a:T-a)-0.9,(u<a?a:T-a)-0.2));show(q('#vCard'),0)}},
 geminids:{enter(){setMode('land')},
  update(u,T){camPath([{u:0,tg:[3,0.6,0],d:12,az:-8,el:34},{u:T,tg:[6,0.6,0],d:10,az:5,el:36}],u);
   card('Hourly echoes around the Geminid peaks','From 30 hours before to 10 hours after each peak hour; the 2026 logs end 7 hours after it');chartGem(clamp((u-0.8)/6,0,1));show(q('#vCard'),fade(u,0.3,1,T-0.8,T-0.1));show(q('#vStat'),0)}},
 noise:{enter(){setMode('rel');$('relSel').value='geo';buildRel()},
  update(u,T){camPath([{u:0,tg:[0,1.2,0],d:16,az:30,el:34},{u:T,tg:[0,1.2,0],d:14,az:70,el:26}],u);
   stat('<b>−16% echoes</b><span>for every dB of extra receiver noise</span><span>Bars: mean echoes per hour</span><span>Along: apex geometry · across: noise</span>');show(q('#vStat'),fade(u,0.8,1.6,T-1,T-0.2));show(q('#vCard'),0)}},
 models:{enter(){setSel('smooth','3');setSel('surf','phys');setMode('land');buildLand();this.k='phys'},
  update(u,T,t,L){const a=L[1].t0-L[0].t0;const want=u<a*0.5?'phys':'nn';if(want!==this.k){this.k=want;$('surf').value=want;buildLand()}
   camPath([{u:0,tg:[0,0.5,0],d:15,az:-15,el:42},{u:a,tg:[0,0.5,0],d:15,az:10,el:40},{u:T,tg:[0,0.5,0],d:15,az:20,el:40}],u);
   stat(u<a?(this.k==='phys'?'<b>Physics model</b><span>Sources × geometry × receiver noise</span><span>Two years, hour by hour</span>':'<b>Neural network</b><span>An ensemble of five small networks</span><span>Trained on top of the physics</span>')
     :'<b>Held-out: 26 Jun – 14 Dec 2026</b><span>Daily r: physics <b>0.82</b> · network <b>0.72</b></span><span>Hourly r: physics <b>0.58</b> · network <b>0.60</b></span>');
   show(q('#vStat'),fade(u,0.4,1,a-0.8,a-0.1));card('Daily echoes over the six months the models never saw','Days with the receiver on for at least 18 hours');chartDaily(clamp((u-a+0.3)/5,0,1));show(q('#vCard'),fade(u,a-0.6,a+0.2,T-0.8,T-0.1))}},
 clock:{enter(){setMode('cloud')},
  update(u,T,t,L){camPath([{u:0,tg:[2.2,1,0],d:14,az:12,el:26},{u:T,tg:[2.2,1,0],d:13,az:35,el:30}],u);
   card('Which clock were the logs on?','How well the physics fits with the times shifted, summer and winter fitted separately; the big dot is the best fit');chartClock(clamp((u-0.8)/3,0,1),clamp((u-T*0.42)/3,0,1));show(q('#vCard'),fade(u,0.3,1,T-0.8,T-0.1));show(q('#vStat'),0)}},
 close:{enter(){setMode('geo');hourSet=-1},
  update(u,T,t){holdHour(gem26,t,2.2);camPath([{u:0,tg:[0,0.8,0],d:15,az:-20,el:40},{u:T,tg:[0,0.8,0],d:20,az:20,el:50}],u);
   q('#vBig').innerHTML='<h1>143MHz Meteor Scatter Studio</h1><p>github.com/athornett/143MHz-Meteor-Scatter-Studio</p><p class="s">Andrew Thornett · Lichfield Radio Observatory · built with the help of Claude (Anthropic)</p><p class="s">GNU Radio GRC · small-blocks GRC · Standalone · C++ core · offline installer</p>';
   show(q('#vBig'),fade(u,0.8,2,99,100));show(q('#vHud'),0);show(q('#vStat'),0)}}
};

let curScene=null;cursor.visible=false;cursor2.visible=false;
function render(t){VT=t*1000;
  const sc=TLs.find(s=>t>=s.t0&&t<s.t1)||TLs[TLs.length-1];
  if(sc!==curScene){['#vCard','#vStat','#vBig'].forEach(s=>show(q(s),0));if(curScene&&curScene.id!=='title')show(q('#vBig'),0);curScene=sc;S[sc.id].enter();}
  const u=t-sc.t0,T=sc.t1-sc.t0,L=sc.lines.map(l=>({t0:l.t0-sc.t0,t1:l.t1-sc.t0}));
  S[sc.id].update(u,T,t,L);
  q('#vTitle span').textContent=sc.title;show(q('#vTitle'),sc.title?fade(u,0.2,0.8,T-0.6,T-0.05):0);
  const ln=sc.lines.find(l=>t>=l.t0-0.2&&t<=l.t1+0.5);q('#vCap span').textContent=ln?ln.text:'';q('#vCap span').style.color=ln&&ln.who==='George'?'#bfe1ff':ln&&ln.who==='Hazel'?'#fff1e0':'';show(q('#vCap'),ln?1:0);
  show(q('#vBlack'),t<1?1-t:t>TL.total-1.5?(t-(TL.total-1.5))/1.5:0);
  if(mode==='geo')fadeEchoes(VT);
  renderer.render(mode==='years'?yearsS:scenes[mode],camera);
  allLab().forEach(l=>l.el.style.display='none');if(+q('#vCard').style.opacity<0.3)project(labsFor(mode));
  return sc.id}
window.VID={render,ready:true,gl:()=>{const g=renderer.getContext(),d=g.getExtension("WEBGL_debug_renderer_info");return d?g.getParameter(d.UNMASKED_RENDERER_WEBGL):"?"}};
})();
