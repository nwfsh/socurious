// @ts-nocheck -- a near line-for-line port of the socurious-box.html reference script, kept untyped so it stays
// easy to diff against the original
// a box of question cards drawn in one svg: the closed box turns upright, the cover slides aside, the cards come out
// of the tray and settle into a messy pile, the box leaves and the stamped wordmark is left behind.
// click the box to open it; cards: click or drag to go through, or the arrow keys; escape puts them back
// changes from the reference: real questions come in as a prop, the wordmark uses Fraunces (the site's wordmark font),
// onOpenChange reports when the box is open so the page can show its controls, the closed box starts in the middle of
// the page and slides left onto the deck's spot before turning, the cover comes off to the left, there's no title
// sync (the page wordmark fades in at the end), an optional `side` panel sits just right of the wordmark, swapRef
// swaps decks (cards back in, box down, new box up, cards out), and `cover` can print a level's name on a grey box
import { useEffect, useRef, type MutableRefObject, type ReactNode } from 'react'

const CSS = `
.cardbox{position:relative;display:grid;grid-template-rows:minmax(0,1fr) auto;height:100%;color:#6f6a70;font:16px/1.4 Cantarell,system-ui,sans-serif}
.cardbox .view{position:relative}
.cardbox .view>svg{position:absolute;inset:0;width:100%;height:100%;display:block;overflow:visible;pointer-events:none;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.cardbox .q{font-family:Cantarell,sans-serif;font-weight:500;fill:#27272a;text-anchor:middle}
.cardbox .by{font-family:'Fraunces',serif;text-anchor:middle;letter-spacing:.08em}.cardbox .w{font-family:'Fraunces',serif;letter-spacing:-0.025em;text-anchor:middle}
.cardbox .view>svg g{pointer-events:auto}.cardbox .tap{cursor:pointer}.cardbox .top{cursor:grab}.cardbox .top.held{cursor:grabbing}
.cardbox footer{padding:0 16px 44px;display:grid;gap:2px;justify-items:center;text-align:center}
.cardbox footer p{margin:0}
.cardbox footer nav{display:flex;gap:24px}
.cardbox footer button{font:inherit;min-height:44px;padding:0;border:0;background:none;color:#6f6a70;cursor:pointer}
.cardbox footer button span{border-bottom:1px solid;padding-bottom:1px}
.cardbox footer .go{color:#4a181d;font-size:18px}
.cardbox footer button:focus-visible{outline:1px solid #4a181d;outline-offset:4px;border-radius:4px}
.cardbox footer button[hidden]{display:none}
.cardbox .copy{cursor:pointer}.cardbox .copy text{fill:#a1a1aa;font-family:Cantarell,sans-serif;text-anchor:end;text-decoration:underline;transition:fill .2s ease}.cardbox .copy:hover text{fill:#4a181d}
.cardbox .hide{cursor:pointer}.cardbox .hide path{stroke:#a1a1aa;stroke-width:1.4;stroke-linecap:round;fill:none;transition:stroke .2s ease}.cardbox .hide:hover path{stroke:#4a181d}
.cardbox .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
`

