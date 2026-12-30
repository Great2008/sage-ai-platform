"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";
import { getInstitutionMembers, type InstitutionMember } from "@/lib/institution-academics";
import { CreditCard, RefreshCw, ShieldCheck } from "lucide-react";

type Card = { id:string; auth_user_id:string; category:string; card_number:string; status:string; issued_at:string; expires_at:string|null; reads_user_id:string|null; full_name:string; institution_name:string };
type Service = { service_code:string; audience:string; enabled:boolean; policy:Record<string,unknown> };
type Branding = {display_name:string|null;logo_url:string|null;primary_color:string;accent_color:string;show_reads_user_id:boolean;show_card_number:boolean;show_expiry:boolean};
type PrintableCard = Card & {qr_svg_data_uri:string;logo_url:string|null;primary_color:string;accent_color:string;show_reads_user_id:boolean;show_card_number:boolean;show_expiry:boolean};
type CollectorRequest = {id:string;child_name:string|null;collector_name:string|null;valid_from:string;valid_until:string;max_uses:number;uses:number;status:string};
type TemporaryStaffCredential = {id:string;subject_name:string;valid_from:string;valid_until:string;max_uses:number|null;uses:number;status:string;permissions:{services?:string[]};created_at:string};
type CollectorVerification = {authorization_id:string;challenge_id:string;collector_name:string;child_user_id:string;child_reads_user_id:string;child_name:string;uses_remaining:number;valid_until:string;handover_required:boolean};
const SERVICES = [
  ["attendance","Attendance"],["library","Library"],["examinations","Examination verification"],
  ["facilities","School facilities"],["learning_resources","Learning resources"],
  ["school_activities","School activities"],["child_pickup","Child pickup (guardian + school authorisation)"],
] as const;

