"use client";

import { useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { sageApiFetch } from "@/lib/api";
import { ShieldCheck, UserCheck } from "lucide-react";

type Child = {user_id:string;full_name:string;reads_user_id:string|null;pickup_challenge_id:string|null};
type ParentVerification = {verified:boolean;full_name:string;category:string;children:Child[]};
type CollectorVerification = {verified:boolean;authorization_id:string;challenge_id:string;collector_name:string;child_user_id:string;child_name:string;uses_remaining:number};

export default function PickupPage(){
  const [method,setMethod]=useState<"pin"|"qr">("pin");
  const [parentUserId,setParentUserId]=useState("");
  const [parentPin,setParentPin]=useState("");
  const [parentQr,setParentQr]=useState("");
  const [parent,setParent]=useState<ParentVerification|null>(null);
  const [selectedChild,setSelectedChild]=useState("");
  const [collectorCredential,setCollectorCredential]=useState("");
  const [childReadsId,setChildReadsId]=useState("");
  const [collector,setCollector]=useState<CollectorVerification|null>(null);
  const [temporaryStaffCredential,setTemporaryStaffCredential]=useState("");
  const [temporaryStaffService,setTemporaryStaffService]=useState("attendance");
  const [temporaryStaffResult,setTemporaryStaffResult]=useState<{name:string;service_code:string;uses_remaining:number|null;credential_status:string}|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");

  async function verifyParent(){
    setBusy(true);setError("");setNotice("");setParent(null);setSelectedChild("");
    try{
      const result=method==="pin"
        ? await sageApiFetch<ParentVerification>("/api/v1/identity/verify-pin",{method:"POST",body:JSON.stringify({user_id:parentUserId.trim().toUpperCase(),pin:parentPin,service_code:"child_pickup"})})
        : await sageApiFetch<ParentVerification>("/api/v1/identity/verify-qr",{method:"POST",body:JSON.stringify({qr_token:parentQr.trim(),service_code:"child_pickup"})});
      setParent(result);setParentPin("");setParentUserId("");setParentQr("");
    }catch(e){setError(e instanceof Error?e.message:"Could not verify parent identity.");}
    finally{setBusy(false);}
  }

  async function confirmParentHandover(){
    const child=parent?.children.find(x=>x.user_id===selectedChild);
    if(!child?.pickup_challenge_id){setError("Select a child and verify the parent again.");return;}
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/identity/confirm-pickup",{method:"POST",body:JSON.stringify({challenge_id:child.pickup_challenge_id,authorization_id:null,confirmed:true})});
      setNotice("Parent identity verified and child handover recorded.");setParent(null);setSelectedChild("");
    }catch(e){setError(e instanceof Error?e.message:"Could not confirm handover.");}
    finally{setBusy(false);}
  }

  async function verifyCollector(){
    setBusy(true);setError("");setNotice("");setCollector(null);
    try{
      const result=await sageApiFetch<CollectorVerification>("/api/v1/identity/verify-collector",{method:"POST",body:JSON.stringify({credential:collectorCredential.trim(),child_reads_user_id:childReadsId.trim().toUpperCase()})});
      setCollector(result);setCollectorCredential("");setChildReadsId("");
    }catch(e){setError(e instanceof Error?e.message:"Could not verify collector credential.");}
    finally{setBusy(false);}
  }

  async function verifyTemporaryStaff(){
    setBusy(true);setError("");setNotice("");setTemporaryStaffResult(null);
    try{
      const result=await sageApiFetch<{verified:boolean;name:string;service_code:string;uses_remaining:number|null;credential_status:string}>("/api/v1/identity/verify-temporary-staff",{method:"POST",body:JSON.stringify({credential:temporaryStaffCredential.trim(),service_code:temporaryStaffService})});
      setTemporaryStaffResult(result);setTemporaryStaffCredential("");
    }catch(e){setError(e instanceof Error?e.message:"Could not verify temporary staff credential.");}
    finally{setBusy(false);}
  }

  async function confirmCollectorHandover(){
    if(!collector)return;
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/identity/confirm-pickup",{method:"POST",body:JSON.stringify({authorization_id:collector.authorization_id,challenge_id:collector.challenge_id,confirmed:true})});
      setNotice("Authorised collector verified. Child handover has been confirmed and logged.");setCollector(null);
    }catch(e){setError(e instanceof Error?e.message:"Could not confirm handover.");}
    finally{setBusy(false);}
  }

  return <AppShell title="Child Pickup Verification">
    <main style={{maxWidth:850,margin:"0 auto",padding:"12px 0 48px"}}>
      <header style={{marginBottom:22}}>
        <p style={{color:"#6b4b8e",fontSize:12,fontWeight:800,letterSpacing:1}}>SAFEGUARDING</p>
        <h1 style={{color:"#2b2035",fontSize:29,margin:"7px 0"}}>Child pickup verification</h1>
        <p style={muted}>Verify the parent or an approved temporary collector. A successful identity check is not a handover: staff must explicitly confirm the child’s release.</p>
      </header>
      {notice&&<p role="status" style={success}>{notice}</p>}
      {error&&<p role="alert" style={failure}>{error}</p>}
      <section style={panel}>
        <h2 style={heading}><UserCheck size={19}/> Parent or guardian pickup</h2>
        <p style={muted}>The parent may present the family QR card or enter their READS User ID and PIN privately.</p>
        <div style={fields}>
          <label style={field}>Verification method<select style={input} value={method} onChange={e=>setMethod(e.target.value as "pin"|"qr")}><option value="pin">READS User ID + PIN</option><option value="qr">Family QR credential</option></select></label>
          {method==="pin"?<>
            <label style={field}>Parent READS User ID<input style={input} value={parentUserId} onChange={e=>setParentUserId(e.target.value.toUpperCase())} placeholder="RDS-XXXXXXXXXX"/></label>
            <label style={field}>Parent PIN<input style={input} type="password" inputMode="numeric" autoComplete="off" value={parentPin} onChange={e=>setParentPin(e.target.value.replace(/\D/g,"").slice(0,12))} placeholder="Enter PIN privately"/></label>
          </>:<label style={field}>Family QR credential<input style={input} value={parentQr} onChange={e=>setParentQr(e.target.value)} placeholder="Scan or enter QR credential"/></label>}
        </div>
        <button type="button" disabled={busy||(method==="pin"&&(!parentUserId.trim()||parentPin.length<6))||(method==="qr"&&!parentQr.trim())} onClick={()=>void verifyParent()} style={primary}>{busy?"Verifying…":"Verify parent"}</button>
        {parent&&<div style={verified}>
          <strong>Parent verified: {parent.full_name}</strong>
          <label style={{...field,marginTop:12}}>Select child to release<select style={input} value={selectedChild} onChange={e=>setSelectedChild(e.target.value)}><option value="">Choose an authorised child…</option>{parent.children.map(child=><option key={child.user_id} value={child.user_id}>{child.full_name}{child.reads_user_id?" · "+child.reads_user_id:""}</option>)}</select></label>
          <button type="button" disabled={busy||!selectedChild} onClick={()=>void confirmParentHandover()} style={primary}>Confirm parent handover</button>
          <p style={muted}>This confirmation is valid for two minutes and can be used once by the verifying staff member.</p>
        </div>}
      </section>

      <section style={panel}>
        <section style={panel}>
        <h2 style={heading}>Temporary staff access</h2>
        <p style={muted}>Verify a school-issued temporary staff credential against the selected service. The credential's expiry, permissions and use limit are enforced automatically.</p>
        <div style={fields}>
          <label style={field}>Service<select style={input} value={temporaryStaffService} onChange={e=>setTemporaryStaffService(e.target.value)}>{["attendance","library","examinations","facilities","learning_resources","school_activities"].map(code=><option key={code} value={code}>{code.replaceAll("_"," ")}</option>)}</select></label>
          <label style={field}>Temporary staff credential<input style={input} value={temporaryStaffCredential} onChange={e=>setTemporaryStaffCredential(e.target.value)} placeholder="Paste or scan credential"/></label>
        </div>
        <button type="button" disabled={busy||temporaryStaffCredential.trim().length<32} onClick={()=>void verifyTemporaryStaff()} style={primary}>Verify temporary staff</button>
        {temporaryStaffResult&&<div style={verified}><strong>Temporary staff verified: {temporaryStaffResult.name}</strong><p style={{margin:"6px 0"}}>Service: {temporaryStaffResult.service_code.replaceAll("_"," ")} · Uses remaining: {temporaryStaffResult.uses_remaining??"unlimited"} · {temporaryStaffResult.credential_status}</p></div>}
      </section>

        <h2 style={heading}><ShieldCheck size={19}/> Approved temporary child collector</h2>
        <p style={muted}>The collector presents the one-time credential shared by the parent. Enter the child’s READS User ID to ensure the credential is being used for the correct child.</p>
        <div style={fields}>
          <label style={field}>Child READS User ID<input style={input} value={childReadsId} onChange={e=>setChildReadsId(e.target.value.toUpperCase())} placeholder="RDS-XXXXXXXXXX"/></label>
          <label style={field}>Temporary collector credential<input style={input} value={collectorCredential} onChange={e=>setCollectorCredential(e.target.value)} placeholder="Paste or scan temporary credential"/></label>
        </div>
        <button type="button" disabled={busy||!childReadsId.trim()||collectorCredential.trim().length<32} onClick={()=>void verifyCollector()} style={primary}>{busy?"Verifying…":"Verify collector"}</button>
        {collector&&<div style={verified}>
          <strong>Collector verified: {collector.collector_name}</strong>
          <p style={{margin:"6px 0"}}>Child: {collector.child_name} · {collector.uses_remaining} collection(s) available before this handover.</p>
          <p style={muted}>Check the collector and child in person before confirming.</p>
          <button type="button" disabled={busy} onClick={()=>void confirmCollectorHandover()} style={primary}>Confirm child handover</button>
        </div>}
      </section>
    </main>
  </AppShell>;
}

const panel:React.CSSProperties={background:"#fff",border:"1px solid #e9e3ee",borderRadius:14,padding:20,marginBottom:16};
const heading:React.CSSProperties={display:"flex",alignItems:"center",gap:9,color:"#30243b",fontSize:18,margin:"0 0 12px"};
const muted:React.CSSProperties={color:"#6b6472",fontSize:13,lineHeight:1.6};
const fields:React.CSSProperties={display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:12,margin:"14px 0"};
const field:React.CSSProperties={display:"grid",gap:6,color:"#51475b",fontSize:13,fontWeight:600};
const input:React.CSSProperties={padding:11,border:"1px solid #ded6e5",borderRadius:8,color:"#30243b",background:"#fff"};
const primary:React.CSSProperties={padding:"10px 16px",border:0,borderRadius:8,background:"#593d72",color:"#fff",fontWeight:700,cursor:"pointer"};
const verified:React.CSSProperties={marginTop:14,padding:14,background:"#edf7f0",borderRadius:10,color:"#176b40"};
const success:React.CSSProperties={background:"#edf7f0",color:"#176b40",padding:13,borderRadius:10};
const failure:React.CSSProperties={background:"#fff0f0",color:"#a23b3b",padding:13,borderRadius:10};