type Props = {
  questions: string[]
  side?: ReactNode // shown just right of the wordmark, exactly as tall as the settled cards (top to bottom)
  beside?: ReactNode // shown right next to the cards, same height, reaching to the side panel's right edge
  onOpenChange?: (open: boolean) => void // true once the cards are out and settled, false as soon as they go back
  onOpeningChange?: (opening: boolean) => void // true the moment the box starts opening, false when it starts closing
  onDeckEnd?: () => void // every card has been gone through (the next cards haven't been added yet), cards lock till they are
  // set to a function that adds more questions under the cards not seen yet, so the deck keeps going without swapping
  // decks (no glitch at the end). added after the last card's gone, they come straight up on top
  addRef?: MutableRefObject<((questions: string[]) => void) | null>
  onShow?: (question: string) => void // a card is on top of the open deck (for counting questions in a session)
  onProgress?: (seen: number, total: number) => void // cards gone through in this deck (0 when a deck mounts)
  closeRef?: MutableRefObject<(() => void) | null> // set to a function that puts the cards back (closes the box)
  // set to a function for swapping decks: the cards go back into the box (no turning), the box slides down out of
  // sight, load() is called, and the next deck (new questions prop) slides up as a closed upright box and its cards
  // come out. reopen() brings the old deck back the same way if load failed
  // open=false: the next box comes up closed in the middle instead (putting the cards back for good)
  // slow: put the cards away at an unhurried pace (e.g. while the page shows an ending message)
  swapRef?: MutableRefObject<((load: (reopen: () => void) => void, open?: boolean, slow?: boolean) => void) | null>
  showTitle?: boolean // show the page wordmark (the page ties it to its controls)
  // what's printed on the box cover: a title, an optional small line under it, and the dark grey colourway.
  // read when a deck mounts, so a new cover shows on the next deck (e.g. the next level's box)
  // sizeWith: every title in the set, so they all print at the size of the longest one
  cover?: { title: string, sub?: string, grey?: boolean, sizeWith?: string[] }
  // phones: the box and cards stay centred, the cover slides left off the screen (no room beside the deck), and
  // the wordmark sits flat under the cards. changing it rebuilds the drawing
  mobile?: boolean
  onCopy?: (question: string) => void // the "copy" link in the top card's bottom right was clicked
  copied?: boolean // show "copied" on that link for a bit (the page times it)
  onHide?: (question: string) => void // the admin "x" in the top card's top right was clicked (then it flips to the next card)
  canHide?: boolean // show that "x" (only in the admin's browser)
}

