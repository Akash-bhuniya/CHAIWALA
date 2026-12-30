import {useEffect,useState} from 'react';
import {scopedFetch} from './sessionScope';
import './platform-information.css';

type GeneralInfo={support_email:string;support_phone:string;support_hours:string;privacy_policy:string;terms_conditions:string;community_guidelines:string};
type Info={general:GeneralInfo;registration:{enabled:boolean;notice:string}};
export function usePlatformInfo(role:'Public'|'Chaiwala',enabled=true){
 const [result,S]=useState<{role:string;data:Info}|null>(null),[error,E]=useState(''),[attempt,A]=useState(0);
 useEffect(()=>{
  if(!enabled)return;
  const controller=new AbortController();E('');S(null);
  scopedFetch('/api/platform-info?role='+encodeURIComponent(role),{cache:'no-store',signal:controller.signal})
   .then(async r=>{const j=await r.json().catch(()=>null);if(!r.ok)throw Error(j?.error||(r.status===404?'Platform settings unavailable. Please try again later.':'Unable to load platform information'));if(!j?.general||typeof j.registration?.enabled!=='boolean'||typeof j.registration.notice!=='string')throw Error('Invalid platform settings response');if(!controller.signal.aborted)S({role,data:j})})
   .catch(e=>{if(!controller.signal.aborted)E(e instanceof Error?e.message:'Unable to load platform information')});
  return()=>controller.abort();
 },[role,enabled,attempt]);
 return {data:enabled&&result?.role===role?result.data:null,error:enabled?error:'',retry:()=>{S(null);E('');A(a=>a+1)}};
}
const documents=[['privacy_policy','Privacy Policy'],['terms_conditions','Terms & Conditions'],['community_guidelines','Community Guidelines']] as const;
export default function PlatformInformation({role,mode}:{role:'Public'|'Chaiwala';mode:'contact'|'legal'|'all'}){
 const {data,error,retry}=usePlatformInfo(role);
 return <div className="cw-platform-info">{error?<p role="alert">{error} <button type="button" onClick={retry}>Retry</button></p>:!data?<p role="status">Loading platform information…</p>:<>
 {mode!=='legal'&&<section><h3>Contact CHAIWALA</h3>
 {data.general.support_email&&<p>Email: <a href={'mailto:'+data.general.support_email}>{data.general.support_email}</a></p>}
 {data.general.support_phone&&<p>Phone: <a href={'tel:'+data.general.support_phone.replace(/[^+0-9]/g,'')}>{data.general.support_phone}</a></p>}
 {data.general.support_hours&&<p>Support hours: {data.general.support_hours}</p>}
 {!data.general.support_email&&!data.general.support_phone&&!data.general.support_hours&&<p>Contact details are not published yet. You can use the existing support ticket system.</p>}</section>}
 {mode!=='contact'&&<section><h3>Legal documents</h3>{documents.map(([key,label])=><details key={key}><summary>{label}</summary><div className="cw-platform-document">{data.general[key]||'This document has not been published yet.'}</div></details>)}</section>}
 </>}</div>
}
