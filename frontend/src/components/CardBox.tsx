// @ts-nocheck -- a near line-for-line port of the socurious-box.html reference script, kept untyped so it stays
// easy to diff against the original
// a box of question cards drawn in one svg: the closed box turns upright, the cover slides aside, the cards come out
// of the tray and settle into a messy pile, the box leaves and the stamped wordmark is left behind.
// click the box to open it; cards: click or drag to go through, or the arrow keys; escape puts them back
// changes from the reference: real questions come in as a prop, the wordmark uses Fraunces (the site's wordmark font),
// onOpenChange reports when the box is open so the page can show its controls, the closed box starts in the middle of
// the page and slides left onto the deck's spot before turning, the cover comes off to the left, there's no title
// sync (the page wordmark fades in at the end), and an optional `side` panel sits just right of the wordmark
import { useEffect, useRef, type MutableRefObject, type ReactNode } from 'react'

const CSS = `
.cardbox{position:relative;display:grid;grid-template-rows:minmax(0,1fr) auto;height:100%;color:#6f6a70;font:16px/1.4 Cantarell,system-ui,sans-serif}
.cardbox .view{position:relative}
.cardbox svg{position:absolute;inset:0;width:100%;height:100%;display:block;overflow:visible;pointer-events:none;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.cardbox .q{font-family:Cantarell,sans-serif;font-weight:500;fill:#27272a;text-anchor:middle}
.cardbox .w{font-family:'Fraunces',serif;letter-spacing:-0.025em;text-anchor:middle}
.cardbox svg g{pointer-events:auto}.cardbox .tap{cursor:pointer}.cardbox .top{cursor:grab}.cardbox .top.held{cursor:grabbing}
.cardbox footer{padding:0 16px 44px;display:grid;gap:2px;justify-items:center;text-align:center}
.cardbox footer p{margin:0}
.cardbox nav{display:flex;gap:24px}
.cardbox footer button{font:inherit;min-height:44px;padding:0;border:0;background:none;color:#6f6a70;cursor:pointer}
.cardbox footer button span{border-bottom:1px solid;padding-bottom:1px}
.cardbox footer .go{color:#4a181d;font-size:18px}
.cardbox footer button:focus-visible{outline:1px solid #4a181d;outline-offset:4px;border-radius:4px}
.cardbox footer button[hidden]{display:none}
.cardbox .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
`

type Props = {
  questions: string[]
  side?: ReactNode // shown just right of the wordmark, exactly as tall as the settled cards (top to bottom)
  beside?: ReactNode // shown right next to the cards, same height, reaching to the side panel's right edge
  onOpenChange?: (open: boolean) => void // true once the cards are out and settled, false as soon as they go back
  onOpeningChange?: (opening: boolean) => void // true the moment the box starts opening, false when it starts closing
  onDeckEnd?: () => void // every card has been gone through once (time for a new deck)
  closeRef?: MutableRefObject<(() => void) | null> // set to a function that puts the cards back (closes the box)
}

export default function CardBox({ questions, onOpenChange, onOpeningChange, onDeckEnd, closeRef, side, beside }: Props) {
  const root = useRef<HTMLDivElement>(null)
  const wasOpen = useRef(false)
  const report = useRef(onOpenChange)
  report.current = onOpenChange
  const reportOpening = useRef(onOpeningChange)
  reportOpening.current = onOpeningChange
  const reportEnd = useRef(onDeckEnd)
  reportEnd.current = onDeckEnd

  useEffect(() => {
    // a new deck (topics / shuffle) keeps the box open if it already was
    return mount(root.current, questions, wasOpen.current, open => {
      wasOpen.current = open
      report.current?.(open)
    }, opening => reportOpening.current?.(opening), () => reportEnd.current?.(), closeRef)
  }, [questions])

  return (
    <div ref={root} className="cardbox">
      <style>{CSS}</style>
      <div className="view">
        <svg role="group" aria-label="A closed box of question cards" />
        {side && <div data-id="side" style={{ position: 'absolute', display: 'flex', flexDirection: 'column' }}>{side}</div>}
        {beside && <div data-id="beside" style={{ position: 'absolute', pointerEvents: 'none' }}>{beside}</div>}
      </div>
      <footer>
        <p data-id="say" className="sr" aria-live="polite" aria-atomic="true"></p>
      </footer>
    </div>
  )
}