export default function CardBox({ questions, mobile = false, onOpenChange, onOpeningChange, onDeckEnd, onShow, onProgress, closeRef, swapRef, showTitle = false, cover, side, beside, onCopy, copied = false, onHide, canHide = false, addRef }: Props) {
  const root = useRef<HTMLDivElement>(null)
  const wasOpen = useRef(false)
  const report = useRef(onOpenChange)
  report.current = onOpenChange
  const reportOpening = useRef(onOpeningChange)
  reportOpening.current = onOpeningChange
  const reportEnd = useRef(onDeckEnd)
  reportEnd.current = onDeckEnd
  const reportShow = useRef(onShow)
  reportShow.current = onShow
  const reportProgress = useRef(onProgress)
  reportProgress.current = onProgress
  const reportCopy = useRef(onCopy)
  reportCopy.current = onCopy
  const copiedNow = useRef(copied)
  copiedNow.current = copied
  const reportHide = useRef(onHide)
  reportHide.current = onHide
  const canHideNow = useRef(canHide)
  canHideNow.current = canHide
  // the running deck's controls, and whether the next deck should open itself (mid-swap)
  const deck = useRef<{ slideOut: (done: () => void, slow?: boolean) => void, enter: (open: boolean, done?: () => void) => void, setTitle: (v: boolean) => void, setCopied: (v: boolean) => void, setCanHide: (v: boolean) => void, add: (q: string[]) => void } | null>(null)
  const titleOn = useRef(showTitle)
  titleOn.current = showTitle
  const coverNow = useRef(cover)
  coverNow.current = cover
  // mid-swap: the next deck to mount should slide up (and open, or stay closed)
  const pending = useRef<{ open: boolean } | null>(null)
  if (addRef) addRef.current = q => deck.current?.add(q)
  if (swapRef) swapRef.current = (load, open = true, slow = false) => {
    if (!deck.current) return load(() => {})
    pending.current = { open }
    deck.current.slideOut(() => load(() => deck.current?.enter(open, () => { pending.current = null })), slow)
  }

  useEffect(() => {
    // a new deck (shuffle / finished deck) keeps the box open if it already was; mid-swap it slides up instead.
    // pending is only cleared once the slide is done, so react's dev double mount can't eat it
    const api = {} as { slideOut: (done: () => void, slow?: boolean) => void, enter: (open: boolean, done?: () => void) => void, setTitle: (v: boolean) => void, setCopied: (v: boolean) => void, setCanHide: (v: boolean) => void, add: (q: string[]) => void }
    const stop = mount(root.current, questions, wasOpen.current && !pending.current, open => {
      wasOpen.current = open
      report.current?.(open)
    }, opening => reportOpening.current?.(opening), () => reportEnd.current?.(), closeRef, api, coverNow.current, titleOn.current, q => reportShow.current?.(q), (n, total) => reportProgress.current?.(n, total), mobile, q => reportCopy.current?.(q), copiedNow.current, q => reportHide.current?.(q), canHideNow.current)
    deck.current = api
    const p = pending.current
    if (p) api.enter(p.open, () => { pending.current = null })
    return stop
  }, [questions, mobile])

  useEffect(() => { deck.current?.setTitle(showTitle) }, [showTitle])
  useEffect(() => { deck.current?.setCopied(copied) }, [copied])
  useEffect(() => { deck.current?.setCanHide(canHide) }, [canHide])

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

function mount(rootEl, QUESTIONS, startOpen, onOpen, onOpening, onDeckEnd, closeRef, api, cover, title0, onShow, onProgress, mobile, onCopy, copied0, onHide, canHide0) {
// ---------- Edit these ----------
const TITLE='SoCurious';
const INK='#4a181d',LINE=.6;             // line colour and thickness (reference: 1.1)
const MAROON_BOX={cover:'#4a181d',edge:'#3b1115',base:'#2e0c10',inside:'#1f0709',wall:'#642a30',lines:'#c79a9a',title:'#fbf3ee'};
const GREY_BOX={cover:'#3a3a3d',edge:'#2b2b2e',base:'#212123',inside:'#151517',wall:'#4b4b4f',lines:'#a1a1aa',title:'#f4f4f5'};
const BOX=cover?.grey?GREY_BOX:MAROON_BOX;
// When each move starts and ends, in seconds
// the cards come out of the tray and fan up into a straight stack (out), the box (tray and cover) drops completely off
// the page (leave), and only then do the cards tilt into the messy pile (settle)
const T={slide:[.05,.75],turn:[.8,1.75],lift:[1.8,2.2],aside:[2.2,2.9],out:[2.85,3.5],leave:[3.5,4.3],settle:[4.45,5.15],end:5.15};
// --------------------------------

// box and cards drawn smaller than the reference (by height on big screens, a little by width on phones)
const SMALL=1.3;
const $=i=>rootEl.querySelector(`[data-id="${i}"]`),svg=rootEl.querySelector('svg'),W=200,H=280;let N=QUESTIONS.length; // poker-card proportions (2.5 x 3.5); reference: 206 x 272
const calm=matchMedia('(prefers-reduced-motion:reduce)');
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v)),mix=(a,b,k)=>a+(b-a)*k;
const seg=(t,[a,b])=>{const k=clamp((t-a)/(b-a),0,1);return k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2};
const el=(n,a={},p)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',n);for(const k in a)e.setAttribute(k,a[k]);if(p)p.append(e);return e};
const fine={stroke:INK,'stroke-width':LINE,'stroke-linejoin':'round'};
const rect=(p,w,h,r,a)=>el('rect',{x:-w/2,y:-h/2,width:w,height:h,rx:r,...a},p);
svg.replaceChildren();
const stage=el('g',{},svg);
// "click to start", in small grey text just above the closed box; only while it's shut and still (see pose)
const hint=el('text',{x:0,y:mobile?-(H+24)/2-28:-133,'font-size':mobile?12:10,'text-anchor':'middle'},stage);hint.textContent='Click to start.';
hint.style.cssText='fill:#a1a1aa;font-family:Cantarell,sans-serif;letter-spacing:.04em;transition:opacity .4s ease;pointer-events:none';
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
const ASIDE=(W+24)/2+(W+16)/2+14; // cover clear of the tray (reference: 250)
const word=el('text',{class:'w',transform:'rotate(90)','font-size':90},lid.top);word.textContent=cover?.title||TITLE;word.style.fill=BOX.title;
// optional small line under the cover title (e.g. "SoCurious" under a level's name), placed in lettering()
const sub=el('text',{class:'by',transform:'rotate(90)',x:0,'font-size':11},lid.top);sub.textContent=cover?.sub||'';sub.style.fill=BOX.lines;
// the page wordmark sits outside the stage, so it stays put when decks slide, and its showing is up to the page
// (api.setTitle), which fades it with the controls rather than with the box
// the page wordmark: rotated beside the deck, or flat under the cards on phones
const print=el('g',{}),stamp=el('text',mobile?{class:'w'}:{class:'w',transform:'rotate(90)'},print);stamp.textContent=TITLE;stamp.style.fill=INK;
// a new deck (mid-swap) rebuilds the drawing, so the wordmark starts in whatever state the page has it in, with the
// fade only switched on after the first frames, so it doesn't blink out and fade back in
svg.insertBefore(print,stage);print.style.opacity=title0?'1':'0';
requestAnimationFrame(()=>requestAnimationFrame(()=>{print.style.transition='opacity .5s ease'}));
api.setTitle=v=>{print.style.opacity=v?'1':'0'};
api.setCopied=v=>{for(const c of cards)c.ct.textContent=v?'copied':'copy'};
let canHide=canHide0;api.setCanHide=v=>{canHide=v;tell()};

