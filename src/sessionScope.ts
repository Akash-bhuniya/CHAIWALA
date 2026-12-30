export function scopedApi(url:string):string {
 return /^\/admin(?:\/|$)/.test(window.location.pathname) && url.startsWith('/api/') && !url.startsWith('/api/admin-session/') ? '/api/admin-session/'+url.slice(5) : url;
}
export function scopedFetch(url:string, options?:RequestInit){return fetch(scopedApi(url),options).then(r=>{if(r.status===503)window.dispatchEvent(new Event("cw-maintenance"));return r;});}