function mount(rootEl, QUESTIONS, startOpen, onOpen, onOpening, onDeckEnd, closeRef) {
// ---------- Edit these ----------
const TITLE='SoCurious';
const INK='#4a181d',LINE=.6;             // line colour and thickness (reference: 1.1)
const BOX={cover:'#4a181d',edge:'#3b1115',base:'#2e0c10',inside:'#1f0709',wall:'#642a30',lines:'#c79a9a',title:'#fbf3ee'};
// When each move starts and ends, in seconds
// the cards come out of the tray and fan up into a straight stack (out), the box (tray and cover) drops completely off
// the page (leave), and only then do the cards tilt into the messy pile (settle)
const T={slide:[.05,.75],turn:[.8,1.75],lift:[1.8,2.2],aside:[2.2,2.9],out:[2.85,3.5],leave:[3.5,4.3],settle:[4.45,5.15],end:5.15};
// --------------------------------

// box and cards drawn smaller than the reference (by height on big screens, a little by width on phones)
const SMALL=1.3;
const $=i=>rootEl.querySelector(`[data-id="${i}"]`),svg=rootEl.querySelector('svg'),N=QUESTIONS.length,W=200,H=280; // poker-card proportions (2.5 x 3.5); reference: 206 x 272
const calm=matchMedia('(prefers-reduced-motion:reduce)');
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v)),mix=(a,b,k)=>a+(b-a)*k;
const seg=(t,[a,b])=>{const k=clamp((t-a)/(b-a),0,1);return k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2};
const el=(n,a={},p)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',n);for(const k in a)e.setAttribute(k,a[k]);if(p)p.append(e);return e};
const fine={stroke:INK,'stroke-width':LINE,'stroke-linejoin':'round'};
const rect=(p,w,h,r,a)=>el('rect',{x:-w/2,y:-h/2,width:w,height:h,rx:r,...a},p);
svg.replaceChildren();
const stage=el('g',{},svg);
let seed=11;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const specks=(p,w,h,n,fill)=>{let d='';for(let i=0;i<n;i++){const r=.25+rnd()*.5;d+=`M${((rnd()-.5)*w).toFixed(1)} ${((rnd()-.5)*h).toFixed(1)}h${r.toFixed(2)}v${(r*.8).toFixed(2)}h-${r.toFixed(2)}z`}el('path',{d,fill},p)};

// A slab: flat face, plus the straight edge under it drawn as fine lines. That edge is the depth.
function slab(w,h,r,depth,rows,face,edge){
 const trim={...fine,stroke:BOX.lines};
 const g=el('g',{},stage),pts=[];
 for(const [cx,cy,a] of [[w/2-r,-h/2+r,-90],[w/2-r,h/2-r,0],[-w/2+r,h/2-r,90],[-w/2+r,-h/2+r,180]])for(let i=0;i<=8;i++){const k=(a+i*11.25)*Math.PI/180;pts.push([cx+Math.cos(k)*r,cy+Math.sin(k)*r])}
 const shade=el('path',{fill:INK,opacity:.12},g),edges=Array.from({length:rows},()=>el('path',{fill:edge,stroke:edge,'stroke-width':LINE,'stroke-linejoin':'round'},g)),top=el('g',{},g),skin=el('g',{},top);
 rect(skin,w,h,r,{...trim,fill:face});
 // outline of the face swept straight down by d
 const sweep=(q,d,from=0)=>{const all=q.flatMap(([x,y])=>[[x,y+from],[x,y+from+d]]).sort((a,b)=>a[0]-b[0]||a[1]-b[1]),half=l=>{const o=[];for(const p of l){while(o.length>1){const [a,b]=o.slice(-2);if((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])<=0)o.pop();else break}o.push(p)}return o.slice(0,-1)};
  return 'M'+half(all).concat(half(all.reverse())).map(p=>p[0].toFixed(2)+' '+p[1].toFixed(2)).join('L')+'Z'};
 return {g,top,skin,place(x,y,turn,drop){const k=turn*Math.PI/180,c=Math.cos(k),s=Math.sin(k),q=pts.map(([a,b])=>[x+a*c-b*s,y+a*s+b*c]);
  edges.forEach((e,i)=>e.setAttribute('d',sweep(q,depth*(rows-i)/rows)));shade.setAttribute('d',sweep(q,depth,drop));
  top.setAttribute('transform',`translate(${x} ${y}) rotate(${turn})`)}};
}

