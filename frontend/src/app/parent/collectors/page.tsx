"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { sageApiFetch } from "@/lib/api";

type School={institution_id:string;name:string;child_count:number};
type Child={auth_user_id:string;full_name:string};
type Collector={authorization_id:string;child_auth_user_id:string;child_name:string;collector_name:string;collector_reads_user_id:string|null;valid_from:string;valid_until:string;max_uses:number;uses:number;status:string;created_at:string};

function localDateTime(value:Date){
  return new Date(value.getTime()-value.getTimezoneOffset()*60000).toISOString().slice(0,16);
}

export default function ParentCollectorsPage(){
  const [schools,setSchools]=useState<School[]>([]);
  const [schoolId,setSchoolId]=useState("");
  const [children,setChildren]=useState<Child[]>([]);
  const [collectors,setCollectors]=useState<Collector[]>([]);
  const [childId,setChildId]=useState("");
  const [collectorReadsId,setCollectorReadsId]=useState("");
  const [validUntil,setValidUntil]=useState("");
  const [dateBounds,setDateBounds]=useState<{min:string;max:string}|null>(null);
  const [maxUses,setMaxUses]=useState("1");
  const [newCredential,setNewCredential]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");

  const loadSchools=useCallback(async()=>{
    try{
      const result=await sageApiFetch<{schools:School[]}>("/api/v1/parent/sms-schools");
      setSchools(result.schools);
      if(result.schools.length)setSchoolId(current=>current||result.schools[0].institution_id);
    }catch(e){setError(e instanceof Error?e.message:"Could not load linked schools.");}
  },[]);
  const loadSchoolData=useCallback(async(id:string)=>{
    if(!id)return;
    try{
      const [childResult,collectorResult]=await Promise.all([
        sageApiFetch<{children:Child[]}>("/api/v1/parent/collector-options?institution_id="+encodeURIComponent(id)),
        sageApiFetch<{authorisations:Collector[]}>("/api/v1/parent/collectors?institution_id="+encodeURIComponent(id)),
      ]);
      setChildren(childResult.children);setCollectors(collectorResult.authorisations);
      setChildId(current=>childResult.children.some(c=>c.auth_user_id===current)?current:(childResult.children[0]?.auth_user_id||""));
    }catch(e){setError(e instanceof Error?e.message:"Could not load collector authorisations.");}
  },[]);
  useEffect(()=>{
    const now=new Date();
    setDateBounds({min:localDateTime(now),max:localDateTime(new Date(now.getTime()+30*24*60*60*1000))});
    setValidUntil(localDateTime(new Date(now.getTime()+24*60*60*1000)));
  },[]);
  useEffect(()=>{void loadSchools();},[loadSchools]);
  useEffect(()=>{void loadSchoolData(schoolId);},[schoolId,loadSchoolData]);

  async function requestCollector(){
    if(!schoolId||!childId){setError("Select the school and child first.");return;}
    if(!/^RDS-[A-F0-9]{10}$/.test(collectorReadsId.trim().toUpperCase())){setError("Enter the collector's valid READS User ID.");return;}
    const expiry=new Date(validUntil);
    if(Number.isNaN(expiry.getTime())||expiry<=new Date()){setError("Choose a future expiry date and time.");return;}
    setBusy(true);setError("");setNotice("");setNewCredential("");
    try{
      const result=await sageApiFetch<{authorization_id:string;collector_credential:string}>("/api/v1/parent/collectors",{
        method:"POST",body:JSON.stringify({institution_id:schoolId,child_auth_user_id:childId,
          collector_reads_user_id:collectorReadsId.trim().toUpperCase(),valid_until:expiry.toISOString(),max_uses:Number(maxUses)}),
      });
      setNewCredential(result.collector_credential);
      setCollectorReadsId("");
      setNotice("Request submitted. The school must approve it before the collector can use it.");
      await loadSchoolData(schoolId);
    }catch(e){setError(e instanceof Error?e.message:"Could not submit collector authorisation.");}
    finally{setBusy(false);}
  }

  async function revoke(item:Collector){
    if(!window.confirm("Revoke this collector authorisation for "+item.child_name+"?"))return;
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/parent/collectors/"+item.authorization_id+"/revoke",{
        method:"POST",body:JSON.stringify({institution_id:schoolId}),
      });
      setNotice("Collector authorisation revoked.");await loadSchoolData(schoolId);
    }catch(e){setError(e instanceof Error?e.message:"Could not revoke collector authorisation.");}
    finally{setBusy(false);}
  }

  const selectedSchool=schools.find(s=>s.institution_id===schoolId);
  return <AppShell title="Child Collector Authorisations">
    <main style={{maxWidth:860,margin:"0 auto",padding:"12px 0 48px"}}>
      <header style={{marginBottom:20}}>
        <p style={{color:"#6b4b8e",fontSize:12,fontWeight:800,letterSpacing:1}}>CHILD PICKUP SAFEGUARDING</p>
        <h1 style={{color:"#2b2035",fontSize:28,margin:"7px 0"}}>Authorise a child collector</h1>
        <p style={muted}>Create a temporary, child-specific pickup credential for someone with a READS identity. The school must approve it before it can be used.</p>
      </header>
      {error&&<p role="alert" style={failure}>{error}</p>}
      {notice&&<p role="status" style={success}>{notice}</p>}
      {newCredential&&<section style={credentialPanel}>
        <strong>Collector credential — shown once</strong>
        <p style={muted}>Share this credential privately with the named collector. They must present it with the child's READS User ID. If it is lost, revoke this authorisation and create a new one.</p>
        <code style={credential}>{newCredential}</code>
        <button type="button" style={primary} onClick={()=>void navigator.clipboard.writeText(newCredential)}>Copy collector credential</button>
      </section>}
      <section style={panel}>
        <h2 style={heading}>New authorisation</h2>
        <label style={field}>School<select style={input} value={schoolId} onChange={e=>setSchoolId(e.target.value)}>{schools.map(s=><option key={s.institution_id} value={s.institution_id}>{s.name}</option>)}</select></label>
        {selectedSchool&&<p style={muted}>{selectedSchool.child_count} linked child(ren) at this school.</p>}
        <label style={field}>Child<select style={input} value={childId} onChange={e=>setChildId(e.target.value)}>{children.map(child=><option key={child.auth_user_id} value={child.auth_user_id}>{child.full_name}</option>)}</select></label>
        <label style={field}>Collector's READS User ID<input style={input} value={collectorReadsId} onChange={e=>setCollectorReadsId(e.target.value.toUpperCase())} placeholder="RDS-XXXXXXXXXX" autoCapitalize="characters"/></label>
        <div style={fields}>
          <label style={field}>Valid until<input type="datetime-local" style={input} value={validUntil} min={dateBounds?.min} max={dateBounds?.max} onChange={e=>setValidUntil(e.target.value)}/></label>
          <label style={field}>Maximum handovers<select style={input} value={maxUses} onChange={e=>setMaxUses(e.target.value)}>{[1,2,3,5,10,20].map(n=><option key={n} value={n}>{n}</option>)}</select></label>
        </div>
        <button type="button" disabled={busy||!schoolId||!childId||!collectorReadsId.trim()} onClick={()=>void requestCollector()} style={primary}>{busy?"Submitting…":"Request school approval"}</button>
      </section>
      <section style={panel}>
        <h2 style={heading}>Existing collector authorisations</h2>
        {collectors.length?collectors.map(item=><article key={item.authorization_id} style={row}>
          <div><strong style={{color:"#30243b"}}>{item.collector_name}</strong><p style={muted}>For {item.child_name} · {item.collector_reads_user_id||"READS collector"}</p><small style={muted}>{new Date(item.valid_from).toLocaleString()} – {new Date(item.valid_until).toLocaleString()} · {item.uses}/{item.max_uses} handovers · {item.status.replace("_"," ")}</small></div>
          {["pending_school","active"].includes(item.status)&&<button type="button" disabled={busy} style={danger} onClick={()=>void revoke(item)}>Revoke</button>}
        </article>):<p style={muted}>No collector authorisations have been requested for this school.</p>}
      </section>
      <p style={muted}>Authorisations expire within 30 days and are limited to the selected child, school and number of handovers. The school can reject or revoke an authorisation at any time.</p>
    </main>
  </AppShell>;
}

