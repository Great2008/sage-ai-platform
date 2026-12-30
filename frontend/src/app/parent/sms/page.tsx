"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { sageApiFetch } from "@/lib/api";

type School={institution_id:string;name:string;child_count:number};
type Preference={child_auth_user_id:string;full_name:string;phone_number:string;event_type:"arrived"|"departed";consented_at:string;withdrawn_at:string|null;enabled:boolean};
type Child={auth_user_id:string;full_name:string};

export default function ParentSmsPage(){
  const [schools,setSchools]=useState<School[]>([]);
  const [schoolId,setSchoolId]=useState("");
  const [preferences,setPreferences]=useState<Preference[]>([]);
  const [children,setChildren]=useState<Child[]>([]);
  const [phone,setPhone]=useState("");
  const [code,setCode]=useState("");
  const [arrival,setArrival]=useState(true);
  const [departure,setDeparture]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [codeSent,setCodeSent]=useState(false);

  const loadSchools=useCallback(async()=>{
    try{
      const result=await sageApiFetch<{schools:School[]}>("/api/v1/parent/sms-schools");
      setSchools(result.schools);
      if(result.schools.length)setSchoolId(current=>current||result.schools[0].institution_id);
    }catch(e){setError(e instanceof Error?e.message:"Could not load linked schools.");}
  },[]);
  const loadPreferences=useCallback(async(id:string)=>{
    if(!id)return;
    try{
      const result=await sageApiFetch<{preferences:Preference[];children:Child[]}>("/api/v1/parent/sms-preferences?institution_id="+encodeURIComponent(id));
      setPreferences(result.preferences);setChildren(result.children);
    }catch(e){setError(e instanceof Error?e.message:"Could not load SMS preferences.");}
  },[]);
  useEffect(()=>{void loadSchools();},[loadSchools]);
  useEffect(()=>{void loadPreferences(schoolId);},[schoolId,loadPreferences]);

  async function requestCode(){
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/parent/sms-phone/request",{method:"POST",body:JSON.stringify({institution_id:schoolId,phone_number:phone.trim()})});
      setCodeSent(true);setNotice("Verification code sent. It expires in five minutes.");
    }catch(e){setError(e instanceof Error?e.message:"Could not send verification code.");}
    finally{setBusy(false);}
  }
  async function confirm(){
    if(!arrival&&!departure){setError("Choose arrival and/or departure notifications.");return;}
    setBusy(true);setError("");setNotice("");
    try{
      const result=await sageApiFetch<{children_updated:number}>("/api/v1/parent/sms-phone/confirm",{method:"POST",body:JSON.stringify({institution_id:schoolId,phone_number:phone.trim(),code:code.trim(),arrival,departure})});
      setNotice("Phone verified. Your preferences were saved for "+result.children_updated+" linked child(ren).");
      setCode("");setCodeSent(false);await loadPreferences(schoolId);
    }catch(e){setError(e instanceof Error?e.message:"Could not verify phone number.");}
    finally{setBusy(false);}
  }
  async function withdraw(event:"arrived"|"departed"){
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/parent/sms-preferences/withdraw",{method:"POST",body:JSON.stringify({institution_id:schoolId,arrival:event==="arrived",departure:event==="departed"})});
      setNotice((event==="arrived"?"Arrival":"Departure")+" SMS consent withdrawn for this school.");
      await loadPreferences(schoolId);
    }catch(e){setError(e instanceof Error?e.message:"Could not withdraw consent.");}
    finally{setBusy(false);}
  }

  const selectedSchool=schools.find(s=>s.institution_id===schoolId);
  return <AppShell title="Parent SMS Preferences">
    <main style={{maxWidth:820,margin:"0 auto",padding:"12px 0 48px"}}>
      <header style={{marginBottom:20}}>
        <p style={{color:"#6b4b8e",fontSize:12,fontWeight:800,letterSpacing:1}}>FAMILY NOTIFICATIONS</p>
        <h1 style={{color:"#2b2035",fontSize:28,margin:"7px 0"}}>Arrival & departure SMS</h1>
        <p style={muted}>Verify your own mobile number and choose which school updates you want to receive for your linked children. You can withdraw consent at any time.</p>
      </header>
      {error&&<p role="alert" style={failure}>{error}</p>}
      {notice&&<p role="status" style={success}>{notice}</p>}
      <section style={panel}>
        <h2 style={heading}>School</h2>
        <select style={input} value={schoolId} onChange={e=>{setSchoolId(e.target.value);setCodeSent(false);setCode("");}}>
          {schools.map(s=><option key={s.institution_id} value={s.institution_id}>{s.name} ({s.child_count} child{ s.child_count===1?"":"ren"})</option>)}
        </select>
        {!schools.length&&<p style={muted}>No active school links are currently connected to your READS account.</p>}
      </section>
      {selectedSchool&&<section style={panel}>
        <h2 style={heading}>Verify your mobile number</h2>
        <p style={muted}>We send a one-time code to confirm that you control this Nigerian mobile number. The school wallet is charged one SMS unit for this verification message.</p>
        <label style={field}>Mobile number<input style={input} value={phone} onChange={e=>{setPhone(e.target.value);setCodeSent(false);setCode("");}} placeholder="+2348012345678" autoComplete="tel"/></label>
        {!codeSent?<button type="button" style={primary} disabled={busy||phone.trim().length<10} onClick={()=>void requestCode()}>{busy?"Sending…":"Send verification code"}</button>:<>
          <label style={field}>Six-digit code<input style={input} inputMode="numeric" maxLength={6} value={code} onChange={e=>setCode(e.target.value.replace(/\D/g,""))} placeholder="123456"/></label>
          <div style={checks}>
            <label><input type="checkbox" checked={arrival} onChange={e=>setArrival(e.target.checked)}/> Arrival notifications</label>
            <label><input type="checkbox" checked={departure} onChange={e=>setDeparture(e.target.checked)}/> Departure notifications</label>
          </div>
          <button type="button" style={primary} disabled={busy||code.length!==6} onClick={()=>void confirm()}>{busy?"Verifying…":"Verify number & save consent"}</button>
        </>}
      </section>}
      {selectedSchool&&<section style={panel}>
        <h2 style={heading}>Your linked children</h2>
        {children.map(child=><p key={child.auth_user_id} style={muted}>{child.full_name}</p>)}
        <h2 style={heading}>Current preferences</h2>
        {preferences.length?preferences.map(item=><div key={item.child_auth_user_id+item.event_type} style={row}>
          <div><strong style={{color:"#30243b"}}>{item.full_name}</strong><p style={muted}>{item.event_type==="arrived"?"Arrival SMS":"Departure SMS"} · {item.phone_number}</p></div>
          <span style={item.enabled?active:inactive}>{item.enabled?"Consented":"Not active"}</span>
        </div>):<p style={muted}>No SMS preferences have been recorded for this school yet.</p>}
        <div style={checks}>
          <button type="button" style={secondary} disabled={busy||!preferences.some(p=>p.event_type==="arrived"&&p.enabled)} onClick={()=>void withdraw("arrived")}>Withdraw arrival consent</button>
          <button type="button" style={secondary} disabled={busy||!preferences.some(p=>p.event_type==="departed"&&p.enabled)} onClick={()=>void withdraw("departed")}>Withdraw departure consent</button>
        </div>
      </section>}
      <p style={muted}>SMS delivery is subject to the school's notification settings and available prepaid SMS units. Parent phone verification also uses one unit from the school's SMS wallet.</p>
    </main>
  </AppShell>;
}

