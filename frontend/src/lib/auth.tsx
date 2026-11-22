import {createContext,useContext,useEffect,useState,type ReactNode} from 'react';
import {useQueryClient} from '@tanstack/react-query';
import {api,post,token} from './api';
import type {User} from './types';
type Auth={user:User|null;loading:boolean;login:(email:string,password:string,name?:string)=>Promise<void>;logout:()=>Promise<void>;setUser:(user:User)=>void};
const Context=createContext<Auth|null>(null);
export function AuthProvider({children}:{children:ReactNode}){
 const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(true);const client=useQueryClient();
 useEffect(()=>{if(token())api<User>('/api/auth/me').then(setUser).catch(()=>sessionStorage.removeItem('pulseops-token')).finally(()=>setLoading(false));else setLoading(false);const clear=()=>{setUser(null);client.clear()};window.addEventListener('pulseops:unauthorized',clear);return()=>window.removeEventListener('pulseops:unauthorized',clear)},[client]);
 async function login(email:string,password:string,name?:string){const result=await post<{access_token:string;user:User}>(`/api/auth/${name?'register':'login'}`,{email,password,...(name?{name}:{})});sessionStorage.setItem('pulseops-token',result.access_token);setUser(result.user);client.clear();}
 async function logout(){await post('/api/auth/logout',{});sessionStorage.removeItem('pulseops-token');setUser(null);client.clear();}
 return <Context.Provider value={{user,loading,login,logout,setUser}}>{children}</Context.Provider>
}
export function useAuth(){const context=useContext(Context);if(!context)throw new Error('AuthProvider required');return context;}
