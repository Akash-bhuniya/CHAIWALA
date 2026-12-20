import {useId,useState,useEffect,useRef} from 'react';
export default function KulhadMascot(){
 const id=useId();
 const [reaction,setReaction]=useState(0);
 const [active,setActive]=useState(false);
 const timer=useRef<ReturnType<typeof setTimeout>|null>(null);
 useEffect(()=>()=>{if(timer.current)clearTimeout(timer.current)},[]);
 const greetings=['Hey, chai dost!','Chai piyoge?','Welcome to the Adda!','Hii again!'];
 function greet(){if(timer.current)clearTimeout(timer.current);setReaction(n=>n+1);setActive(true);timer.current=setTimeout(()=>setActive(false),1800)}
 return <div className={"kulhad-seat"+(active?" is-happy":"")}><button type="button" className="kulhad-trigger" aria-label="Greet the kulhad mascot" onClick={greet}><svg key={reaction} className="kulhad-mascot" viewBox="0 0 200 210" aria-hidden="true" focusable="false">
 <defs><linearGradient id={id+'clay'} x1="0" y1="0" x2="1" y2=".7"><stop stopColor="#ffc17a"/><stop offset=".35" stopColor="#e58a3c"/><stop offset="1" stopColor="#a84b20"/></linearGradient><radialGradient id={id+'tea'}><stop stopColor="#dba16a"/><stop offset="1" stopColor="#945024"/></radialGradient></defs>
 <g className="kulhad-steam" fill="none" stroke="#b99079" strokeWidth="5" strokeLinecap="round"><path d="M85 48Q65 32 85 20T84 3"/><path d="M110 48Q130 30 110 13"/></g>
 <ellipse cx="100" cy="160" rx="48" ry="5" fill="#9c5429" opacity=".14"/>
 {[0,1].map(i=><g key={i} className={'kulhad-leg leg-'+i} transform={`translate(${i?117:80} 150)`}><g><path d="M0 0Q-3 16 0 32" fill="none" stroke="#a95a2b" strokeWidth="11" strokeLinecap="round"/><path d="M-6 27H6V34H-6Z" fill="#fff7e9"/><path d="M-6 32Q3 29 8 35L15 40Q17 48 5 49H-11Q-18 47-14 40Z" fill="#e97922" stroke="#a74c20" strokeWidth="1.5"/><path d="M-15 44Q0 47 15 43L15 48Q0 53-15 48Z" fill="#fff9ee"/><path d="M-5 36L5 38M-7 39L3 41" stroke="white" strokeWidth="2" strokeLinecap="round"/></g></g>)}
 <g className="kulhad-rest"><path d="M48 102Q24 120 32 147" fill="none" stroke="#a95a2b" strokeWidth="10" strokeLinecap="round"/><path d="M32 143Q20 142 17 150Q16 156 24 156L42 156Q48 151 39 146Z" fill="#fff8ec" stroke="#b78365" strokeWidth="1.5"/></g>
 <g className="kulhad-wave"><path d="M149 103Q177 99 174 73" fill="none" stroke="#a95a2b" strokeWidth="10" strokeLinecap="round"/><path d="M166 74Q157 65 161 61Q165 58 170 65L167 49Q168 43 172 47L177 59L179 44Q184 40 186 46L184 61L191 51Q197 49 196 55L190 68Q189 80 176 81Z" fill="#fff8ec" stroke="#b78365" strokeWidth="1.5"/></g>
 <path d="M43 65Q49 111 64 149Q99 168 136 149Q151 110 157 65Z" fill={`url(#${id}clay)`} stroke="#a65425" strokeWidth="1.5"/>
 <ellipse cx="100" cy="65" rx="58" ry="15" fill="#f5ac61" stroke="#b7612b" strokeWidth="2"/><ellipse cx="100" cy="65" rx="50" ry="10" fill={`url(#${id}tea)`}/><path d="M72 65Q98 56 125 65Q102 72 84 67" fill="none" stroke="#f5c28d" strokeWidth="2" opacity=".8"/>
 <path d="M52 83Q100 95 148 83M62 139Q100 151 138 139" fill="none" stroke="#f5b16b" strokeWidth="2" opacity=".6"/>
 <g fill="#fff9ed" className="kulhad-eyes"><ellipse cx="79" cy="105" rx="13" ry="16"/><ellipse cx="121" cy="105" rx="13" ry="16"/><g fill="#382016"><ellipse cx="81" cy="106" rx="7" ry="10"/><ellipse cx="119" cy="106" rx="7" ry="10"/></g><g fill="white"><circle cx="83" cy="102" r="3"/><circle cx="121" cy="102" r="3"/></g></g>
 <path d="M67 86Q78 78 88 86M111 86Q122 78 133 86" fill="none" stroke="#693315" strokeWidth="4" strokeLinecap="round"/>
 <ellipse cx="65" cy="123" rx="8" ry="4" fill="#ef6089" opacity=".7"/><ellipse cx="135" cy="123" rx="8" ry="4" fill="#ef6089" opacity=".7"/><path d="M87 124Q100 130 113 124Q109 144 100 144Q91 144 87 124Z" fill="#6a2e1d"/><path d="M93 139Q100 132 107 139Q100 146 93 139" fill="#ef8269"/>
 <g className="kulhad-cover" fill="#fff8ec" stroke="#a95a2b" strokeWidth="2"><path d="M50 132Q56 110 70 101Q81 95 89 104L90 114Q79 123 67 119L59 136Z"/><path d="M150 132Q144 110 130 101Q119 95 111 104L110 114Q121 123 133 119L141 136Z"/></g>
 </svg></button>{active&&<span className="kulhad-greeting" role="status">{greetings[(reaction-1)%greetings.length]}</span>}</div>
}