// a box that hugs the cards like a real card box (reference: tray +24, lid +36)
const tray=slab(W+16,H+16,8,30,1,BOX.base,BOX.base);
rect(tray.skin,W+8,H+8,4,{...fine,stroke:BOX.lines,fill:BOX.inside});
el('path',{d:`M${-W/2-3.5} ${-H/2-3.5}h${W+7}v12h-${W+7}z`,fill:BOX.wall},tray.skin);
const lid=slab(W+24,H+24,10,24,1,BOX.cover,BOX.edge);
rect(lid.skin,W+16,H+16,6,{...fine,stroke:BOX.lines,fill:'none'});
// cover decoration: two fine lines along each long edge (top and bottom while the closed box lies on its side)
for(const x of [W/2-4,W/2-10])for(const sx of [-1,1])el('path',{d:`M${sx*x} ${-H/2+2}V${H/2-2}`,...fine,stroke:BOX.lines,fill:'none'},lid.skin);
const ASIDE=(W+24)/2+(W+16)/2+14; // cover clear of the tray (reference: 250)
const word=el('text',{class:'w',transform:'rotate(90)','font-size':90},lid.top);word.textContent=TITLE;word.style.fill=BOX.title;
const print=el('g',{},stage),stamp=el('text',{class:'w',transform:'rotate(90)'},print);stamp.textContent=TITLE;stamp.style.fill=INK;
print.style.transition='opacity .5s ease';

const cards=QUESTIONS.map((q,i)=>{const g=el('g',{},stage);
 rect(g,W,H,9,{...fine,fill:'#fff'});rect(g,W-7,H-7,6,{...fine,fill:'none'});
 return {q,i,g,slot:i,dx:0,fly:0,tilt:i?(i%2?1:-1)*(1.6+rnd()*2.4):-2}});
let order=[...cards];
// the cover's title fits the cover; the page wordmark (stamp) runs the full height of the settled cards,
// top to bottom, like the tagline's block beside them
function fitText(w,len){let z=160;w.setAttribute('font-size',z);while(w.getComputedTextLength()>len&&z>10)w.setAttribute('font-size',--z);w.setAttribute('y',(z*.31).toFixed(1))}
function lettering(){fitText(word,H+12);fitText(stamp,H*1.1);specks(lid.top,60,H+16,420,BOX.cover);specks(print,80,H*1.1+8,520,'#fafafa');
 // question text: the site's card text (16px Cantarell, medium, relaxed line height), whatever the drawing scale;
 // long questions shrink until all their lines fit inside the card
 for(const c of cards){const m=el('text',{class:'q'},c.g);let fs=Math.min(16*unit,15),rows;
  const wrap=()=>{m.setAttribute('font-size',fs.toFixed(2));rows=[];let row='';for(const k of c.q.split(' ')){m.textContent=row?row+' '+k:k;if(row&&m.getComputedTextLength()>W-62){rows.push(row);row=k}else row=m.textContent}rows.push(row)};
  wrap();while(rows.length*fs*1.625>H-56&&fs>7){fs-=.5;wrap()}
  const lh=fs*1.625;m.textContent='';
  rows.forEach((r,i)=>{el('tspan',{x:0,y:fs/3+(i-(rows.length-1)/2)*lh},m).textContent=r})}}

let key='';
function stack(){const front=t<T.out[0],k=front+order.map(c=>c.i).join();if(k===key)return;key=k;
 stage.append(tray.g,print);if(!front)stage.append(lid.g);for(const c of [...order].reverse())stage.append(c.g);if(front)stage.append(lid.g)}

