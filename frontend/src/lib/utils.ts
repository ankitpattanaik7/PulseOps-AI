import {clsx, type ClassValue} from 'clsx';
import {twMerge} from 'tailwind-merge';
export const cn=(...inputs:ClassValue[])=>twMerge(clsx(inputs));
export const pct=(value:number|null|undefined,digits=1)=>value==null?'—':`${(value*100).toFixed(digits)}%`;
export const number=(value:number|null|undefined,digits=0)=>value==null?'—':value.toLocaleString(undefined,{maximumFractionDigits:digits});
export const time=(value:string)=>new Date(value).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'});
export const date=(value:string)=>new Date(value).toLocaleString([],{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
export const label=(value:string)=>value.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());
export const shortName=(value:string)=>({authentication:'Auth service',payments:'Payment service',orders:'Order service',inventory:'Inventory service'}[value]||value);