const panel:React.CSSProperties={background:"#fff",border:"1px solid #e9e3ee",borderRadius:14,padding:20,marginBottom:16,display:"grid",gap:14};
const credentialPanel:React.CSSProperties={...panel,background:"#f7f4fa",borderColor:"#d9cce5"};
const heading:React.CSSProperties={color:"#30243b",fontSize:18,margin:0};
const muted:React.CSSProperties={color:"#6b6472",fontSize:13,lineHeight:1.6,margin:"4px 0"};
const field:React.CSSProperties={display:"grid",gap:6,color:"#51475b",fontSize:13,fontWeight:600};
const fields:React.CSSProperties={display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:12};
const input:React.CSSProperties={padding:11,border:"1px solid #ded6e5",borderRadius:8,color:"#30243b",background:"#fff",width:"100%"};
const primary:React.CSSProperties={padding:"10px 16px",border:0,borderRadius:8,background:"#593d72",color:"#fff",fontWeight:700,cursor:"pointer",width:"fit-content"};
const danger:React.CSSProperties={padding:"8px 12px",border:"1px solid #e8caca",borderRadius:8,background:"#fff",color:"#a23b3b",cursor:"pointer"};
const row:React.CSSProperties={display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,padding:"12px 0",borderTop:"1px solid #eee9f2"};
const credential:React.CSSProperties={display:"block",padding:12,borderRadius:8,background:"#fff",color:"#30243b",overflowWrap:"anywhere",fontSize:12};
const success:React.CSSProperties={background:"#edf7f0",color:"#176b40",padding:13,borderRadius:10};
const failure:React.CSSProperties={background:"#fff0f0",color:"#a23b3b",padding:13,borderRadius:10};