let t=startOpen?T.end:0,dir=0,deckX=-140,lidX=158,tall=460,unit=1,wide=1,exit=600;
// Pulled off the bottom of the page: starts slowly, then speeds up
const fall=late=>{const [a,b]=T.leave,k=clamp((t-a-late)/(b-a-.12),0,1);return exit*k*k*k};
function pose(){
 const slide=seg(t,T.slide),turn=seg(t,T.turn),lift=seg(t,T.lift),aside=seg(t,T.aside),out=seg(t,T.out),set=seg(t,T.settle);
 // closed box: middle of the page, slides left onto the deck's spot, then turns there
 const a=mix(-90,0,turn),up=lift*(1-set),dx=mix(0,deckX,slide);
 lid.place(dx-ASIDE*aside,mix(-14,-6,set)-26*up+fall(0),a,mix(22,10,set)+44*up);
 tray.place(dx,-2+fall(.12),a,12);
 print.setAttribute('transform',`translate(${lidX} 4)`);print.style.opacity=t>=T.end?'1':'0';
 // coming out, the cards rise and fan up into a straight stack; settling (after the box has gone), they tilt and
 // drop into the messy pile
 for(const c of cards){const s=c.slot,o=out,
  k=mix(1,1.1*Math.max(.42,1-.012*s-.0028*s*s),o),rise=mix(0,34*(1-Math.exp(-s/6)),o),
  y=mix(4,mix(-22,4,set),out)-H*1.1*o/2-H*(1-o)/2-rise+H*k/2;
  c.g.style.display=t>T.turn[1]?'':'none';c.g.style.opacity=clamp(1.7-Math.abs(c.dx)/160,0,1);
  c.g.setAttribute('transform',`translate(${(dx+c.dx).toFixed(2)} ${y.toFixed(2)}) rotate(${(c.tilt*set*Math.min(1,.7+s*.3)+c.dx*.03).toFixed(2)}) scale(${k.toFixed(4)})`)}
 stack();
}
function size(){const w=svg.clientWidth,h=svg.clientHeight;if(!w||!h)return;unit=Math.max(SMALL*430/h,1.15*340/w);const vw=w*unit;tall=h*unit;exit=tall/2+(innerHeight-h)*unit+210;
 svg.setAttribute('viewBox',`${-vw/2} ${-tall/2} ${vw} ${tall}`);
 // wide screens: the deck sits left of centre with the wordmark and side panel after it; far enough right that the
 // cover, off to the deck's left, stays on screen. phones keep the reference's spots
 wide=clamp((vw-340)/210,0,1);deckX=mix(-36,Math.max(-110,-vw/2+381),wide);lidX=deckX+mix(158,165,wide);
 // side panel: right of the wordmark, from the top of the settled cards to their bottom (top card: centre 4, 1.1x tall)
 const side=$('side');if(side){const half=H*1.1/2;side.style.left=`calc(50% + ${((lidX+60)/unit).toFixed(1)}px)`;
  side.style.top=`calc(50% + ${((4-half)/unit).toFixed(1)}px)`;side.style.height=`${(2*half/unit).toFixed(1)}px`}
 const near=$('beside');if(near){const half=H*1.1/2,from=deckX+W*1.1/2+14;near.style.left=`calc(50% + ${(from/unit).toFixed(1)}px)`;
  near.style.top=`calc(50% + ${((4-half)/unit).toFixed(1)}px)`;near.style.height=`${(2*half/unit).toFixed(1)}px`;
  near.style.width=`${((lidX+60-from)/unit+(side?side.offsetWidth:0)).toFixed(1)}px`}pose()}

const opened=()=>dir>0||dir===0&&t>=T.end,ready=()=>t>=T.end&&dir>=0&&!cards.some(c=>c.fly);
let wasOpen=null;
// no on-page buttons or hints: the box opens by clicking it, cards are clicked or dragged (or arrow keys), escape
// closes the box
function tell(){const o=opened(),c=order[0];
 $('say').textContent=o?c.q:'Box closed';
 svg.setAttribute('aria-label',o?'Question: '+c.q:'A closed box of question cards');
 for(const k of cards)k.g.setAttribute('class',o&&k===c?'top':'');lid.g.setAttribute('class','tap');tray.g.setAttribute('class','tap');
 // report "open" once the cards are out and settled, "closed" as soon as they start going back
 const shown=o&&t>=T.end;if(shown!==wasOpen&&(shown||!o)){wasOpen=shown;onOpen(shown)}}