const panel:React.CSSProperties={background:"#fff",border:"1px solid #e9e3ee",borderRadius:14,padding:20,marginBottom:16,display:"grid",gap:14};
const heading:React.CSSProperties={color:"#30243b",fontSize:18,margin:0};
const muted:React.CSSProperties={color:"#6b6472",fontSize:13,lineHeight:1.6,margin:"4px 0"};
const field:React.CSSProperties={display:"grid",gap:6,color:"#51475b",fontSize:13,fontWeight:600};
const input:React.CSSProperties={padding:11,border:"1px solid #ded6e5",borderRadius:8,color:"#30243b",background:"#fff",width:"100%"};
const checks:React.CSSProperties={display:"flex",gap:18,flexWrap:"wrap",color:"#51475b",fontSize:14,alignItems:"center"};
const row:React.CSSProperties={display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,padding:"10px 0",borderTop:"1px solid #eee9f2"};
const primary:React.CSSProperties={padding:"11px 16px",border:0,borderRadius:8,background:"#593d72",color:"#fff",fontWeight:700,cursor:"pointer",width:"fit-content"};
const secondary:React.CSSProperties={padding:"9px 12px",border:"1px solid #ded6e5",borderRadius:8,background:"#fff",color:"#49385a",cursor:"pointer"};
const active:React.CSSProperties={fontSize:12,fontWeight:700,color:"#176b40",background:"#edf7f0",padding:"5px 9px",borderRadius:20};
const inactive:React.CSSProperties={fontSize:12,fontWeight:700,color:"#7b6a50",background:"#f7f2e8",padding:"5px 9px",borderRadius:20};
const success:React.CSSProperties={background:"#edf7f0",color:"#176b40",padding:13,borderRadius:10};
const failure:React.CSSProperties={background:"#fff0f0",color:"#a23b3b",padding:13,borderRadius:10};
