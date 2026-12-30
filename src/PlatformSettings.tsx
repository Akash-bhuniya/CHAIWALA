import {useEffect,useRef,useState} from 'react';
import {scopedFetch} from './sessionScope';
import {AdminAppearance,useAdminAppearance} from './AdminAppearance';
import {MaintenanceAdmin} from './Maintenance';
import {SecIcon} from './SecurityHealth';
import BrandLogo from './BrandLogo';
import './admin-security.css';

type General={support_email:string;support_phone:string;support_hours:string;privacy_policy:string;terms_conditions:string;community_guidelines:string};
type Registration={public_registration:boolean;business_registration:boolean;public_notice:string;business_notice:string};
type Availability={active:boolean;scheduled:boolean};
type History={id:number;event:string;created_at:string;actor:string|null};
type Snapshot={general:General;registration:Registration;version:string|null;availability:{Public:Availability;Chaiwala:Availability};history:History[];registration_history:History[]};
type Edit<T>={saved:T;draft:T};
type Section='General'|'Appearance'|'Registration'|'Maintenance';
const legal=[['privacy_policy','Privacy Policy'],['terms_conditions','Terms & Conditions'],['community_guidelines','Community Guidelines']] as const;
const categories:[Section,string][]=[['General','services'],['Appearance','shield'],['Registration','sessions'],['Maintenance','api']];
const registration=[['public_registration','public_notice','Public registration','Allow new public accounts'],['business_registration','business_notice','Business registration','Allow new Chaiwala accounts']] as const;
const changed=<T extends object>(e:Edit<T>|null)=>!!e&&JSON.stringify(e.saved)!==JSON.stringify(e.draft);
const makeEdit=<T,>(v:T):Edit<T>=>({saved:v,draft:{...v}});
async function api(data?:object):Promise<Snapshot>{
 const r=await scopedFetch('/api/admin/platform-settings',data?{method:'POST',headers:{'Content-Type':'application/json','X-Chaiwala':'1'},body:JSON.stringify(data)}:{cache:'no-store'});
 const j=await r.json().catch(()=>null);
 if(!r.ok)throw Error(j?.error||(r.status===404?'Settings API not found. Restart the updated Flask backend.':'Settings request failed (HTTP '+r.status+')'));
 if(!j?.general||!j.registration||!j.availability||!Array.isArray(j.history)||!Array.isArray(j.registration_history))throw Error('Invalid settings response. Restart the updated backend.');
 return j;
}
function AvailabilityTag({state}:{state:Availability}){
 return <span className={'ps-state '+(state.active?'closed':state.scheduled?'scheduled':'open')}>{state.active?'Maintenance active':state.scheduled?'Maintenance scheduled':'Not restricted'}</span>
}
function ChangeHistory({records,registrationOnly=false}:{records:History[];registrationOnly?:boolean}){
 const rows=registrationOnly?records.filter(r=>r.event.startsWith('Settings: Registration')||r.event.startsWith('Platform policy updated:')):records;
 return <div className="admin-card sec73-panel ps-history"><h3>{registrationOnly?'Registration change history':'Recent settings changes'}</h3><p>Latest {Math.min(50,rows.length)} recorded changes. Full audit records remain in Audit Logs.</p>
 {rows.length===0?<p>No recorded changes yet.</p>:<div className="ps-history-list">{rows.map(h=><div className="ps-history-row" key={h.id}><SecIcon kind="events"/><div><strong>{h.event.replace(/^Settings: /,'')}</strong><small>{h.actor||'Administrator'} · {new Date(h.created_at).toLocaleString()}</small></div></div>)}</div>}</div>
}
function SaveBar({dirty,busy,discard,save}:{dirty:boolean;busy:boolean;discard:()=>void;save:()=>void}){
 return <div className="admin-card ps-savebar"><div><strong>{dirty?'Unsaved changes':'All changes saved'}</strong><small>{dirty?'Review and confirm to apply your changes.':'No pending changes.'}</small></div><div className="sec73-actions"><button className="btn admin-outline" type="button" disabled={!dirty||busy} onClick={discard}>Discard changes</button><button className="btn btn-primary" type="button" disabled={!dirty||busy} onClick={save}>Save changes</button></div></div>
}
function ConfirmSettings({section,busy,error,pw,onPassword,onClose,onConfirm}:{section:'general'|'registration';busy:boolean;error:string;pw:string;onPassword:(s:string)=>void;onClose:()=>void;onConfirm:()=>void}){
 const ref=useRef<HTMLDialogElement>(null),input=useRef<HTMLInputElement>(null);
 useEffect(()=>{const el=ref.current;el?.showModal();input.current?.focus();return()=>{el?.close()}},[]);
 return <dialog className="admin-card ps-confirm" ref={ref} aria-labelledby="ps-confirm-title" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
 <form onSubmit={e=>{e.preventDefault();onConfirm()}}><h3 id="ps-confirm-title">Confirm {section==='general'?'general':'registration'} settings</h3>
 <p>{section==='general'?'Support and legal information will be visible to users after saving.':'Changes affect new account registration only.'} Enter your administrator password.</p>
 <label>Administrator password<input ref={input} type="password" className="form-control" autoComplete="current-password" required maxLength={128} value={pw} disabled={busy} onChange={e=>onPassword(e.target.value)}/></label>
 {error&&<p className="sec73-message" role="alert">{error}</p>}
 <div className="sec73-actions"><button type="button" className="btn admin-outline" disabled={busy} onClick={onClose}>Cancel</button><button className="btn btn-primary" disabled={busy||!pw}>{busy?'Saving…':'Confirm save'}</button></div></form></dialog>
}
export function PlatformSettings({appearance}:{appearance?:ReturnType<typeof useAdminAppearance>}){
 const [section,Q]=useState<Section>('General'),[data,D]=useState<Snapshot|null>(null),[general,G]=useState<Edit<General>|null>(null),[reg,R]=useState<Edit<Registration>|null>(null),[error,E]=useState(''),[notice,N]=useState(''),[loading,L]=useState(false),[busy,B]=useState(false),[modal,M]=useState<'general'|'registration'|null>(null),[pw,P]=useState(''),[modalError,ME]=useState('');
 const dirty=changed(general)||changed(reg);
 const mounted=useRef(true);
 async function load(preserveDrafts=false){
  L(true);E('');
  try{const j=await api();if(!mounted.current)return;D(j);G(old=>preserveDrafts&&changed(old)?old:makeEdit(j.general));R(old=>preserveDrafts&&changed(old)?old:makeEdit(j.registration))}
  catch(e){if(mounted.current)E(e instanceof Error?e.message:'Failed to load settings')}
  finally{if(mounted.current)L(false)}
 }
 useEffect(()=>{mounted.current=true;void load();return()=>{mounted.current=false}},[]);
 useEffect(()=>{if(!dirty)return;const before=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=''};window.addEventListener('beforeunload',before);return()=>window.removeEventListener('beforeunload',before)},[dirty]);
 function refresh(){if(loading||busy)return;if(!dirty||window.confirm('Reload settings and discard all pending changes?')){N('');void load()}}
 function openConfirm(s:'general'|'registration'){P('');ME('');M(s)}
 async function save(){
  if(!modal||!pw||busy)return;
  const edit=modal==='general'?general:reg;if(!edit)return;
  B(true);ME('');N('');
  try{
   const j=await api({section:modal,values:edit.draft,expected:edit.saved,password:pw});D(j);
   G(old=>modal==='general'||!changed(old)?makeEdit(j.general):old);
   R(old=>modal==='registration'||!changed(old)?makeEdit(j.registration):old);
   P('');M(null);N('Settings saved.')
  }catch(e){ME(e instanceof Error?e.message:'Unable to save settings');P('')}
  finally{B(false)}
 }
 function editGeneral<K extends keyof General>(key:K,value:General[K]){G(old=>old?{...old,draft:{...old.draft,[key]:value}}:old)}
 function editReg<K extends keyof Registration>(key:K,value:Registration[K]){R(old=>old?{...old,draft:{...old.draft,[key]:value}}:old)}
 return <section className="security7 sec73 platform-settings"><header className="sec73-head"><div><small className="sec73-kicker">WORKSPACE CONFIGURATION</small><h2>Platform Settings</h2><p>Manage platform access and administrator preferences.</p></div></header>
 <div className="sec73-settings"><nav className="admin-card sec73-settings-nav" aria-label="Settings categories">
 {categories.map(([x,k])=><button key={x} aria-current={section===x?'page':undefined} onClick={()=>{Q(x);N('');if((x==='General'||x==='Registration')&&!loading&&!busy)void load(true)}}><SecIcon kind={k}/>{x}</button>)}</nav>
 <div className="sec73-workspace" key={section}>
 {section==='Appearance'?appearance?<AdminAppearance appearance={appearance}/>:<div className="admin-card">Appearance is managed in the admin workspace.</div>:section==='Maintenance'?<MaintenanceAdmin/>:<>
 <div className="ps-toolbar"><h3>{section==='General'?'General settings':'Registration settings'}</h3><button className="btn admin-outline" disabled={loading||busy} onClick={refresh}>{loading?'Refreshing…':'Refresh'}</button></div>
 {error&&<div className="sec73-message" role="alert">{error} <button className="btn admin-outline" disabled={loading} onClick={refresh}>Retry</button></div>}
 {notice&&<p role="status" className="ps-notice">{notice}</p>}
 {!data||!general||!reg?<div className="admin-card" role="status">{loading?'Loading settings…':'Settings unavailable.'}</div>:section==='General'?<>
 <div className="admin-card sec73-panel"><h3>Platform information</h3>
 <div className="ps-brand"><BrandLogo/><div><strong>CHAIWALA</strong><small>Every Sip Has a Story.</small></div></div>
 <div className="ps-info-row"><span>Application version</span><strong>{data.version||'Not available'}</strong></div>
 <div className="ps-info-row"><span>Public interface</span><AvailabilityTag state={data.availability.Public}/></div>
 <div className="ps-info-row"><span>Business interface</span><AvailabilityTag state={data.availability.Chaiwala}/></div>
 <div className="ps-info-row"><span>Super Admin interface</span><span className="ps-state open">Admin access available</span></div>
 <div className="ps-info-row"><span>Public registration</span><span className={'ps-state '+(data.registration.public_registration?'open':'closed')}>{data.registration.public_registration?'Open':'Closed'}</span></div>
 <div className="ps-info-row"><span>Business registration</span><span className={'ps-state '+(data.registration.business_registration?'open':'closed')}>{data.registration.business_registration?'Open':'Closed'}</span></div>
 </div>
 <div className="admin-card sec73-panel"><h3>Contact information</h3><p>Published in Public and Business Help &amp; Support. Leave blank if not configured.</p>
 <div className="ps-field-grid"><label>Support email<input className="form-control" type="email" maxLength={254} value={general.draft.support_email} onChange={e=>editGeneral('support_email',e.target.value)} placeholder="Official support email"/></label>
 <label>Contact phone<input className="form-control" type="tel" maxLength={40} value={general.draft.support_phone} onChange={e=>editGeneral('support_phone',e.target.value)} placeholder="Official contact number"/></label>
 <label>Support hours<input className="form-control" maxLength={120} value={general.draft.support_hours} onChange={e=>editGeneral('support_hours',e.target.value)} placeholder="Support hours (optional)"/></label></div></div>
 <div className="admin-card sec73-panel"><h3>Legal documents</h3><p>Manage the approved text shown under About Chaiwala. Saving an empty document removes its published text.</p>
 {legal.map(([key,label])=><details className="ps-document" key={key}><summary><strong>{label}</strong><span className={'ps-state '+(general.saved[key]?'open':'scheduled')}>{general.saved[key]?'Published':'Not published'}</span></summary><label>Document text<textarea className="form-control" rows={7} maxLength={12000} value={general.draft[key]} onChange={e=>editGeneral(key,e.target.value)}/><small>{general.draft[key].length}/12000 characters · Plain text</small></label></details>)}</div>
 <SaveBar dirty={changed(general)} busy={busy||loading} discard={()=>G(makeEdit(general.saved))} save={()=>openConfirm('general')}/>
 <ChangeHistory records={data.history}/>
 </>:<>
 <div className="admin-card sec73-panel"><h3>Registration controls</h3><p>Independent access controls for new account creation. Existing accounts can still sign in.</p>
 {registration.map(([key,noticeKey,label,desc])=><div key={key} className="ps-register"><label className="sec73-toggle-row"><span><strong>{label}</strong><small>{desc}</small></span><span className={'ps-state '+(reg.draft[key]?'open':'closed')}>{reg.draft[key]?'Open':'Closed'}</span><input className="sec73-switch" type="checkbox" checked={reg.draft[key]} onChange={e=>editReg(key,e.target.checked)}/></label>
 <label className="ps-notice-field">Registration closed message<textarea className="form-control" required rows={3} maxLength={500} value={reg.draft[noticeKey]} onChange={e=>editReg(noticeKey,e.target.value)}/><small>{reg.draft[noticeKey].length}/500 · Displayed on the registration screen when closed.</small></label>
 <div className="ps-registration-preview"><strong>User notice preview</strong><p>{reg.draft[noticeKey].trim()||'Enter a registration notice.'}</p></div></div>)}
 <p className="ps-notice">Business verification and administrator approvals are unchanged.</p></div>
 <SaveBar dirty={changed(reg)} busy={busy||loading} discard={()=>R(makeEdit(reg.saved))} save={()=>openConfirm('registration')}/>
 <ChangeHistory records={data.registration_history} registrationOnly/>
 </>}
 </>}
 </div></div>
 {modal&&<ConfirmSettings section={modal} busy={busy} error={modalError} pw={pw} onPassword={P} onClose={()=>{if(!busy){P('');M(null)}}} onConfirm={()=>void save()}/>}
 </section>
}
