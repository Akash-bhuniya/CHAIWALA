import {useEffect,useState,useRef,useId,type ReactNode,type CSSProperties} from 'react';
import {scopedFetch} from './sessionScope';
import {createPortal} from 'react-dom';
import {readAuthRoute} from './authRoutes';
import SignatureSplash from './SignatureSplash';
import './maintenance.css';

type Status={active:boolean;scheduled:boolean;overdue:boolean;message:string;reason:string;start:number;end:number|null;server_time:number};
type Config={enabled:boolean;scope:'all'|'Public'|'Chaiwala';reason:string;message:string;start:number;end:number|null;revision:number;auto_end:boolean;ended_at:number|null};
type History={id:number;event:string;created_at:string;name:string|null};
type Check={label:string;ok:boolean;detail:string};
type Snapshot={config:Config;status:Status;history:History[]};
type Command={action:'start'|'schedule'|'update'|'extend'|'end'|'cancel';scope?:Config['scope'];reason?:string;message?:string;start?:number;duration?:number|null};
type Draft={scope:Config['scope'];reason:string;message:string;duration:string;custom:string;when:'now'|'later';date:string};
const role=()=>readAuthRoute(location.pathname).role;
const fmt=(n:number)=>new Date(n*1000).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});
const reasons=['System Upgrade','Bug Fixes','Security Update','Database Maintenance','Emergency Maintenance','Other'];
const preset:Record<string,{duration:string;message:string}>={
 'System Upgrade':{duration:'30',message:"We're brewing a better Chaiwala experience. We'll be back shortly."},
 'Bug Fixes':{duration:'15',message:"We're fixing a few things for a smoother chai experience."},
 'Security Update':{duration:'30',message:"We're making Chaiwala safer and more reliable."},
 'Database Maintenance':{duration:'60',message:"We're taking care of the systems behind your chai experience."},
 'Emergency Maintenance':{duration:'manual',message:"We're addressing an unexpected issue. Thank you for your patience."},
 'Other':{duration:'30',message:"We're making a few improvements. We'll be back shortly."}
};
const initial=():Draft=>({scope:'all',reason:reasons[0],message:preset[reasons[0]].message,duration:'30',custom:'45',when:'now',date:''});
const affected=(scope:Config['scope'],target:'Public'|'Chaiwala')=>scope==='all'||scope===target;
const scopeName=(s:Config['scope'])=>s==='all'?'Public + Chaiwala Business':s==='Public'?'Public only':'Chaiwala Business only';
const ts=()=>Math.floor(Date.now()/1000);
const formatTime=(v:number)=>{const n=Math.max(0,Math.floor(v));return [Math.floor(n/3600),Math.floor(n%3600/60),n%60].map(x=>String(x).padStart(2,'0')).join(':')};
function useNow(){const [now,N]=useState(ts);useEffect(()=>{const tick=setInterval(()=>N(ts()),1000);return()=>clearInterval(tick)},[]);return now}
function Icon({kind,className=''}:{kind:string;className?:string}){
 const paths:Record<string,string>={power:'M12 3v9 M6.3 6.6a8 8 0 1 0 11.4 0',clock:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 6v6l4 2',calendar:'M3 6h18v15H3z M7 3v6 M17 3v6 M3 11h18',check:'M20 6 9 17 4 12',shield:'M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M8 11l3 3 5-5',users:'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M22 21v-2a4 4 0 0 0-3-4 M16 3a4 4 0 0 1 0 8',store:'M3 10l2-6h14l2 6 M3 10h18 M5 10v10h14V10 M9 20v-6h6v6',refresh:'M20 11a8 8 0 1 0-2 6 M20 4v7h-7',history:'M3 12a9 9 0 1 1 2 6 M3 5v7h7 M12 7v5l4 2',monitor:'M3 4h18v13H3z M8 21h8 M12 17v4',arrow:'M5 12h14 M13 6l6 6-6 6',activity:'M3 12h4l3-7 4 14 3-7h4',edit:'M13 6l5 5 M4 20l5-1L21 7l-5-5L4 14z',stop:'M6 6h12v12H6z',close:'M6 6l12 12 M6 18 18 6',info:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 10v6 M12 7h.01',wrench:'M14 6a5 5 0 0 0-6 6L3 17l4 4 5-5a5 5 0 0 0 6-6l-3 3-4-4z'};
 return <svg className={'cw-m-icon '+className} aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[kind]||paths.info}/></svg>
}
function Mascot({onClick}:{onClick:()=>void}){
 const id=useId().replace(/:/g,'');
 return <button className="cw-m-mascot" type="button" onClick={onClick} aria-label="Tap the kulhad mascot"><svg viewBox="0 0 360 280" aria-hidden="true">
 <defs><linearGradient id={id+'clay'} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#f4bb89"/><stop offset=".45" stopColor="#d58b51"/><stop offset="1" stopColor="#a44e2b"/></linearGradient><linearGradient id={id+'hat'} x1="0" y1="0" x2=".4" y2="1"><stop stopColor="#ffe499"/><stop offset=".6" stopColor="#ffbd28"/><stop offset="1" stopColor="#ed8907"/></linearGradient><radialGradient id={id+'halo'}><stop stopColor="#ffce91" stopOpacity=".5"/><stop offset="1" stopColor="#ffce91" stopOpacity="0"/></radialGradient></defs>
 <circle cx="180" cy="144" r="130" fill={'url(#'+id+'halo)'}/><circle cx="180" cy="144" r="106" fill="none" stroke="#dcae8b" strokeDasharray="3 8" opacity=".6"/><ellipse cx="180" cy="251" rx="123" ry="12" fill="#a46843" opacity=".12"/>
 <g className="cw-m-steam" fill="none" stroke="#d9a88b" strokeWidth="5" strokeLinecap="round"><path d="M160 52Q143 35 160 20T160 0"/><path d="M189 49Q173 31 189 16T189 -3"/></g>
 <g className="cw-m-gear" fill="none" stroke="#d6b5a5" strokeWidth="8"><circle cx="55" cy="101" r="15"/><path d="M55 78V86M55 116V124M32 101H40M70 101H78M39 85L45 91M65 111L71 117M39 117L45 111M65 91L71 85"/></g>
 <g className="cw-m-bubble"><rect x="255" y="52" width="78" height="45" rx="12" fill="#fff9" stroke="white"/><path d="M270 66L263 74L270 82M318 66L325 74L318 82" stroke="#172a99" strokeWidth="2.5" fill="none" strokeLinecap="round"/><path d="M286 79L292 84L305 65" fill="none" stroke="#e99b36" strokeWidth="3" strokeLinecap="round"/></g>
 <g className="cw-m-float"><path d="M115 175Q86 190 77 151M233 176Q263 183 267 159" fill="none" stroke="#92502e" strokeWidth="13" strokeLinecap="round"/><path d="M145 218L138 241M200 218L207 241" stroke="#824526" strokeWidth="13" strokeLinecap="round"/><ellipse cx="132" cy="243" rx="19" ry="7" fill="#824526"/><ellipse cx="212" cy="243" rx="19" ry="7" fill="#824526"/><path d="M101 112L119 205Q126 229 173 229Q223 229 230 205L247 112Z" fill={'url(#'+id+'clay)'} stroke="#b76a3b" strokeWidth="2"/><path d="M122 132L135 205M145 132L151 211M218 132L208 210" stroke="#ffdab4" strokeWidth="5" strokeLinecap="round" opacity=".22"/><path d="M128 218Q174 233 219 217" fill="none" stroke="#8c4125" strokeWidth="3" opacity=".4"/><ellipse cx="174" cy="112" rx="75" ry="19" fill="#bd7548"/><path d="M109 101Q110 43 174 43Q236 43 240 101Z" fill={'url(#'+id+'hat)'} stroke="#e8a01a" strokeWidth="2"/><path d="M160 46Q148 70 150 101H188Q190 66 177 44" fill="#ffcf4b"/><path d="M119 86Q122 59 145 54" stroke="#fff4b8" strokeWidth="5" strokeLinecap="round" fill="none" opacity=".8"/><rect x="95" y="95" width="157" height="18" rx="9" fill="#f4a91b" stroke="#d48b0c" strokeWidth="2"/><g fill="none" stroke="#a55a13" strokeWidth="2"><path d="M164 70H181L178 81H167Z"/><path d="M181 72Q191 72 182 78M162 84H184M170 66Q165 60 171 56M177 66Q172 60 178 56"/></g><g className="cw-m-blink" fill="#43261c"><ellipse cx="146" cy="151" rx="13" ry="16"/><ellipse cx="202" cy="151" rx="13" ry="16"/><circle cx="150" cy="146" r="5" fill="#fff"/><circle cx="206" cy="146" r="5" fill="#fff"/><circle cx="142" cy="158" r="2" fill="#fff"/><circle cx="198" cy="158" r="2" fill="#fff"/></g><path d="M134 128Q145 122 154 128M193 128Q202 122 211 128" stroke="#955331" strokeWidth="3" fill="none" strokeLinecap="round"/><ellipse cx="126" cy="172" rx="11" ry="6" fill="#ed8d7c"/><ellipse cx="222" cy="172" rx="11" ry="6" fill="#ed8d7c"/><path d="M158 174Q175 181 190 174Q185 198 174 198Q163 198 158 174" fill="#633128"/><path d="M164 191Q174 183 184 191Q174 202 164 191" fill="#ed9187"/><g transform="translate(77 137) rotate(-27)" fill="#738199"><rect x="-6" y="-28" width="12" height="49" rx="5"/><path d="M-14 -43L-14 -25Q0 -9 14 -25L14 -43L6 -34H-6Z"/></g><circle cx="78" cy="152" r="9" fill="#f6e1c9"/></g>
 <g transform="translate(231 200)"><rect width="83" height="43" rx="6" fill="#172a99"/><rect x="5" y="5" width="73" height="33" rx="3" fill="#f2efff"/><path d="M24 13L17 21L24 28M59 13L66 21L59 28" stroke="#172a99" strokeWidth="2" fill="none"/><path d="M36 29L46 12" stroke="#ef900d" strokeWidth="3"/><path d="M-9 43H92L83 49H0Z" fill="#5263bc"/></g><g transform="translate(43 208)"><path d="M0 34L12 0H19L31 34Z" fill="#ff9000"/><path d="M8 12H23L26 20H5Z" fill="#fff4e7"/><rect x="-5" y="33" width="41" height="6" rx="3" fill="#d96c00"/></g><g fill="#e8a24c"><path d="M287 119L291 129L301 133L291 137L287 147L283 137L273 133L283 129Z"/><path d="M87 49L90 56L97 59L90 62L87 69L84 62L77 59L84 56Z"/><circle cx="320" cy="165" r="3"/><circle cx="40" cy="166" r="3"/></g>
 </svg></button>
}
function MaintenanceScreen({state,checking,check,error='',preview=false,restored=false,checked,onContinue}:{state:Status;checking:boolean;check:()=>void;error?:string;preview?:boolean;restored?:boolean;checked?:number;onContinue?:()=>void}){
 const now=useNow();const offset=useRef(state.server_time-ts());useEffect(()=>{offset.current=state.server_time-ts()},[state.server_time]);
 const remaining=state.end===null?null:Math.max(0,state.end-now-offset.current);
 const [details,D]=useState(false),[cheer,C]=useState(0),[previewBusy,PB]=useState(false),[previewChecked,PC]=useState(false),[previewBack,PR]=useState(false),[replay,RL]=useState(0);
 const back=restored||(preview&&previewBack);
 const detailsId=useId();
 const business=role()==='Chaiwala';
 useEffect(()=>{if(!previewBusy)return;const t=setTimeout(()=>{PB(false);PC(true)},700);return()=>clearTimeout(t)},[previewBusy]);
 useEffect(()=>{if(!cheer)return;const t=setTimeout(()=>C(0),1300);return()=>clearTimeout(t)},[cheer]);
 // A preview never calls maintenance APIs or changes the actual app state.
 const continueNow=()=>{if(preview){PR(false);PC(false)}else onContinue?.()};
 return <main className={'cw-maint-screen cw-m-midnight'+(preview?' cw-m-preview':'')+(back?' cw-m-is-back':'')}>
 <div className="cw-m-night-frame">
  <header className="cw-m-night-top"><div className={'cw-m-night-status'+(back?' back':'')}><span className="cw-m-night-dot"/>{back?'Back online':'Maintenance in progress'}</div>{preview&&<span className="cw-m-night-preview-note">Interactive design preview</span>}</header>
  <div className={'cw-m-night-hero'+(back?' cw-m-night-restored':'')}>
   <section className="cw-m-night-left">
    <div className="cw-m-night-logo"><SignatureSplash key={replay} embedded/></div>
    {back?<div className="cw-m-night-copy cw-m-welcome-copy" key="restored">
      <div className="cw-m-night-eyebrow">The chai break is over</div>
      <h1>Welcome <em>back.</em></h1>
      <p className="cw-m-night-description" role="status">{preview?"The maintenance break is over. Your Chaiwala experience is ready.":business?"Your Chaiwala business access is restored. Let’s get back to brewing.":"Your chai community is back online. Pick up right where you left off."}</p>
      <button className="cw-m-night-cta" onClick={continueNow}>{preview?'Back to maintenance preview':'Continue to Chaiwala'} <Icon kind="arrow"/></button>
      <p className="cw-m-night-feedback">{preview?'Preview only — no live services affected.':'Returning to your page automatically…'}</p>
    </div>:<div className="cw-m-night-copy" key="maintenance">
      <div className="cw-m-night-eyebrow">A little chai break</div>
      <h1>Good things<br/>take <em>chai time.</em></h1>
      <p className="cw-m-night-description">{state.message}</p>
      <button className="cw-m-night-cta" disabled={checking||previewBusy} onClick={()=>preview?PB(true):check()}><Icon kind="refresh" className={checking||previewBusy?'cw-m-spin':''}/>{checking||previewBusy?'Checking status…':'Check live status'}</button>
      <p className="cw-m-night-feedback" role={error?'alert':'status'}>{error||(preview?(previewChecked?'Preview: maintenance remains active.':'Preview only — no live server connection.'):checked?'Last checked '+new Date(checked*1000).toLocaleTimeString()+' · Auto-refresh enabled':'Availability is checked automatically.')}</p>
    </div>}
   </section>
   {back?<section className="cw-m-night-panel cw-m-welcome-panel" aria-label="Access restored" key="welcome-panel">
    <div className="cw-m-night-panel-head"><h2>Access restored</h2><span className="cw-m-night-chip online"><i/>Back online</span></div>
    <div className="cw-m-welcome-art" aria-hidden="true">
      <div className="cw-m-welcome-orbit"/>
      <svg className="cw-m-welcome-check" viewBox="0 0 100 100" fill="none"><circle cx="50" cy="50" r="45" stroke="#91e9b4" strokeWidth="2" opacity=".36"/><circle className="cw-m-welcome-ring" cx="50" cy="50" r="36" stroke="#91e9b4" strokeWidth="2.5" pathLength="1"/><path className="cw-m-welcome-tick" d="M32 50l12 12 25-26" stroke="#b3f7c9" strokeWidth="5" pathLength="1" strokeLinecap="round" strokeLinejoin="round"/></svg>
      <div className="cw-m-welcome-particles">{Array.from({length:18},(_,i)=><span key={i} style={{background:['#ff9000','#f6dcad','#91e9b4'][i%3],'--cx':Math.cos(i/18*Math.PI*2)*(67+i%4*19)+'px','--cy':Math.sin(i/18*Math.PI*2)*(67+i%4*19)+'px',animationDelay:(i%4)*.04+'s'} as CSSProperties}/>)}</div>
    </div>
    <div className="cw-m-welcome-message"><h3>Freshly restored.</h3><p>Thanks for your patience. The maintenance window has ended.</p></div>
    <div className="cw-m-night-stat-list"><div className="cw-m-night-stat"><span className="cw-m-night-stat-ic good"><Icon kind="check"/></span><div><small>Platform access</small><strong>Available again</strong></div></div></div>
    {!preview&&<div className="cw-m-welcome-progress" aria-hidden="true"><i/></div>}
    <p className="cw-m-night-panel-foot">{preview?'This is the welcome-back preview.':'Continuing to the page you were visiting.'}</p>
   </section>:<section className="cw-m-night-panel" aria-label="Maintenance details" key="maintenance-panel">
    <div className="cw-m-night-panel-head"><h2>Maintenance details</h2><span className="cw-m-night-chip">Temporarily offline</span></div>
    <div className="cw-m-night-art"><Mascot onClick={()=>C(v=>v+1)}/>{cheer>0&&<div className="cw-m-confetti" key={cheer} aria-hidden="true">{Array.from({length:20},(_,i)=><i key={i} style={{background:['#ff9000','#f6dcad','#ef6089'][i%3],animationDelay:(i%4)*.035+'s','--cx':Math.cos(i/20*Math.PI*2)*(56+i%4*13)+'px','--cy':Math.sin(i/20*Math.PI*2)*(56+i%4*13)+'px'} as CSSProperties}/>)}</div>}</div>
    <div className="cw-m-night-stat-list">
     <div className="cw-m-night-stat"><span className="cw-m-night-stat-ic"><Icon kind="clock"/></span><div><small>Estimated return</small><strong className="cw-m-night-count">{remaining===null?'Until further notice':remaining<=0?'A little longer':formatTime(remaining)}</strong><p>{remaining!==null&&remaining>0?'Estimated time remaining · subject to change':"We'll keep you updated"}</p></div></div>
     <div className="cw-m-night-stat"><span className="cw-m-night-stat-ic"><Icon kind="wrench"/></span><div><small>What's happening</small><strong>{state.reason}</strong></div></div>
    </div>
    <div className="cw-m-night-more"><button onClick={()=>D(!details)} aria-expanded={details} aria-controls={detailsId}>What’s happening?<span>{details?'−':'+'}</span></button><div className="cw-m-night-more-info" hidden={!details} id={detailsId}><strong>{state.reason}</strong><p>{state.message}</p><p>Normal access will resume automatically when the platform is reopened.</p></div></div>
    <p className="cw-m-night-panel-foot">{preview?'Status refresh is automatic in the live product.':'Status refresh is automatic.'}</p>
   </section>}
  </div>
  <footer className="cw-m-night-footer"><span>Made with chai &amp; ♡</span><div className="cw-m-night-footer-actions">{!back&&<button onClick={()=>RL(v=>v+1)}><Icon kind="refresh"/> Replay logo animation</button>}{preview&&<button onClick={()=>PR(v=>!v)}>{back?'Maintenance preview':'Welcome back preview'}</button>}</div><span>CHAIWALA</span></footer>
 </div>
 </main>
}