function makeCard(q,i){const g=el('g',{},stage);
 rect(g,W,H,9,{...fine,fill:'#fff'});rect(g,W-7,H-7,6,{...fine,fill:'none'});
 // "copy" in the bottom right corner (only shown on the top card, see tell); clicking it copies, not flips the card
 const cp=el('g',{class:'copy'},g);el('rect',{x:W/2-60,y:H/2-32,width:52,height:26,fill:'transparent'},cp);
 const ct=el('text',{x:W/2-15,y:H/2-15,'font-size':10},cp);ct.textContent=copied0?'copied':'copy';
 cp.addEventListener('click',()=>{if(ready()&&order[0].g===g)onCopy(q)});
 // admin "x" in the top right corner (only on the top card, and only with canHide): hides the question, then flips on
 const hx=el('g',{class:'hide'},g);el('rect',{x:W/2-34,y:-H/2+6,width:28,height:28,fill:'transparent'},hx);
 el('path',{d:`M${W/2-25} ${-H/2+15}l10 10M${W/2-15} ${-H/2+15}l-10 10`},hx);
 hx.addEventListener('click',()=>{if(ready()&&order[0].g===g){onHide(q);next()}});
 return {q,i,g,cp,ct,hx,slot:i,dx:0,fly:0,tilt:i?(i%2?1:-1)*(1.6+rnd()*2.4):-2}}
const cards=QUESTIONS.map(makeCard);
let order=[...cards];
// the cover's title fits the cover; the page wordmark (stamp) runs the full height of the settled cards,
// top to bottom, like the tagline's block beside them
function fitText(w,len){let z=160;w.setAttribute('font-size',z);while(w.getComputedTextLength()>len&&z>10)w.setAttribute('font-size',--z);w.setAttribute('y',(z*.31).toFixed(1))}
let lettered=false;
function lettering(){if(lettered)return;lettered=true;const room=cover?.sub?H-30:H+12;
 if(cover?.sizeWith){let z=999;for(const w of cover.sizeWith){word.textContent=w;fitText(word,room);z=Math.min(z,+word.getAttribute('font-size'))}
  word.textContent=cover.title;word.setAttribute('font-size',z);word.setAttribute('y',(z*.31).toFixed(1))}
 else fitText(word,room);sub.setAttribute('y',(+word.getAttribute('y')+(+word.getAttribute('font-size'))*.3+12).toFixed(1));  // under the descenders (y, g)
if(mobile){fitText(stamp,W*1.45);specks(print,W*1.45+8,90,520,'#fafafa')}else{fitText(stamp,H*1.1);specks(print,80,H*1.1+8,520,'#fafafa')}
specks(lid.top,60,H+16,420,BOX.cover);
 // question text: the site's card text (16px Cantarell, medium, relaxed line height), whatever the drawing scale;
 // long questions shrink until all their lines fit inside the card
 for(const c of cards)letterCard(c)}
function letterCard(c){{const m=el('text',{class:'q'},c.g);let fs=Math.min(16*unit,15),rows;
  const wrap=()=>{m.setAttribute('font-size',fs.toFixed(2));rows=[];let row='';for(const k of c.q.split(' ')){m.textContent=row?row+' '+k:k;if(row&&m.getComputedTextLength()>W-62){rows.push(row);row=k}else row=m.textContent}rows.push(row)};
  wrap();while(rows.length*fs*1.625>H-56&&fs>7){fs-=.5;wrap()}
  const lh=fs*1.625;m.textContent='';
  rows.forEach((r,i)=>{el('tspan',{x:0,y:fs/3+(i-(rows.length-1)/2)*lh},m).textContent=r})}}

