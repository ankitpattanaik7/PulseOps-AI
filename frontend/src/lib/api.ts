import { useQuery } from '@tanstack/react-query';
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');
const apiUrl = (path: string) => `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
export const token = () => sessionStorage.getItem('pulseops-token');
export async function api<T>(path:string, options:RequestInit = {}):Promise<T> {
  const response = await fetch(apiUrl(path), {...options,headers:{'Content-Type':'application/json',...(token()?{Authorization:`Bearer ${token()}`} : {}),...options.headers}});
  if (!response.ok) {
    const body = await response.json().catch(()=>({detail:'Unable to reach the server'}));
    if(response.status === 401 && !path.includes('/auth/login') && !path.includes('/auth/register')) {sessionStorage.removeItem('pulseops-token');window.dispatchEvent(new Event('pulseops:unauthorized'));}
    throw new Error(typeof body.detail === 'string' ? body.detail : Array.isArray(body.detail) ? body.detail.map((e:{msg:string})=>e.msg).join('; ') : `Request failed (${response.status})`);
  }
  return response.json();
}
export const post = <T,>(path:string, body:unknown) => api<T>(path,{method:'POST',body:JSON.stringify(body)});
export const patch = <T,>(path:string, body:unknown) => api<T>(path,{method:'PATCH',body:JSON.stringify(body)});
export function useApi<T>(path:string, interval:number|false=10000, enabled=true) {return useQuery<T>({queryKey:[path],queryFn:()=>api<T>(path),refetchInterval:interval,retry:1,enabled});}
export async function exportCsv(service?:string) {
  const response = await fetch(apiUrl(`/api/export/telemetry.csv${service?`?service_id=${encodeURIComponent(service)}`:''}`),{headers:{Authorization:`Bearer ${token()}`}});
  if(!response.ok) throw new Error('CSV export failed');
  const url=URL.createObjectURL(await response.blob()); const a=document.createElement('a');a.href=url;a.download='pulseops-telemetry.csv';a.click();URL.revokeObjectURL(url);
}