export default function IdCardsPage() {
  const [role,setRole]=useState<string|null>(null);
  const [students,setStudents]=useState<InstitutionMember[]>([]);
  const [staff,setStaff]=useState<InstitutionMember[]>([]);
  const [cards,setCards]=useState<Card[]>([]);
  const [printingCard,setPrintingCard]=useState<PrintableCard|null>(null);
  const [branding,setBranding]=useState<Branding>({logo_url:null,primary_color:"var(--reads-primary, #593D72)",accent_color:"var(--reads-accent, #B8A5C9)",show_reads_user_id:true,show_card_number:true,show_expiry:true});
  const [services,setServices]=useState<Service[]>([]);
  const [collectorRequests,setCollectorRequests]=useState<CollectorRequest[]>([]);
  const [temporaryCredentials,setTemporaryCredentials]=useState<TemporaryStaffCredential[]>([]);
  const [tempStaffName,setTempStaffName]=useState("");
  const [tempUntil,setTempUntil]=useState("");
  const [tempServices,setTempServices]=useState<string[]>(["attendance"]);
  const [tempMaxUses,setTempMaxUses]=useState("unlimited");
  const [tempCredential,setTempCredential]=useState("");
  const [category,setCategory]=useState<"student"|"staff">("student");
  const [memberId,setMemberId]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [issuedQr,setIssuedQr]=useState("");
  const [verifyUserId,setVerifyUserId]=useState("");
  const [verifyPin,setVerifyPin]=useState("");
  const [verifyService,setVerifyService]=useState("attendance");
  const [verification,setVerification]=useState<{full_name:string;category:string;service_code:string;children?:{user_id:string;full_name:string;reads_user_id:string|null;pickup_challenge_id?:string|null}[]}|null>(null);
  const [confirmedPickup,setConfirmedPickup]=useState<Record<string,boolean>>({});
  const [collectorCredential,setCollectorCredential]=useState("");
  const [collectorChildReadsId,setCollectorChildReadsId]=useState("");
  const [collectorVerification,setCollectorVerification]=useState<CollectorVerification|null>(null);

  const load=useCallback(async()=>{
    setError("");
    try {
      const [profile,studentResult,staffResult,cardResult,serviceResult,collectorResult,tempResult,brandingResult]=await Promise.all([
        getAuthenticatedProfile(),getInstitutionMembers("student"),getInstitutionMembers("teacher"),
        sageApiFetch<{cards:Card[]}>("/api/v1/identity/cards"),
        sageApiFetch<{services:Service[]}>("/api/v1/identity/services"),
        sageApiFetch<{requests:CollectorRequest[]}>("/api/v1/identity/collectors/pending"),
        sageApiFetch<{credentials:TemporaryStaffCredential[]}>("/api/v1/identity/temporary-staff"),
        sageApiFetch<Branding>("/api/v1/identity/card-branding"),
      ]);
      setRole(profile.role);
      setStudents(studentResult.members); setStaff(staffResult.members);
      setCards(cardResult.cards); setServices(serviceResult.services); setCollectorRequests(collectorResult.requests); setTemporaryCredentials(tempResult.credentials); setBranding(brandingResult);
    } catch(e) { setError(e instanceof Error?e.message:"Could not load ID card management."); }
  },[]);
  useEffect(()=>{void load();},[load]);

  const members=category==="student"?students:staff;
  async function issue(){
    if(!memberId)return;
    setBusy(true);setError("");setNotice("");setIssuedQr("");
    try {
      const result=await sageApiFetch<{card:{card_number:string};qr_token:string|null}>("/api/v1/identity/cards",{
        method:"POST",body:JSON.stringify({user_id:memberId,category}),
      });
      setIssuedQr(result.qr_token??"");setNotice(result.qr_token?"ID card issued. Save or print the QR credential now.":"ID card issued. Set SAGE_ID_QR_SECRET in the backend before QR credentials can be generated.");
      setMemberId("");await load();
    } catch(e){setError(e instanceof Error?e.message:"Could not issue card.");}
    finally{setBusy(false);}
  }
  async function printCard(card:Card){
    setBusy(true);setError("");
    try{
      const printData=await sageApiFetch<PrintableCard>("/api/v1/identity/cards/"+card.id+"/print-data");
      setPrintingCard(printData);
      window.setTimeout(()=>window.print(),150);
    }catch(e){setError(e instanceof Error?e.message:"Could not prepare this ID card for printing.");}
    finally{setBusy(false);}
  }

  async function saveBranding(){
    setBusy(true);setError("");setNotice("");
    try{
      const saved=await sageApiFetch<Branding>("/api/v1/identity/card-branding",{method:"PUT",body:JSON.stringify({...branding,display_name:branding.display_name?.trim()||null,logo_url:branding.logo_url?.trim()||null})});
      setBranding(saved);setNotice("School ID card branding saved.");
    }catch(e){setError(e instanceof Error?e.message:"Could not save card branding.");}
    finally{setBusy(false);}
  }

  async function changeStatus(card:Card,status:"active"|"suspended"|"revoked"){
    if(status==="revoked"&&!window.confirm("Revoke this card? It will no longer verify."))return;
    setBusy(true);setError("");setNotice("");
    try{await sageApiFetch("/api/v1/identity/cards/"+card.id+"/status",{method:"PATCH",body:JSON.stringify({status})});setNotice("Card status updated.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not update card.");}
    finally{setBusy(false);}
  }
  async function verifyCardless(){
    setBusy(true);setError("");setNotice("");setVerification(null);setConfirmedPickup({});
    try{
      const result=await sageApiFetch<{verified:boolean;full_name:string;category:string;service_code:string;children?:{user_id:string;full_name:string;reads_user_id:string|null}[]}>("/api/v1/identity/verify-pin",{
        method:"POST",body:JSON.stringify({user_id:verifyUserId.trim().toUpperCase(),pin:verifyPin,service_code:verifyService}),
      });
      setVerification(result);setVerifyPin("");setVerifyUserId("");
    }catch(e){setError(e instanceof Error?e.message:"Could not verify READS identity.");}
    finally{setBusy(false);}
  }

  async function confirmParentPickup(child:{user_id:string;full_name:string;pickup_challenge_id?:string|null}){
    if(!child.pickup_challenge_id)return;
    if(!window.confirm("Confirm that "+child.full_name+" has been safely handed over to the verified parent?"))return;
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/identity/confirm-pickup",{method:"POST",body:JSON.stringify({challenge_id:child.pickup_challenge_id,confirmed:true})});
      setConfirmedPickup(current=>({...current,[child.user_id]:true}));
      setNotice("Handover confirmed and recorded for "+child.full_name+".");
    }catch(e){setError(e instanceof Error?e.message:"Could not confirm child handover.");}
    finally{setBusy(false);}
  }

  async function verifyCollector(){
    setBusy(true);setError("");setNotice("");setCollectorVerification(null);
    try{
      const result=await sageApiFetch<CollectorVerification>("/api/v1/identity/verify-collector",{
        method:"POST",body:JSON.stringify({credential:collectorCredential.trim(),child_reads_user_id:collectorChildReadsId.trim().toUpperCase()}),
      });
      setCollectorVerification(result);setCollectorCredential("");setCollectorChildReadsId("");
    }catch(e){setError(e instanceof Error?e.message:"Could not verify collector authorisation.");}
    finally{setBusy(false);}
  }

  async function confirmCollectorHandover(){
    if(!collectorVerification)return;
    if(!window.confirm("Confirm safe handover of "+collectorVerification.child_name+" to "+collectorVerification.collector_name+"?"))return;
    setBusy(true);setError("");setNotice("");
    try{
      const result=await sageApiFetch<{handover_confirmed:boolean;uses_remaining:number;authorization_status:string}>("/api/v1/identity/confirm-pickup",{
        method:"POST",body:JSON.stringify({authorization_id:collectorVerification.authorization_id,challenge_id:collectorVerification.challenge_id,confirmed:true}),
      });
      setNotice("Handover confirmed. "+result.uses_remaining+" authorised use(s) remain.");
      setCollectorVerification(null);
    }catch(e){setError(e instanceof Error?e.message:"Could not confirm collector handover.");}
    finally{setBusy(false);}
  }

  async function issueTemporaryStaff(){
    setBusy(true);setError("");setNotice("");setTempCredential("");
    try{
      const result=await sageApiFetch<{credential:string;temporary_staff_name:string}>("/api/v1/identity/temporary-staff",{
        method:"POST",body:JSON.stringify({staff_name:tempStaffName.trim(),valid_from:new Date().toISOString(),valid_until:new Date(tempUntil).toISOString(),services:tempServices,max_uses:tempMaxUses==="unlimited"?null:Number(tempMaxUses)}),
      });
      setTempCredential(result.credential);setNotice("Temporary staff credential issued for "+result.temporary_staff_name+". Share it privately; it is shown once.");setTempStaffName("");
    }catch(e){setError(e instanceof Error?e.message:"Could not issue temporary staff credential.");}
    finally{setBusy(false);}
  }

  function toggleTempService(code:string,checked:boolean){
    setTempServices(current=>checked?[...new Set([...current,code])]:current.filter(item=>item!==code));
  }

  async function decideCollector(id:string,status:"active"|"rejected"){
    setBusy(true);setError("");setNotice("");
    try{await sageApiFetch("/api/v1/identity/collectors/"+id,{method:"PATCH",body:JSON.stringify({status})});setNotice(status==="active"?"Collector authorisation approved.":"Collector request rejected.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not update collector request.");}
    finally{setBusy(false);}
  }

  async function revokeTemporaryCredential(item:TemporaryStaffCredential){
    if(!window.confirm("Revoke the temporary credential issued to "+item.subject_name+"?"))return;
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/identity/temporary-staff/"+item.id,{method:"PATCH",body:JSON.stringify({status:"revoked"})});
      setNotice("Temporary staff credential revoked.");await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not revoke temporary staff credential.");}
    finally{setBusy(false);}
  }

  async function toggleService(service_code:string,audience:"student"|"staff"|"parent",enabled:boolean){
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/identity/services",{method:"PUT",body:JSON.stringify({service_code,audience,enabled,policy:{}})});
      setNotice("School service permissions updated.");await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not update service permissions.");}
    finally{setBusy(false);}
  }

  return <AppShell title="ID Card Management">
    <main style={{maxWidth:1050,margin:"0 auto",padding:"12px 0 48px"}}>
      <header style={{marginBottom:22}}>
        <p style={{color:"#6b4b8e",fontSize:12,fontWeight:800,letterSpacing:1}}>IDENTITY & ACCESS</p>
        <h1 style={{color:"#2b2035",fontSize:29,margin:"7px 0"}}>ID Card Management</h1>
        <p style={{color:"#6b6472",lineHeight:1.6}}>Issue and manage school cards, and control which school services accept each card category.</p>
      </header>
      {notice&&<p role="status" style={{background:"#edf7f0",color:"#176b40",padding:13,borderRadius:10}}>{notice}</p>}
      {error&&<p role="alert" style={{background:"#fff0f0",color:"#a23b3b",padding:13,borderRadius:10}}>{error}</p>}
      {role!=="institution_admin"?<p style={{color:"#6b6472"}}>Only school administrators can manage ID cards and service permissions.</p>:<>
        <section style={panel}>
          <h2 style={heading}><CreditCard size={19}/> Issue a school ID card</h2>
          <p style={muted}>Student and staff cards are issued individually. Each verified parent receives one family card automatically after KNOVA guardian and school links are synchronised.</p>
          <div style={fields}>
            <label style={field}>Card category<select value={category} onChange={e=>{setCategory(e.target.value as "student"|"staff");setMemberId("");}} style={input}><option value="student">Student</option><option value="staff">Teacher / staff</option></select></label>
            <label style={field}>Select person<select value={memberId} onChange={e=>setMemberId(e.target.value)} style={input}><option value="">Choose a person…</option>{members.map(m=><option key={m.id} value={m.id}>{m.full_name} · {m.email}</option>)}</select></label>
          </div>
          <button type="button" disabled={busy||!memberId} onClick={()=>void issue()} style={primary}>{busy?"Working…":"Issue ID card"}</button>
          {issuedQr&&<div style={{marginTop:14,padding:12,background:"#f7f4fa",borderRadius:10,overflowWrap:"anywhere"}}><strong>QR credential</strong><p style={{fontSize:12,color:"#51475b"}}>{issuedQr}</p><button type="button" style={secondary} onClick={()=>void navigator.clipboard.writeText(issuedQr)}>Copy QR credential</button></div>}
        </section>

        <section style={panel}>
          <h2 style={heading}>School card appearance</h2>
          <p style={muted}>Customise your school's printed student and staff cards. The school name and secure QR code always remain visible; only approved identity fields can be toggled.</p>
          <div style={fields}>
            <label style={field}>Printed school name<input style={input} value={branding.display_name||""} onChange={e=>setBranding(v=>({...v,display_name:e.target.value||null}))} placeholder="Use official school name if blank"/></label>
            <label style={field}>School logo HTTPS URL<input style={input} value={branding.logo_url||""} onChange={e=>setBranding(v=>({...v,logo_url:e.target.value||null}))} placeholder="https://school.example/logo.png"/></label>
            <label style={field}>Primary colour<input type="color" style={{...input,height:42,padding:4}} value={branding.primary_color} onChange={e=>setBranding(v=>({...v,primary_color:e.target.value.toUpperCase()}))}/></label>
            <label style={field}>Accent colour<input type="color" style={{...input,height:42,padding:4}} value={branding.accent_color} onChange={e=>setBranding(v=>({...v,accent_color:e.target.value.toUpperCase()}))}/></label>
          </div>
          <div style={{display:"flex",gap:16,flexWrap:"wrap",margin:"6px 0 14px"}}>
            <label style={field}><span><input type="checkbox" checked={branding.show_reads_user_id} onChange={e=>setBranding(v=>({...v,show_reads_user_id:e.target.checked}))}/> Show READS User ID</span></label>
            <label style={field}><span><input type="checkbox" checked={branding.show_card_number} onChange={e=>setBranding(v=>({...v,show_card_number:e.target.checked}))}/> Show card number</span></label>
            <label style={field}><span><input type="checkbox" checked={branding.show_expiry} onChange={e=>setBranding(v=>({...v,show_expiry:e.target.checked}))}/> Show expiry date</span></label>
          </div>
          <button type="button" disabled={busy} onClick={()=>void saveBranding()} style={primary}>Save card appearance</button>
        </section>

        <section style={panel}>
          <h2 style={heading}>Cardless identity verification</h2>
          <p style={muted}>When a student or staff member does not have their physical card, verify their READS User ID and PIN. The PIN is entered privately and is never displayed in the result. For child pickup, verify the parent and then select the correct child; staff must separately confirm the handover.</p>
          <div style={fields}>
            <label style={field}>READS User ID<input autoComplete="off" value={verifyUserId} onChange={e=>setVerifyUserId(e.target.value.toUpperCase())} placeholder="RDS-XXXXXXXXXX" style={input}/></label>
            <label style={field}>PIN<input type="password" inputMode="numeric" autoComplete="off" value={verifyPin} onChange={e=>setVerifyPin(e.target.value.replace(/\\D/g,"").slice(0,12))} placeholder="Enter 6–12 digit PIN" style={input}/></label>
            <label style={field}>Service<select value={verifyService} onChange={e=>setVerifyService(e.target.value)} style={input}>{SERVICES.map(([code,label])=><option key={code} value={code}>{label}</option>)}</select></label>
          </div>
          <button type="button" disabled={busy||!verifyUserId.trim()||verifyPin.length<6} onClick={()=>void verifyCardless()} style={primary}>{busy?"Verifying…":"Verify identity"}</button>
          {verification&&<div role="status" style={{marginTop:14,padding:13,background:"#edf7f0",borderRadius:10,color:"#176b40"}}><strong>Identity verified</strong><p style={{margin:"5px 0 0"}}>{verification.full_name} · {verification.category} · {verification.service_code}</p>
            {verification.category==="parent"&&<div style={{marginTop:10}}><strong>Children authorised at this school</strong>{verification.children?.length?verification.children.map(child=><div key={child.user_id} style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:10,flexWrap:"wrap",margin:"8px 0"}}><span>{child.full_name}{child.reads_user_id?" · "+child.reads_user_id:""}</span>{verification.service_code==="child_pickup"&&<button type="button" disabled={busy||confirmedPickup[child.user_id]||!child.pickup_challenge_id} style={confirmedPickup[child.user_id]?secondary:primary} onClick={()=>void confirmParentPickup(child)}>{confirmedPickup[child.user_id]?"Handover recorded":"Confirm handover"}</button>}</div>):<p>No active child links were found for this school.</p>}</div>}
          </div>}
        </section>

        <section style={panel}>
          <h2 style={heading}>Verify an authorised child collector</h2>
          <p style={muted}>The collector must present the one-time credential issued by the parent and the child's READS User ID. Verification creates a two-minute handover challenge; staff must separately confirm the handover.</p>
          <div style={fields}>
            <label style={field}>Collector credential<input style={input} type="password" autoComplete="off" value={collectorCredential} onChange={e=>setCollectorCredential(e.target.value)} placeholder="Paste collector credential"/></label>
            <label style={field}>Child READS User ID<input style={input} value={collectorChildReadsId} onChange={e=>setCollectorChildReadsId(e.target.value.toUpperCase())} placeholder="RDS-XXXXXXXXXX"/></label>
          </div>
          <button type="button" disabled={busy||collectorCredential.trim().length<32||!/^RDS-[A-F0-9]{10}$/.test(collectorChildReadsId.trim())} onClick={()=>void verifyCollector()} style={primary}>Verify collector</button>
          {collectorVerification&&<div style={{marginTop:14,padding:14,background:"#edf7f0",borderRadius:10,color:"#176b40"}}>
            <strong>Collector verified — handover not yet complete</strong>
            <p style={{margin:"6px 0"}}>{collectorVerification.collector_name} is authorised to collect {collectorVerification.child_name}.</p>
            <p style={muted}>Valid until {new Date(collectorVerification.valid_until).toLocaleString()} · {collectorVerification.uses_remaining} use(s) remaining before this handover.</p>
            <button type="button" disabled={busy} style={primary} onClick={()=>void confirmCollectorHandover()}>Confirm safe handover</button>
          </div>}
        </section>

        <section style={panel}>
          <h2 style={heading}>Temporary staff credentials</h2>
          <p style={muted}>Issue a temporary credential only to a temporary staff member; no permanent READS account is required. Access is restricted to selected services, expiry and optional use limits.</p>
          <div style={fields}>
            <label style={field}>Temporary staff full name<input style={input} value={tempStaffName} onChange={e=>setTempStaffName(e.target.value)} placeholder="Enter full name"/></label>
            <label style={field}>Valid until<input type="datetime-local" style={input} value={tempUntil} onChange={e=>setTempUntil(e.target.value)}/></label>
            <label style={field}>Maximum uses<select style={input} value={tempMaxUses} onChange={e=>setTempMaxUses(e.target.value)}><option value="unlimited">Unlimited until expiry</option>{[1,5,10,20,50,100].map(n=><option key={n} value={n}>{n}</option>)}</select></label>
          </div>
          <div style={{display:"flex",gap:14,flexWrap:"wrap",margin:"10px 0 16px"}}>{SERVICES.filter(([code])=>code!=="child_pickup").map(([code,label])=><label key={code} style={{display:"flex",alignItems:"center",gap:6,fontSize:13,color:"#51475b"}}><input type="checkbox" checked={tempServices.includes(code)} onChange={e=>toggleTempService(code,e.target.checked)}/>{label}</label>)}</div>
          <button type="button" disabled={busy||!tempStaffName.trim()||!tempUntil||tempServices.length===0} onClick={()=>void issueTemporaryStaff()} style={primary}>Issue temporary credential</button>
          {tempCredential&&<div style={{marginTop:12,padding:12,background:"#f7f4fa",borderRadius:10,overflowWrap:"anywhere"}}><strong>Temporary credential — shown once</strong><p>{tempCredential}</p><button type="button" style={secondary} onClick={()=>void navigator.clipboard.writeText(tempCredential)}>Copy credential</button></div>}
        </section>

        <section style={panel}>
          <h2 style={heading}>Temporary staff credential register</h2>
          {temporaryCredentials.length===0?<p style={muted}>No temporary staff credentials have been issued.</p>:temporaryCredentials.map(item=><article key={item.id} style={cardRow}>
            <div><strong>{item.subject_name}</strong><p style={muted}>{(item.permissions.services||[]).join(", ")||"No services"} · {new Date(item.valid_from).toLocaleString()} – {new Date(item.valid_until).toLocaleString()}</p><small style={{color:"#777"}}>Uses: {item.uses}/{item.max_uses??"unlimited"} · {item.status}</small></div>
            {item.status==="active"&&<button type="button" disabled={busy} style={danger} onClick={()=>void revokeTemporaryCredential(item)}>Revoke</button>}
          </article>)}
        </section>

        <section style={panel}>
          <h2 style={heading}>Child collector approvals</h2>
          <p style={muted}>Parents can request a temporary collector credential for a specific child. The credential remains unusable until the school approves it.</p>
          {collectorRequests.length===0?<p style={muted}>No collector requests have been submitted.</p>:collectorRequests.map(item=><article key={item.id} style={cardRow}>
            <div><strong>{item.collector_name||"Registered collector"}</strong><p style={muted}>For: {item.child_name||"Student"} · {new Date(item.valid_from).toLocaleString()} – {new Date(item.valid_until).toLocaleString()}</p><small style={{color:"#777"}}>Uses: {item.uses}/{item.max_uses} · {item.status}</small></div>
            {item.status==="pending_school"&&<div style={{display:"flex",gap:8}}><button type="button" disabled={busy} style={primary} onClick={()=>void decideCollector(item.id,"active")}>Approve</button><button type="button" disabled={busy} style={secondary} onClick={()=>void decideCollector(item.id,"rejected")}>Reject</button></div>}
          </article>)}
        </section>

        <section style={panel}>
          <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12}}><h2 style={heading}><ShieldCheck size={19}/> School service permissions</h2><button type="button" style={secondary} onClick={()=>void load()}><RefreshCw size={15}/> Refresh</button></div>
          <p style={muted}>Services are disabled until the school explicitly enables them for a card category. Child pickup can be enabled only after the school has established its guardian and collector approval policy.</p>
          <div style={{overflowX:"auto"}}><table style={{width:"100%",borderCollapse:"collapse",textAlign:"left"}}>
            <thead><tr><th style={th}>Service</th><th style={th}>Student</th><th style={th}>Staff</th><th style={th}>Parent</th></tr></thead>
            <tbody>{SERVICES.map(([code,label])=><tr key={code}><td style={td}>{label}</td>{(["student","staff","parent"] as const).map(audience=>{
              const enabled=services.some(s=>s.service_code===code&&s.audience===audience&&s.enabled);
              return <td key={audience} style={td}><input aria-label={label+" for "+audience} type="checkbox" checked={enabled} disabled={busy} onChange={e=>void toggleService(code,audience,e.target.checked)}/></td>;
            })}</tr>)}</tbody>
          </table></div>
        </section>

        <section style={panel}>
          <h2 style={heading}>Issued school cards ({cards.length})</h2>
          {cards.length===0?<p style={muted}>No cards have been issued yet.</p>:cards.map(card=><article key={card.id} style={cardRow}>
            <div><strong style={{color:"#30243b"}}>{card.full_name} · {card.card_number}</strong><p style={muted}>{card.reads_user_id??card.auth_user_id} · {card.category} · {card.status}</p><small style={{color:"#777"}}>Issued {new Date(card.issued_at).toLocaleDateString()}</small></div>
            <div style={{display:"flex",gap:7,flexWrap:"wrap"}}>{card.status==="active"&&<button type="button" disabled={busy} style={secondary} onClick={()=>void printCard(card)}>Print card</button>}{card.status!=="active"&&<button type="button" disabled={busy} style={secondary} onClick={()=>void changeStatus(card,"active")}>Reactivate</button>}{card.status==="active"&&<button type="button" disabled={busy} style={secondary} onClick={()=>void changeStatus(card,"suspended")}>Suspend</button>}{card.status!=="revoked"&&<button type="button" disabled={busy} style={danger} onClick={()=>void changeStatus(card,"revoked")}>Revoke</button>}</div>
          </article>)}
        </section>
      </>}
      {printingCard&&<div className="reads-print-root"><article className="reads-id-card" style={{"--reads-primary":printingCard.primary_color,"--reads-accent":printingCard.accent_color} as React.CSSProperties}>
        <header>{printingCard.logo_url&&<img className="reads-id-logo" src={printingCard.logo_url} alt="School logo"/>}<b>READS</b><span>{printingCard.institution_name||"FAMILY IDENTITY"}</span></header>
        <div className="reads-id-content">
          <div className="reads-id-details"><small>OFFICIAL IDENTITY CARD</small><h2>{printingCard.full_name}</h2><strong>{printingCard.category.toUpperCase()}</strong>{printingCard.show_reads_user_id&&<p>READS ID: {printingCard.reads_user_id||"—"}</p>}{printingCard.show_card_number&&<p>CARD NO: {printingCard.card_number}</p>}{printingCard.show_expiry&&<small>Valid {printingCard.expires_at?"until "+new Date(printingCard.expires_at).toLocaleDateString():"while active"}</small>}</div>
          {printingCard.qr_svg_data_uri&&<img src={printingCard.qr_svg_data_uri} alt="Secure READS identity QR code"/>}
        </div>
        <footer>Present this card for authorised READS services. Identity verification does not replace service permissions.</footer>
      </article></div>}
      <style jsx global>{`
        .reads-print-root{display:none}
        @page{size:85.6mm 54mm;margin:0}
        @media print{
          html,body{width:85.6mm!important;height:54mm!important;margin:0!important;padding:0!important}
          body *{visibility:hidden!important}
          .reads-print-root,.reads-print-root *{visibility:visible!important}
          .reads-print-root{display:grid!important;position:fixed!important;inset:0!important;place-items:center!important;background:#fff!important}
          .reads-id-card{width:85.6mm;height:54mm;box-sizing:border-box;padding:4mm;background:#fff;border:0.3mm solid var(--reads-primary, #593d72);color:#30243b;font-family:Arial,sans-serif;display:flex;flex-direction:column;overflow:hidden}
          .reads-id-card header{display:flex;justify-content:space-between;align-items:center;border-bottom:0.5mm solid var(--reads-primary, #593d72);padding-bottom:2mm;font-size:8pt}
          .reads-id-card header .reads-id-logo{max-width:12mm;max-height:9mm;object-fit:contain;margin-right:2mm}
          .reads-id-card header b{font-size:15pt;letter-spacing:1.5pt;color:var(--reads-primary, #593d72)}
          .reads-id-card header span{font-size:7pt;font-weight:700;text-transform:uppercase;max-width:48mm;text-align:right}
          .reads-id-content{display:flex;align-items:center;justify-content:space-between;gap:3mm;flex:1;padding:2mm 0}
          .reads-id-details{min-width:0;flex:1}
          .reads-id-details small{font-size:5.5pt;color:#6b6472}
          .reads-id-details h2{font-size:12pt;margin:1mm 0;overflow-wrap:anywhere}
          .reads-id-details strong{font-size:7pt;color:var(--reads-primary, #593d72);border-left:1.5mm solid var(--reads-accent, #B8A5C9);padding-left:1.5mm}
          .reads-id-details p{font-size:6pt;margin:1mm 0}
          .reads-id-content img{width:25mm;height:25mm;object-fit:contain}
          .reads-id-card footer{border-top:0.2mm solid #ddd;padding-top:1.5mm;font-size:5pt;color:#6b6472}
        }
      `}</style>
    </main>
  </AppShell>;
}
const panel:React.CSSProperties={background:"#fff",border:"1px solid #e9e3ee",borderRadius:14,padding:20,marginBottom:16};
const heading:React.CSSProperties={display:"flex",alignItems:"center",gap:9,color:"#30243b",fontSize:18,margin:"0 0 12px"};
const muted:React.CSSProperties={color:"#6b6472",fontSize:13,lineHeight:1.6};
const fields:React.CSSProperties={display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:12,margin:"14px 0"};
const field:React.CSSProperties={display:"grid",gap:6,color:"#51475b",fontSize:13,fontWeight:600};
const input:React.CSSProperties={padding:11,border:"1px solid #ded6e5",borderRadius:8,color:"#30243b",background:"#fff"};
const primary:React.CSSProperties={padding:"10px 16px",border:0,borderRadius:8,background:"var(--reads-primary, #593d72)",color:"#fff",fontWeight:700,cursor:"pointer"};
const secondary:React.CSSProperties={padding:"8px 12px",border:"1px solid #ded6e5",borderRadius:8,background:"#fff",color:"#49385a",cursor:"pointer"};
const danger:React.CSSProperties={...secondary,color:"#a23b3b",borderColor:"#e8caca"};
const th:React.CSSProperties={padding:10,borderBottom:"1px solid #e9e3ee",fontSize:12,color:"#6b6472"};
const td:React.CSSProperties={padding:10,borderBottom:"1px solid #f0ecf3",fontSize:13,color:"#30243b"};
const cardRow:React.CSSProperties={display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,padding:"12px 0",borderTop:"1px solid #eee9f2"};