let key='';
function stack(){const front=t<T.out[0],k=front+order.map(c=>c.i).join();if(k===key)return;key=k;
 stage.append(tray.g);if(!front)stage.append(lid.g);for(const c of [...order].reverse())stage.append(c.g);if(front)stage.append(lid.g)}

let t=startOpen?T.end:0,dir=0,deckX=-140,lidX=158,tall=460,unit=1,wide=1,exit=600;
// Pulled off the bottom of the page: starts slowly, then speeds up
const fall=late=>{const [a,b]=T.leave,k=clamp((t-a-late)/(b-a-.12),0,1);return exit*k*k*k};
function pose(){hint.style.opacity=t===0&&dir===0?'1':'0';
 const slide=seg(t,T.slide),turn=seg(t,T.turn),lift=seg(t,T.lift),aside=seg(t,T.aside),out=seg(t,T.out),set=seg(t,T.settle);
 // closed box: middle of the page, slides left onto the deck's spot, then turns there
 // phones: the box starts upright (lying down it'd be wider than the screen at this size), so it doesn't turn
 const a=mobile?0:mix(-90,0,turn),up=lift*(1-set),dx=mix(0,deckX,slide);
 // the cover comes off to the left; on phones there's no room beside the deck, so it slides on off the screen
 lid.place(dx-(mobile?vwNow/2+W:ASIDE)*aside,mix(-14,-6,set)-26*up+fall(0),a,mix(22,10,set)+44*up);
 // leaving: the tray drops off the bottom; on phones it slides off to the left after the cover instead
 const gone=fall(.12)/exit;
 tray.place(dx-(mobile?gone*(vwNow/2+W):0),-2+(mobile?0:fall(.12)),a,12);
 print.setAttribute('transform',mobile?`translate(0 ${(4+H*.55+60).toFixed(1)})`:`translate(${lidX} 4)`);  // phones: under the cards
 // coming out, the cards rise and fan up into a straight stack; settling (after the box has gone), they tilt and
 // drop into the messy pile
 for(const c of cards){const s=c.slot,o=out,
  k=mix(1,1.1*Math.max(.42,1-.012*s-.0028*s*s),o),rise=mix(0,34*(1-Math.exp(-s/6)),o),
  y=mix(4,mix(-22,4,set),out)-H*1.1*o/2-H*(1-o)/2-rise+H*k/2;
  c.g.style.display=t>T.turn[1]?'':'none';c.g.style.opacity=clamp(1.7-Math.abs(c.dx)/160,0,1);
  c.g.setAttribute('transform',`translate(${(dx+c.dx).toFixed(2)} ${y.toFixed(2)}) rotate(${(c.tilt*set*Math.min(1,.7+s*.3)+c.dx*.03).toFixed(2)}) scale(${k.toFixed(4)})`)}
 stack();
}
// phones: drawn as big as fits, the fanned cards plus the wordmark under them (about 440 tall, 250 wide)
function size(){const w=svg.clientWidth,h=svg.clientHeight;if(!w||!h)return;unit=mobile?Math.max(440/h,250/w):Math.max(SMALL*430/h,1.15*340/w);const vw=w*unit;vwNow=vw;tall=h*unit;exit=tall/2+(innerHeight-h)*unit+210;
 svg.setAttribute('viewBox',`${-vw/2} ${-tall/2} ${vw} ${tall}`);
 // "copy" on the cards: 14px on screen like the page's "end session" (the top card is drawn 1.1x)
 for(const c of cards)c.ct.setAttribute('font-size',(14*unit/1.1).toFixed(2));
 // wide screens: the deck sits left of centre with the wordmark and side panel after it; far enough right that the
 // cover, off to the deck's left, stays on screen. phones keep the reference's spots
 wide=clamp((vw-340)/210,0,1);deckX=mobile?0:mix(-36,Math.max(-110,-vw/2+381),wide);lidX=deckX+mix(158,165,wide);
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
 for(const k of cards){k.g.setAttribute('class',o&&k===c?'top':'');k.cp.style.display=o&&k===c?'':'none';k.hx.style.display=canHide&&o&&k===c?'':'none'}lid.g.setAttribute('class','tap');tray.g.setAttribute('class','tap');
 // report "open" once the cards are out and settled, "closed" as soon as they start going back
 const shown=o&&t>=T.end;if(shown!==wasOpen&&(shown||!o)){wasOpen=shown;onOpen(shown)}
 if(shown&&c.q!==lastShown){lastShown=c.q;onShow(c.q)}}
