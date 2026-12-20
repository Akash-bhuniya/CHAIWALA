export type Role='Public'|'Chaiwala'|'Admin';
export type AuthRoute={role:Role;page:'welcome'|'intro'|'form';register:boolean;slide:number};
export function readAuthRoute(path:string):AuthRoute {
 const p=path.replace(/\/+$/,'')||'/';
 const role:Role=/^\/admin(?:\/|$)/.test(p)?'Admin':/^\/business(?:\/|$)/.test(p)?'Chaiwala':'Public';
 const intro=p.match(/^\/onboarding\/([1-4])$/);
 return {role,page:role==='Admin'?'form':intro?'intro':p==='/'?'welcome':'form',register:role!=='Admin'&&p.endsWith('/register'),slide:intro?Number(intro[1])-1:0};
}
export function authPath(role:Role,register=false){return role==='Admin'?'/admin/login':(role==='Chaiwala'?'/business':'')+(register?'/register':'/login');}
export function dashboardPath(role:Role){return role==='Admin'?'/admin/dashboard':role==='Chaiwala'?'/business/dashboard':'/adda';}
