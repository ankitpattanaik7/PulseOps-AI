import {lazy,Suspense} from 'react';
import {BrowserRouter,Navigate,Route,Routes} from 'react-router-dom';
import {useAuth} from './lib/auth';
import Layout from './components/Layout';
import {Loading} from './components/common';
import Login from './pages/Login';
const Overview=lazy(()=>import('./pages/Overview'));
const Infrastructure=lazy(()=>import('./pages/Infrastructure'));
const Monitoring=lazy(()=>import('./pages/Monitoring'));
const Predictions=lazy(()=>import('./pages/Predictions'));
const Anomalies=lazy(()=>import('./pages/Anomalies'));
const Incidents=lazy(()=>import('./pages/Incidents'));
const RootCause=lazy(()=>import('./pages/RootCause'));
const Assistant=lazy(()=>import('./pages/Assistant'));
const Models=lazy(()=>import('./pages/Models'));
const Analytics=lazy(()=>import('./pages/Analytics'));
const Settings=lazy(()=>import('./pages/Settings'));
export default function App(){const {user,loading}=useAuth();if(loading)return <div className="boot-screen"><Loading/></div>;if(!user)return <Login/>;return <BrowserRouter><Suspense fallback={<Loading/>}><Routes><Route element={<Layout/>}><Route index element={<Overview/>}/><Route path="infrastructure" element={<Infrastructure/>}/><Route path="monitoring" element={<Monitoring/>}/><Route path="predictions" element={<Predictions/>}/><Route path="anomalies" element={<Anomalies/>}/><Route path="incidents" element={<Incidents/>}/><Route path="root-cause" element={<RootCause/>}/><Route path="assistant" element={<Assistant/>}/><Route path="models" element={<Models/>}/><Route path="analytics" element={<Analytics/>}/><Route path="settings" element={<Settings/>}/><Route path="*" element={<Navigate to="/" replace/>}/></Route></Routes></Suspense></BrowserRouter>}