let lastShown=null;
function toggle(){const o=!opened();dir=o?1:-1;onOpening(o);if(calm.matches){t=o?T.end:0;dir=0}tell()}
if(closeRef)closeRef.current=()=>{if(opened())toggle()};
// swapping decks: the timeline runs back only as far as the closed upright box (T.lift[0], so the cards go back in and
// the lid goes on, but it doesn't turn), then the whole stage slides down out of sight. the next deck starts there:
// slides up from below and plays forward, so its cards come out
// slow (ending a session): cards back in over ~5.2s, (T.end-SHUT)/(1.4*SLOW_SPEED), so the page's ending messages
// play while they go back in, and are gone before the box sinks
const SLIDE=.55,SWAP_SPEED=2.4,OPEN_SPEED=1.8,SLOW_SPEED=.46,SLOW_SLIDE=1,SHUT=T.lift[0];
// phones, ending a session (slow): once shut, the box waits SLOW_HOLD before sliding away, so the page can glide it
// down to the middle first
const SLOW_HOLD=1.3;
let speed=1,shift=0,slide=null,stopAt=null,vwNow=1000,sinkFor=SLIDE,holdFor=0,holdLeft=0;
// phones swap sideways (out to the left, in from the right); wide screens down and up
const moveStage=v=>stage.setAttribute('transform',mobile?`translate(${v.toFixed(1)} 0)`:`translate(0 ${v.toFixed(1)})`);
const OUT=()=>mobile?-vwNow:tall,IN=()=>mobile?vwNow:tall;
const slideTo=(from,to,ease,done,dur=SLIDE)=>{shift=from;slide={from,to,p:0,ease,done,dur};moveStage(from)};
let whenShut=null;
api.slideOut=(cb,slow)=>{sinkFor=slow?SLOW_SLIDE:SLIDE;holdFor=slow&&mobile?SLOW_HOLD:0;if(!opened()||t<SHUT){t=Math.min(t,SHUT);return slideTo(0,OUT(),k=>k*k*k,cb,sinkFor)}
 whenShut=cb;stopAt=SHUT;speed=slow?SLOW_SPEED:SWAP_SPEED;toggle()};
api.enter=(open,done)=>{if(opened())return;const up=k=>1-Math.pow(1-k,3);
 if(open){t=Math.max(t,SHUT);slideTo(IN(),0,up,()=>{done?.();speed=OPEN_SPEED;toggle()})}
 else{t=0;slideTo(IN(),0,up,()=>done?.())}};  // closed: comes up lying in the middle, like the page's first box
// count cards gone through; once every card has been seen, ask for a new deck
// ending: the last card's gone, waiting for the next deck. cards are locked till it mounts, so u never flick back
// through the old deck's first cards (they'd be swapped out from under u when the new deck lands)
let seen=0,ending=false;
function done(c){order.push(order.shift());c.slot=N-1;c.dx=0;c.fly=0;tell();onProgress(Math.min(seen+1,N),N);if(++seen>=N){ending=true;onDeckEnd()}}
// more cards for the same deck (the page prefetches them a few cards before the end): they go right under the cards not
// seen yet, so the deck just keeps going. if the last card's already gone (ending), they come up on top and unlock it
api.add=qs=>{if(!qs.length)return;const fresh=qs.map((q,j)=>makeCard(q,N+j));cards.push(...fresh);
 const at=ending?0:Math.max(0,N-seen);order.splice(at,0,...fresh);fresh.forEach(c=>{c.slot=order.indexOf(c)});
 if(lettered)fresh.forEach(letterCard);N=cards.length;key='';ending=false;tell()};
function next(d=-1){if(!ready()||ending)return;const c=order[0];if(calm.matches)done(c);else c.fly=d}
function prev(){if(!ready()||ending)return;seen=Math.max(0,seen-1);onProgress(seen,N);const c=order.pop();order.unshift(c);c.slot=0;if(!calm.matches)c.dx=-270;tell()}

