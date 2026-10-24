import {Link,NavLink,Outlet} from 'react-router';
import type {ReactNode} from 'react';
import {ArrowLeft,ArrowUpRight,Store,ShieldCheck,UserRound} from 'lucide-react';
export type NavItem={label:string;to:string};
export function WorkspaceLayout({type,title,description,nav}:{type:'customer'|'seller'|'admin';title:string;description:string;nav:NavItem[]}){
 const Icon=type==='seller'?Store:type==='admin'?ShieldCheck:UserRound;
 return <div className={`workspace workspace-${type}`}><div className="workspace-width"><div className="workspace-bar"><Link to="/"><ArrowLeft size={15}/> Về NAOH Shop</Link><span>{type==='customer'?'TRUNG TÂM CÁ NHÂN':type==='seller'?'SELLER CENTER · DEMO':'ADMIN PORTAL · DEMO'}</span></div><div className="workspace-top"><span className="workspace-symbol"><Icon size={26}/></span><div><h1>{title}</h1><p>{description}</p></div><Link to="/products" className="workspace-action">Khám phá sản phẩm <ArrowUpRight size={16}/></Link></div><div className="workspace-content"><aside className="workspace-sidebar"><span className="sidebar-caption">ĐIỀU HƯỚNG</span>{nav.map(item=><NavLink end={item.to===`/${type}`||item.to==='/account'} to={item.to} key={item.to} className={({isActive})=>`workspace-nav ${isActive?'selected':''}`}>{item.label}</NavLink>)}</aside><div className="workspace-main"><Outlet/></div></div></div></div>;
}
export function PageHeading({eyebrow,title,description,action}:{eyebrow?:string;title:string;description?:string;action?:ReactNode}){return <div className="workspace-heading"><div>{eyebrow&&<span className="eyebrow">{eyebrow}</span>}<h2>{title}</h2>{description&&<p>{description}</p>}</div>{action}</div>}
export function Metric({label,value,subtitle}:{label:string;value:string|number;subtitle?:string}){return <div className="workspace-metric"><small>{label}</small><strong>{value}</strong>{subtitle&&<span>{subtitle}</span>}</div>}
export function Empty({title,detail}:{title:string;detail?:string}){return <div className="workspace-empty"><h3>{title}</h3>{detail&&<p>{detail}</p>}<Link to="/products">Khám phá sản phẩm →</Link></div>}
export function Pill({status}:{status:string}){return <span className={`workspace-pill ${['approved','published','active','visible','completed','refunded','Đã giao','Đã nhận'].includes(status)?'good':['pending','requested','processing','Chờ xác nhận'].includes(status)?'pending':'neutral'}`}>{status}</span>}
export function Field({label,children}:{label:string;children:ReactNode}){return <label className="workspace-field"><span>{label}</span>{children}</label>}
export const uid=()=>String(Date.now())+Math.random().toString(16).slice(2,6);