function toggle(){const o=!opened();dir=o?1:-1;onOpening(o);if(calm.matches){t=o?T.end:0;dir=0}tell()}
if(closeRef)closeRef.current=()=>{if(opened())toggle()};
// count cards gone through; once every card has been seen, ask for a new deck
let seen=0;
function done(c){order.push(order.shift());c.slot=N-1;c.dx=0;c.fly=0;tell();if(++seen>=N){seen=0;onDeckEnd()}}
function next(d=-1){if(!ready())return;const c=order[0];if(calm.matches)done(c);else c.fly=d}
function prev(){if(!ready())return;seen=Math.max(0,seen-1);const c=order.pop();order.unshift(c);c.slot=0;if(!calm.matches)c.dx=-270;tell()}

let hold=null;
const down=e=>{if(!e.isPrimary)return;const c=ready()&&order[0].g.contains(e.target)?order[0]:null,b=lid.g.contains(e.target)||tray.g.contains(e.target);if(!c&&!b)return;
 hold={x:e.clientX,y:e.clientY,c,far:0};svg.setPointerCapture(e.pointerId);if(c)c.g.classList.add('held')};
const moved=e=>{if(!hold)return;hold.far=Math.max(hold.far,Math.hypot(e.clientX-hold.x,e.clientY-hold.y));if(hold.c)hold.c.dx=(e.clientX-hold.x)*unit};
const drop=e=>{if(!hold)return;const h=hold;hold=null;if(h.c)h.c.g.classList.remove('held');if(e.type==='pointercancel')return;
 if(h.c){if(h.far<7)next();else if(Math.abs(h.c.dx)>55)next(Math.sign(h.c.dx))}else if(h.far<7&&dir===0)toggle()};
svg.addEventListener('pointerdown',down);svg.addEventListener('pointermove',moved);
svg.addEventListener('pointerup',drop);svg.addEventListener('pointercancel',drop);

const keys=e=>{if(e.key==='ArrowRight')next();if(e.key==='ArrowLeft')prev();if(e.key==='Escape'&&opened())toggle()};
addEventListener('keydown',keys);

function step(dt){
 if(dir){t=clamp(t+dir*dt*(dir<0?1.4:1),0,T.end);if(t===0||t===T.end){dir=0;tell()}}
 const e=r=>calm.matches?1:1-Math.exp(-r*dt);
 for(const c of cards){
  if(c.fly){c.dx+=c.fly*dt*950;if(Math.abs(c.dx)>272)done(c)}
  else if(!(hold&&hold.c===c)){c.dx=mix(c.dx,0,e(10));if(Math.abs(c.dx)<.2)c.dx=0}
  if(!c.fly)c.slot=mix(c.slot,order.indexOf(c),e(11))}
 pose()}
let last=0,stopped=false;const loop=n=>{if(stopped)return;step(Math.min((n-last)/1000,.05));last=n;requestAnimationFrame(loop)};
// dev handle for screenshots: window.cardBox.seek(seconds)
if(import.meta.env.DEV)self.cardBox={step,seek(v){t=v;dir=0;step(0);tell()},get t(){return t},get dir(){return dir}};
onOpening(startOpen);
const go=()=>{if(stopped)return;lettering();tell();requestAnimationFrame(n=>{last=n;loop(n)})};
const ro=new ResizeObserver(size);ro.observe(svg);size();
Promise.race([Promise.all([document.fonts.load('30px "Fraunces"'),document.fonts.load('15px Cantarell')]),new Promise(r=>setTimeout(r,1500))]).then(go,go);

return ()=>{stopped=true;ro.disconnect();removeEventListener('keydown',keys);
 svg.removeEventListener('pointerdown',down);svg.removeEventListener('pointermove',moved);
 svg.removeEventListener('pointerup',drop);svg.removeEventListener('pointercancel',drop)};
}