export function MaintenanceGate({children}:{children:ReactNode}){
 const [state,S]=useState<Status|null>(null),[error,E]=useState(''),[checking,C]=useState(false),[restored,R]=useState(false),[checked,T]=useState(0);
 const pending=useRef(false),wasActive=useRef(false),resumeTimer=useRef<ReturnType<typeof setTimeout>|null>(null),alive=useRef(true);
 function finishRestore(){
  if(resumeTimer.current)clearTimeout(resumeTimer.current);
  resumeTimer.current=null;
  if(!alive.current||wasActive.current)return;
  // The brand introduction has already played in the maintenance experience;
  // avoid immediately repeating the ordinary splash on the restored route.
  try{sessionStorage.setItem('seen','1')}catch{}
  R(false);
 }
 async function check(){
  if(role()==='Admin'||pending.current||!alive.current)return;
  pending.current=true;C(true);
  try{
   const requestRole=role();const r=await fetch('/api/maintenance/status?role='+encodeURIComponent(requestRole),{cache:'no-store'});
   if(!r.ok)throw Error('Status unavailable');
   const j:Status=await r.json();
   if(typeof j.active!=='boolean'||typeof j.server_time!=='number')throw Error('Invalid status response');
   if(!alive.current||role()!==requestRole)return;
   if(j.active){if(resumeTimer.current)clearTimeout(resumeTimer.current);resumeTimer.current=null;R(false);wasActive.current=true}
   else if(wasActive.current){wasActive.current=false;R(true);resumeTimer.current=setTimeout(finishRestore,matchMedia('(prefers-reduced-motion: reduce)').matches?1400:3600)}
   S(j);T(ts());E('');
  }catch{if(alive.current)E('Unable to verify availability. Please try again.')}
  finally{pending.current=false;if(alive.current)C(false)}
 }
 useEffect(()=>{alive.current=true;void check();const interval=setInterval(check,10000);const refresh=()=>void check();window.addEventListener('popstate',refresh);window.addEventListener('focus',refresh);window.addEventListener('cw-maintenance',refresh);return()=>{alive.current=false;clearInterval(interval);if(resumeTimer.current)clearTimeout(resumeTimer.current);window.removeEventListener('popstate',refresh);window.removeEventListener('focus',refresh);window.removeEventListener('cw-maintenance',refresh)}},[]);
 if(role()==='Admin')return <>{children}</>;
 if(state&&(state.active||restored))return <MaintenanceScreen state={state} checking={checking} check={check} error={error} restored={restored} checked={checked} onContinue={finishRestore}/>;
 if(!state)return <main className="cw-maint-screen cw-m-connecting"><h1>Checking availability</h1><p role={error?'alert':'status'}>{error||'Connecting to Chaiwala…'}</p>{error&&<button className="cw-m-public-cta" disabled={checking} onClick={check}>Retry</button>}</main>;
 return <>{state.scheduled&&<aside className="cw-maint-banner" role="status"><Icon kind="calendar"/><span>Scheduled maintenance: {fmt(state.start)} · {state.message}</span></aside>}{children}</>;
}