let hold=null;
const down=e=>{if(!e.isPrimary||e.target.closest('.copy,.hide'))return;const c=ready()&&order[0].g.contains(e.target)?order[0]:null,b=lid.g.contains(e.target)||tray.g.contains(e.target);if(!c&&!b)return;
 hold={x:e.clientX,y:e.clientY,c,far:0};svg.setPointerCapture(e.pointerId);if(c)c.g.classList.add('held')};
const moved=e=>{if(!hold)return;hold.far=Math.max(hold.far,Math.hypot(e.clientX-hold.x,e.clientY-hold.y));if(hold.c)hold.c.dx=(e.clientX-hold.x)*unit};
const drop=e=>{if(!hold)return;const h=hold;hold=null;if(h.c)h.c.g.classList.remove('held');if(e.type==='pointercancel')return;
 if(h.c){if(h.far<7)next();else if(Math.abs(h.c.dx)>55)next(Math.sign(h.c.dx))}else if(h.far<7&&dir===0)toggle()};
svg.addEventListener('pointerdown',down);svg.addEventListener('pointermove',moved);
svg.addEventListener('pointerup',drop);svg.addEventListener('pointercancel',drop);

const keys=e=>{if(e.key==='ArrowRight')next();if(e.key==='ArrowLeft')prev();if(e.key==='Escape'&&opened())toggle()};
addEventListener('keydown',keys);

function step(dt){
 if(dir){t=clamp(t+dir*dt*(dir<0?1.4:1)*speed,0,T.end);
  if(dir<0&&stopAt!==null&&t<=stopAt){t=stopAt;stopAt=null;dir=0;speed=1;tell();if(holdFor>0)holdLeft=holdFor;else{const f=whenShut;whenShut=null;slideTo(0,OUT(),k=>k*k*k,f,sinkFor)}}
  else if(t===0||t===T.end){dir=0;speed=1;tell()}}
 if(holdLeft>0){holdLeft-=dt;if(holdLeft<=0){holdLeft=holdFor=0;const f=whenShut;whenShut=null;slideTo(0,OUT(),k=>k*k*k,f,sinkFor)}}
 if(slide){slide.p=Math.min(1,slide.p+dt/(calm.matches?.01:slide.dur));shift=mix(slide.from,slide.to,slide.ease(slide.p));
  moveStage(shift);if(slide.p>=1){const f=slide.done;slide=null;f()}}
 const e=r=>calm.matches?1:1-Math.exp(-r*dt);
 for(const c of cards){
  if(c.fly){c.dx+=c.fly*dt*950;if(Math.abs(c.dx)>272)done(c)}
  else if(!(hold&&hold.c===c)){c.dx=mix(c.dx,0,e(10));if(Math.abs(c.dx)<.2)c.dx=0}
  if(!c.fly)c.slot=mix(c.slot,order.indexOf(c),e(11))}
 pose()}
let last=0,stopped=false;const loop=n=>{if(stopped)return;step(Math.min((n-last)/1000,.05));last=n;requestAnimationFrame(loop)};
// dev handle for screenshots: window.cardBox.seek(seconds)
if(import.meta.env.DEV)self.cardBox={step,seek(v){t=v;dir=0;step(0);tell()},get t(){return t},get dir(){return dir}};
onOpening(startOpen);onProgress(0,N);
const go=()=>{if(stopped)return;lettering();tell();requestAnimationFrame(n=>{last=n;loop(n)})};
const ro=new ResizeObserver(size);ro.observe(svg);size();
// fonts already loaded (any deck after the first): size the lettering right away, so the wordmark never shows unsized
if(document.fonts.check('30px "Fraunces"')&&document.fonts.check('15px Cantarell'))lettering();
Promise.race([Promise.all([document.fonts.load('30px "Fraunces"'),document.fonts.load('15px Cantarell')]),new Promise(r=>setTimeout(r,1500))]).then(go,go);

return ()=>{stopped=true;ro.disconnect();removeEventListener('keydown',keys);
 svg.removeEventListener('pointerdown',down);svg.removeEventListener('pointermove',moved);
 svg.removeEventListener('pointerup',drop);svg.removeEventListener('pointercancel',drop)};
}