let inflight:Promise<Snapshot>|null=null;
const maintenanceMismatch='Maintenance API version mismatch. Stop Flask, restart the existing backend/app.py from the CHAIWALA project, then refresh this page.';
function validateSnapshot(j:Snapshot):Snapshot{
 // Batch 07.7 returned config without a revision/reason. Never send a
 // Batch 07.8 action to that older settings-only endpoint.
 if(!j?.config||!Number.isSafeInteger(j.config.revision)||j.config.revision<0||
    typeof j.config.reason!=='string'||typeof j.config.message!=='string'||
    !['all','Public','Chaiwala'].includes(j.config.scope)||
    !j.status||typeof j.status.active!=='boolean'||typeof j.status.scheduled!=='boolean'||
    typeof j.status.server_time!=='number'||!Number.isFinite(j.status.server_time)||
    !Array.isArray(j.history))throw Error(maintenanceMismatch);
 return j;
}
async function parse<T>(r:Response):Promise<T>{
 const j=await r.json().catch(()=>null);
 if(!r.ok){
  if(j?.error==='Invalid maintenance settings')throw Error(maintenanceMismatch+' (HTTP 400)');
  throw Error((j?.error||'Request failed')+' (HTTP '+r.status+')');
 }
 if(!j)throw Error('Invalid backend response');
 return j as T;
}
async function parseSnapshot(r:Response):Promise<Snapshot>{return validateSnapshot(await parse<Snapshot>(r))}
function readSnapshot(){if(!inflight)inflight=scopedFetch('/api/admin/maintenance',{cache:'no-store'}).then(parseSnapshot).finally(()=>{inflight=null});return inflight}
async function send(command:Command,revision:number,password:string){
 // Reconfirm the running API and currently displayed revision before mutating.
 const fresh=await readSnapshot();
 if(fresh.config.revision!==revision)throw Error('Maintenance changed in another session. Close this confirmation, refresh and retry.');
 const result=await parseSnapshot(await scopedFetch('/api/admin/maintenance',{method:'POST',headers:{'Content-Type':'application/json','X-Chaiwala':'1'},body:JSON.stringify({...command,revision,password})}));
 window.dispatchEvent(new Event('cw-maint-admin-change'));
 return result;
}
function useSnapshot(){const [data,D]=useState<Snapshot|null>(null),[error,E]=useState(''),[synced,S]=useState(0);const pending=useRef(false),alive=useRef(true);
 async function refresh(){if(pending.current)return;pending.current=true;try{const j=await readSnapshot();if(alive.current){D(old=>!old||j.config.revision>=old.config.revision?j:old);S(ts());E('')}}catch(e){if(alive.current)E(String(e))}finally{pending.current=false}}
 useEffect(()=>{alive.current=true;void refresh();const t=setInterval(refresh,15000);const event=()=>void refresh();window.addEventListener('cw-maint-admin-change',event);return()=>{alive.current=false;clearInterval(t);window.removeEventListener('cw-maint-admin-change',event)}},[]);
 function accept(j:Snapshot){D(old=>!old||j.config.revision>=old.config.revision?j:old);S(ts());E('')}
 return {data,error,synced,refresh,accept};
}
function Dialog({title,onClose,children,wide=false}:{title:string;onClose:()=>void;children:ReactNode;wide?:boolean}){
 const box=useRef<HTMLDivElement>(null),label=useId(),close=useRef(onClose);close.current=onClose;
 useEffect(()=>{const prev=document.activeElement as HTMLElement|null;const oldOverflow=document.body.style.overflow;document.body.style.overflow='hidden';const el=box.current;const f=()=>Array.from(el?.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled]), textarea:not([disabled]), [tabindex="0"]')||[]);(f().find(x=>x.tagName==='INPUT')||f()[0])?.focus();function key(e:KeyboardEvent){if(e.key==='Escape'){e.preventDefault();close.current()}if(e.key==='Tab'){const a=f();if(!a.length)return;if(e.shiftKey&&document.activeElement===a[0]){e.preventDefault();a[a.length-1].focus()}else if(!e.shiftKey&&document.activeElement===a[a.length-1]){e.preventDefault();a[0].focus()}}}document.addEventListener('keydown',key);return()=>{document.removeEventListener('keydown',key);document.body.style.overflow=oldOverflow;prev?.focus()}},[]);
 return createPortal(<div className="cw-m-overlay"><div ref={box} className={'cw-m-dialog admin-card'+(wide?' cw-m-dialog-wide':'')} role="dialog" aria-modal="true" aria-labelledby={label}><header><h3 id={label}>{title}</h3><button type="button" className="cw-m-icon-button" aria-label="Close" onClick={onClose}><Icon kind="close"/></button></header>{children}</div></div>,document.querySelector('.admin-shell')||document.body)
}
const actionName:Record<Command['action'],string>={start:'Activate maintenance',schedule:'Schedule maintenance',update:'Save announcement',extend:'Extend maintenance',end:'End Maintenance Now',cancel:'Cancel scheduled maintenance'};
function Confirm({command,data,onClose,onSuccess}:{command:Command;data:Snapshot;onClose:()=>void;onSuccess:(j:Snapshot)=>void}){
 const [pw,P]=useState(''),[busy,B]=useState(false),[error,E]=useState('');
 async function save(){if(busy)return;B(true);E('');try{const j=await send(command,data.config.revision,pw);onSuccess(j)}catch(e){E(String(e))}finally{B(false)}}
 return <Dialog title={actionName[command.action]} onClose={()=>{if(!busy)onClose()}}><form className="cw-m-form" onSubmit={e=>{e.preventDefault();void save()}}>
  {command.action==='end'?<p>End maintenance immediately and cancel the remaining time. Access is restored only after backend readiness checks pass.</p>:command.action==='cancel'?<p>The planned downtime will be cancelled before it begins.</p>:command.action==='extend'?<p>Add {command.duration} minutes to the estimated maintenance window.</p>:command.action==='update'?<p>The revised announcement is shown to affected users on their next status check.</p>:<><div className="cw-m-confirm-summary"><span>Interfaces <strong>{scopeName(command.scope!)}</strong></span><span>Reason <strong>{command.reason}</strong></span><span>Start <strong>{command.action==='schedule'?fmt(command.start!):'Immediately'}</strong></span><span>Estimate <strong>{command.duration===null?'Until further notice':command.duration+' min'}</strong></span></div><p>Super Admin remains accessible. The estimate is not an automatic reopening time.</p></>}
  <label>Administrator password<input type="password" autoComplete="current-password" maxLength={128} required value={pw} onChange={e=>P(e.target.value)}/></label>
  {error&&<p className="cw-m-error" role="alert">{error}</p>}
  <div className="cw-m-actions"><button type="button" className="cw-m-btn secondary" disabled={busy} onClick={onClose}>Cancel</button><button className={'cw-m-btn '+(['start','end','cancel'].includes(command.action)?'danger':'primary')} disabled={busy||!pw}>{busy?'Processing…':command.action==='end'?'Confirm & Restore Access':'Confirm'}</button></div>
 </form></Dialog>
}
function StatusChip({active,scheduled}:{active:boolean;scheduled?:boolean}){return <span className={'cw-m-chip '+(active?'warning':scheduled?'scheduled':'success')}><i/>{active?'Maintenance active':scheduled?'Scheduled':'Not restricted'}</span>}
function InterfaceCard({title,icon,restricted,scheduled=false}:{title:string;icon:string;restricted:boolean;scheduled?:boolean}){return <div className="cw-m-interface"><span className="cw-m-interface-icon"><Icon kind={icon}/></span><div><strong>{title}</strong><StatusChip active={restricted} scheduled={scheduled}/></div></div>}

export function MaintenanceAdmin(){
 const {data,error,synced,refresh,accept}=useSnapshot();
 const [page,G]=useState<'overview'|'schedule'|'history'|'configure'|'checks'|'edit'>('overview'),[draft,D]=useState<Draft>(initial),[command,A]=useState<Command|null>(null),[confirmationSnapshot,CS]=useState<Snapshot|null>(null),[notice,N]=useState(''),[preview,P]=useState(false),[extend,X]=useState(false),[checks,K]=useState<Check[]|null>(null),[checkBusy,CB]=useState(false),[checkError,CE]=useState(''),[checkTime,CT]=useState(0);
 const now=useNow();
 useEffect(()=>{if(!notice)return;const t=setTimeout(()=>N(''),6500);return()=>clearTimeout(t)},[notice]);
 function ask(c:Command){if(data){A(c);CS(data)}}
 function start(when:'now'|'later'){D({...initial(),when});G(when==='later'?'schedule':'configure')}
 function edit(){if(!data)return;D({...initial(),scope:data.config.scope,reason:data.config.reason,message:data.config.message});G('edit')}
 async function runChecks(){CB(true);CE('');try{const j=await parse<{checks:Check[];checked_at:number}>(await scopedFetch('/api/admin/maintenance/checks',{cache:'no-store'}));K(j.checks);CT(j.checked_at)}catch(e){CE(String(e));K(null)}finally{CB(false)}}
 if(!data)return <section className="admin-card cw-maint-admin"><h2>Maintenance Center</h2><p role={error?'alert':'status'}>{error||'Loading maintenance settings…'}</p><button className="cw-m-btn secondary" onClick={refresh}>Retry</button></section>;
 const c=data.config,s=data.status;
 const serverNow=now+(s.server_time-synced),elapsed=Math.max(0,serverNow-s.start),remaining=s.end===null?null:Math.max(0,s.end-serverNow);
 const duration=draft.duration==='manual'?null:Number(draft.duration==='custom'?draft.custom:draft.duration);
 const durationValid=duration===null||Number.isInteger(duration)&&duration>=1&&duration<=10080;
 const dateValid=draft.when==='now'||Number.isFinite(new Date(draft.date).getTime())&&new Date(draft.date).getTime()/1000>serverNow;
 const draftValid=draft.message.trim().length>0&&draft.message.trim().length<=500&&durationValid&&dateValid;
 const previewStatus:Status={active:true,scheduled:false,overdue:false,message:page==='edit'||page==='configure'||page==='schedule'?draft.message:c.message,reason:page==='edit'||page==='configure'||page==='schedule'?draft.reason:c.reason,start:serverNow,end:page==='configure'||page==='schedule'?durationValid&&duration!==null?serverNow+duration*60:null:s.end,server_time:serverNow};
 return <section className="admin-card cw-maint-admin">
  <header className="cw-m-admin-head"><div className="cw-m-heading"><span className="cw-m-heading-icon"><Icon kind="wrench"/></span><div><h2>Maintenance Center</h2><p>Manage platform access and planned downtime.</p></div></div><button className="cw-m-btn secondary" onClick={refresh}><Icon kind="refresh"/> Refresh</button></header>
  {error&&<div className="cw-m-error" role="alert">Could not refresh: {error}. Displayed settings may be outdated.</div>}{notice&&<div className="cw-m-notice" role="status"><Icon kind="check"/>{notice}<button type="button" className="cw-m-icon-button" onClick={()=>N('')} aria-label="Dismiss notification"><Icon kind="close"/></button></div>}
  <nav className="cw-m-tabs" aria-label="Maintenance views">{(['overview','schedule','history'] as const).map(p=><button key={p} aria-current={page===p?'page':undefined} onClick={()=>p==='schedule'&&!s.scheduled&&!s.active?start('later'):G(p)}><Icon kind={p==='overview'?'monitor':p==='schedule'?'calendar':'history'}/>{p==='overview'?'Overview':p==='schedule'?'Schedule':'History'}</button>)}</nav>
  {page==='overview'&&<>
    <div className={'cw-m-overview '+(s.active?'active':s.scheduled?'scheduled':'idle')}><div className="cw-m-overview-top"><div><StatusChip active={s.active} scheduled={s.scheduled}/><h3>{s.active?'Maintenance in progress':s.scheduled?'Maintenance scheduled':'Platform access open'}</h3><p>{s.active?c.reason:s.scheduled?'Starts '+fmt(c.start):'Public and Business access are not restricted by maintenance.'}</p></div><span className="cw-m-state-icon"><Icon kind={s.active?'wrench':s.scheduled?'calendar':'shield'}/></span></div>
    {s.active?<><div className="cw-m-timers"><div><small>Elapsed time</small><strong>{formatTime(elapsed)}</strong></div><div><small>Estimated remaining</small><strong>{remaining===null?'Indefinite':formatTime(remaining)}</strong></div></div>{s.end!==null&&<><div className="cw-m-track"><i style={{width:Math.min(100,Math.max(0,elapsed/Math.max(1,s.end-s.start)*100))+'%'}}/></div><small>Estimated window elapsed · not actual work progress{remaining===0?' · Estimate exceeded':''}</small></>}<p className="cw-m-session-detail">Started {fmt(c.start)} · {scopeName(c.scope)}{s.end!==null?' · Estimated return '+fmt(s.end):''}</p><div className="cw-m-actions"><button className="cw-m-btn secondary" onClick={()=>X(!extend)} disabled={s.end===null}><Icon kind="clock"/> Extend duration</button><button className="cw-m-btn secondary" onClick={edit}><Icon kind="edit"/> Update message</button><button className="cw-m-btn danger" onClick={()=>ask({action:'end'})}><Icon kind="stop"/> End Maintenance Now</button></div>{extend&&<div className="cw-m-actions cw-m-extensions">{[15,30,60].map(n=><button key={n} className="cw-m-btn secondary" onClick={()=>{X(false);ask({action:'extend',duration:n})}}>+{n} min</button>)}</div>}</>:s.scheduled?<div className="cw-m-actions"><button className="cw-m-btn secondary" onClick={edit}><Icon kind="edit"/> Update announcement</button><button className="cw-m-btn danger" onClick={()=>ask({action:'cancel'})}>Cancel Schedule</button></div>:<div className="cw-m-actions"><button className="cw-m-btn primary" onClick={()=>start('now')}><Icon kind="power"/> Start Maintenance</button><button className="cw-m-btn secondary" onClick={()=>start('later')}><Icon kind="calendar"/> Schedule</button></div>}
    </div>
    <h3>Interface availability</h3><div className="cw-m-interface-grid"><InterfaceCard title="Public Interface" icon="users" restricted={s.active&&affected(c.scope,'Public')} scheduled={s.scheduled&&affected(c.scope,'Public')}/><InterfaceCard title="Chaiwala Business" icon="store" restricted={s.active&&affected(c.scope,'Chaiwala')} scheduled={s.scheduled&&affected(c.scope,'Chaiwala')}/><InterfaceCard title="Super Admin" icon="shield" restricted={false}/><button className="cw-m-interface cw-m-interface-link" onClick={()=>G('checks')}><span className="cw-m-interface-icon"><Icon kind="activity"/></span><span><strong>Core services</strong><small>Run readiness checks</small></span><Icon kind="arrow"/></button></div>
    <div className="cw-m-quick-grid"><button className="cw-m-quick" onClick={()=>P(true)}><Icon kind="monitor"/><span><strong>User-facing page</strong><small>Preview the maintenance experience</small></span><Icon kind="arrow"/></button><button className="cw-m-quick" onClick={()=>G('checks')}><Icon kind="activity"/><span><strong>Readiness checks</strong><small>Verify database and recovery access</small></span><Icon kind="arrow"/></button><button className="cw-m-quick" onClick={()=>G('history')}><Icon kind="history"/><span><strong>Maintenance history</strong><small>Previous maintenance changes</small></span><Icon kind="arrow"/></button></div>
  </>}
  {page==='schedule'&&(s.scheduled||s.active)?<div className="cw-m-panel"><h3>{s.scheduled?'Upcoming maintenance':'Active maintenance'}</h3><p>{c.reason} · {scopeName(c.scope)}</p><strong>{fmt(c.start)}{c.end?' — '+fmt(c.end):' · Indefinite'}</strong><p>{c.message}</p><div className="cw-m-actions"><button className="cw-m-btn secondary" onClick={edit}>Update announcement</button><button className="cw-m-btn danger" onClick={()=>ask({action:s.active?'end':'cancel'})}>{s.active?'End Maintenance Now':'Cancel Schedule'}</button></div></div>:null}
  {(page==='configure'||page==='schedule'&&!s.active&&!s.scheduled||page==='edit')&&<div className="cw-m-config">
    <div className="cw-m-section-head"><button className="cw-m-btn secondary" onClick={()=>G('overview')}>← Back</button><h3>{page==='edit'?'Edit user announcement':draft.when==='later'?'Schedule Maintenance':'Configure Maintenance'}</h3></div>
    {page!=='edit'&&<><fieldset><legend>Affected interfaces</legend><div className="cw-m-choice-grid">{([{value:'all',title:'Both interfaces',icon:'shield',desc:'Public + Business'},{value:'Public',title:'Public only',icon:'users',desc:'Community and customer access'},{value:'Chaiwala',title:'Business only',icon:'store',desc:'Chaiwala owner access'}] as const).map(q=><label className={'cw-m-choice '+(draft.scope===q.value?'selected':'')} key={q.value}><input type="radio" name="cw-scope" checked={draft.scope===q.value} onChange={()=>D({...draft,scope:q.value})}/><Icon kind={q.icon}/><strong>{q.title}</strong><small>{q.desc}</small></label>)}</div><p className="cw-m-muted"><Icon kind="shield"/> Super Admin access remains protected.</p></fieldset></>}
    <fieldset><legend>Reason &amp; preset</legend><div className="cw-m-reasons">{reasons.map(r=><label className={'cw-m-option '+(draft.reason===r?'selected':'')} key={r}><input type="radio" name="cw-reason" checked={draft.reason===r} onChange={()=>D({...draft,reason:r,...(page==='edit'?{}:preset[r])})}/>{r}</label>)}</div></fieldset>
    {page!=='edit'&&<><fieldset><legend>When to start</legend><div className="cw-m-reasons">{(['now','later'] as const).map(w=><label className={'cw-m-option '+(draft.when===w?'selected':'')} key={w}><input type="radio" name="cw-when" checked={draft.when===w} onChange={()=>D({...draft,when:w})}/>{w==='now'?'Immediately':'Schedule for later'}</label>)}</div>{draft.when==='later'&&<label className="cw-m-field">Start date and time (device local time)<input type="datetime-local" required value={draft.date} onChange={e=>D({...draft,date:e.target.value})}/></label>}</fieldset>
    <fieldset><legend>Estimated downtime</legend><div className="cw-m-reasons">{[['15','15 min'],['30','30 min'],['60','1 hour'],['120','2 hours'],['custom','Custom'],['manual','Until further notice']].map(([v,l])=><label className={'cw-m-option '+(draft.duration===v?'selected':'')} key={v}><input type="radio" name="cw-duration" checked={draft.duration===v} onChange={()=>D({...draft,duration:v})}/>{l}</label>)}</div>{draft.duration==='custom'&&<label className="cw-m-field">Duration in minutes (1–10080)<input type="number" min="1" max="10080" step="1" value={draft.custom} onChange={e=>D({...draft,custom:e.target.value})}/></label>}<p className="cw-m-muted">Estimated downtime only. Use End Maintenance Now to reopen after readiness checks.</p></fieldset></>}
    <fieldset><legend>Message for users</legend><textarea rows={4} maxLength={500} value={draft.message} onChange={e=>D({...draft,message:e.target.value})}/><small className="cw-m-count-label">{draft.message.length}/500</small></fieldset><div className="cw-m-actions"><button className="cw-m-btn secondary" onClick={()=>P(true)}><Icon kind="monitor"/> Preview user page</button><button className="cw-m-btn primary" disabled={page==='edit'?!draft.message.trim():!draftValid} onClick={()=>ask(page==='edit'?{action:'update',reason:draft.reason,message:draft.message}:{action:draft.when==='now'?'start':'schedule',scope:draft.scope,reason:draft.reason,message:draft.message,duration,start:draft.when==='later'?Math.floor(new Date(draft.date).getTime()/1000):undefined})}>{page==='edit'?'Review & Save':draft.when==='later'?'Review Schedule':'Review & Activate'} <Icon kind="arrow"/></button></div>
  </div>}
  {page==='checks'&&<div className="cw-m-panel"><div className="cw-m-section-head"><h3>Readiness checks</h3><button className="cw-m-btn primary" disabled={checkBusy} onClick={runChecks}><Icon kind="activity"/>{checkBusy?'Checking…':'Run checks'}</button></div><p>Checks confirm backend and database read access. Background jobs and external services are not measured.</p>{checkError&&<p className="cw-m-error" role="alert">{checkError}</p>}{checks?checks.map(q=><div className="cw-m-check-row" key={q.label}><Icon kind={q.ok?'check':'info'}/><div><strong>{q.label}</strong><small>{q.detail}</small></div><span className={'cw-m-chip '+(q.ok?'success':'warning')}>{q.ok?'Passed':'Failed'}</span></div>):<p>No readiness checks run yet.</p>}{checkTime>0&&<small>Last checked: {fmt(checkTime)}</small>}<button className="cw-m-btn secondary" onClick={()=>G('overview')}>Back to overview</button></div>}
  {page==='history'&&<div className="cw-m-panel"><h3>Maintenance activity</h3>{data.history.length?data.history.map(h=><div className="cw-m-history-row" key={h.id}><Icon kind="history"/><div><strong>{h.event.replace('Maintenance: ','')}</strong><small>{h.name||'Administrator'} · {new Date(h.created_at).toLocaleString()}</small></div></div>):<p>No maintenance activity yet.</p>}</div>}
  {preview&&<Dialog wide title="User-facing maintenance preview" onClose={()=>P(false)}><MaintenanceScreen state={previewStatus} checking={false} check={()=>N('Preview only. Live status is not changed.')} preview checked={0}/></Dialog>}
  {command&&confirmationSnapshot&&<Confirm command={command} data={confirmationSnapshot} onClose={()=>A(null)} onSuccess={j=>{accept(j);A(null);G('overview');N(command.action==='end'?'Maintenance ended. Platform access restored.':command.action==='cancel'?'Scheduled maintenance cancelled.':'Maintenance changes saved.')}}/>}
 </section>
}

export function MaintenanceAdminBanner(){
 const {data,error,accept}=useSnapshot(),[confirm,C]=useState(false),[snapshot,S]=useState<Snapshot|null>(null),[notice,N]=useState('');
 useEffect(()=>{if(!notice)return;const t=setTimeout(()=>N(''),6500);return()=>clearTimeout(t)},[notice]);
 return <>{data?.status.active&&<aside className="cw-m-global-banner" role="region" aria-label="Active maintenance"><div><Icon kind="wrench"/><span><strong>Maintenance active</strong><small>{error?'Status refresh failed':scopeName(data.config.scope)}</small></span></div><button className="cw-m-btn danger" onClick={()=>{S(data);C(true)}}>End Now</button></aside>}{notice&&<div className="cw-m-global-banner restored" role="status"><Icon kind="check"/>{notice}</div>}{confirm&&snapshot&&<Confirm command={{action:'end'}} data={snapshot} onClose={()=>C(false)} onSuccess={j=>{accept(j);C(false);N('Maintenance ended. Platform access restored.')}}/>}</>;
}
