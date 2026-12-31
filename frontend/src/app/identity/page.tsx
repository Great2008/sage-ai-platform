"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { sageApiFetch } from "@/lib/api";
import { Copy, KeyRound, RefreshCw, ShieldCheck } from "lucide-react";

type Identity = { user_id: string; pin_configured: boolean };
type DigitalCard = { id: string; institution_id: string | null; institution_name:string|null; full_name:string; reads_user_id:string|null; category: string; card_number: string; status: string; issued_at: string; expires_at: string | null; qr_token: string | null; qr_svg_data_uri:string|null; logo_url:string|null; primary_color:string; accent_color:string; show_reads_user_id:boolean; show_card_number:boolean; show_expiry:boolean };

export default function MyReadsIdentityPage() {
  const [identity,setIdentity]=useState<Identity|null>(null);
  const [cards,setCards]=useState<DigitalCard[]>([]);
  const [printingCard,setPrintingCard]=useState<DigitalCard|null>(null);
  const [pin,setPin]=useState("");
  const [confirmPin,setConfirmPin]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");

  const load=useCallback(async()=>{
    setError("");
    try{
      const [me,cardResult]=await Promise.all([
        sageApiFetch<Identity>("/api/v1/identity/me"),
        sageApiFetch<{cards:DigitalCard[]}>("/api/v1/identity/me/cards"),
      ]);
      setIdentity(me);setCards(cardResult.cards);
    }catch(e){setError(e instanceof Error?e.message:"Could not load your READS identity.");}
  },[]);
  useEffect(()=>{void load();},[load]);

  function printCard(card:DigitalCard){
    if(!card.qr_svg_data_uri){setError("QR artwork is unavailable. Check the READS QR signing secret.");return;}
    setPrintingCard(card);
    window.setTimeout(()=>window.print(),150);
  }

  async function reportLost(cardId:string){
    if(!window.confirm("Report this card as lost? It will be revoked immediately."))return;
    setError("");setNotice("");setBusy(true);
    try{
      await sageApiFetch("/api/v1/identity/me/cards/"+cardId+"/report-lost",{method:"POST"});
      setNotice("The card has been revoked. Contact your school for a replacement.");await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not revoke the lost card.");}
    finally{setBusy(false);}
  }

  async function savePin(){
    setError("");setNotice("");
    if(!/^\d{6,12}$/.test(pin)){setError("PIN must contain 6 to 12 digits.");return;}
    if(pin!==confirmPin){setError("The PIN entries do not match.");return;}
    setBusy(true);
    try{
      await sageApiFetch("/api/v1/identity/me/pin",{method:"PUT",body:JSON.stringify({pin})});
      setPin("");setConfirmPin("");setNotice("Your READS PIN has been set securely.");await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not save your PIN.");}
    finally{setBusy(false);}
  }

  return <AppShell title="My READS ID">
    <main style={{maxWidth:860,margin:"0 auto",padding:"12px 0 48px"}}>
      <header style={{marginBottom:22}}>
        <p style={{color:"#6b4b8e",fontSize:12,fontWeight:800,letterSpacing:1}}>YOUR READS IDENTITY</p>
        <h1 style={{color:"#2b2035",fontSize:29,margin:"7px 0"}}>My READS ID</h1>
        <p style={{color:"#6b6472",lineHeight:1.6}}>Your identity works across participating READS services. Keep your PIN private and never share it with school staff.</p>
      </header>
      {notice&&<p role="status" style={{background:"#edf7f0",color:"#176b40",padding:13,borderRadius:10}}>{notice}</p>}
      {error&&<p role="alert" style={{background:"#fff0f0",color:"#a23b3b",padding:13,borderRadius:10}}>{error}</p>}
      <section style={panel}>
        <h2 style={heading}><ShieldCheck size={19}/> READS User ID</h2>
        {identity?<><p style={{fontSize:25,fontWeight:800,letterSpacing:1,color:"var(--reads-primary, #593d72)"}}>{identity.user_id}</p><p style={muted}>Use this ID with your PIN when your physical card is unavailable.</p><button type="button" style={secondary} onClick={()=>void navigator.clipboard.writeText(identity.user_id)}><Copy size={15}/> Copy User ID</button></>:<button type="button" style={secondary} onClick={()=>void load()}><RefreshCw size={15}/> Load identity</button>}
      </section>
      <section style={panel}>
        <h2 style={heading}><KeyRound size={19}/> {identity?.pin_configured?"Change your PIN":"Set your PIN"}</h2>
        <p style={muted}>Use 6–12 digits. Your PIN is stored as a secure one-way hash; it is never shown to staff during verification.</p>
        <div style={fields}>
          <label style={field}>New PIN<input type="password" inputMode="numeric" autoComplete="new-password" maxLength={12} value={pin} onChange={e=>setPin(e.target.value.replace(/\D/g,""))} style={input} placeholder="6–12 digits"/></label>
          <label style={field}>Confirm PIN<input type="password" inputMode="numeric" autoComplete="new-password" maxLength={12} value={confirmPin} onChange={e=>setConfirmPin(e.target.value.replace(/\D/g,""))} style={input} placeholder="Enter it again"/></label>
        </div>
        <button type="button" disabled={busy||pin.length<6||confirmPin.length<6} onClick={()=>void savePin()} style={primary}>{busy?"Saving…":identity?.pin_configured?"Update PIN":"Set PIN"}</button>
      </section>
      <section style={panel}>
        <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12}}><h2 style={heading}>My digital cards</h2><button type="button" style={secondary} onClick={()=>void load()}><RefreshCw size={15}/> Refresh</button></div>
        {cards.length===0?<p style={muted}>No active digital cards are linked to your account yet. Your school administrator will issue your card.</p>:cards.map(card=><article key={card.id} style={cardRow}>
          <div><strong style={{color:"#30243b"}}>{card.card_number}</strong><p style={muted}>{card.category} · {card.status} · {card.institution_name||"READS family identity"}</p><small style={{color:"#777"}}>Issued {new Date(card.issued_at).toLocaleDateString()}</small></div>
          <div style={{display:"grid",gap:7}}>{card.qr_token?<button type="button" style={secondary} onClick={()=>void navigator.clipboard.writeText(card.qr_token!)}><Copy size={15}/> Copy QR credential</button>:<small style={{color:"#a06a25"}}>QR credentials are unavailable until the school configures its signing secret.</small>}<button type="button" style={secondary} disabled={busy||!card.qr_svg_data_uri} onClick={()=>printCard(card)}>Print ID card</button><button type="button" style={danger} disabled={busy} onClick={()=>void reportLost(card.id)}>Report lost card</button></div>
        </article>)}
        <p style={muted}>Print at actual size on an ID-1 card (85.6 × 54 mm). Never post your QR credential publicly.</p>
      </section>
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
          .reads-id-card header b{font-size:15pt;letter-spacing:1.5pt;color:var(--reads-primary, #593d72)}
          .reads-id-card header span{font-size:7pt;font-weight:700;text-transform:uppercase;max-width:48mm;text-align:right}
          .reads-id-content{display:flex;align-items:center;justify-content:space-between;gap:3mm;flex:1;padding:2mm 0}
          .reads-id-details{min-width:0;flex:1}
          .reads-id-details small{font-size:5.5pt;color:#6b6472}
          .reads-id-details h2{font-size:12pt;margin:1mm 0;overflow-wrap:anywhere}
          .reads-id-details strong{font-size:7pt;color:var(--reads-primary, #593d72)}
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
const danger:React.CSSProperties={padding:"8px 12px",border:"1px solid #e8caca",borderRadius:8,background:"#fff",color:"#a23b3b",cursor:"pointer"};
const secondary:React.CSSProperties={display:"inline-flex",alignItems:"center",gap:7,padding:"8px 12px",border:"1px solid #ded6e5",borderRadius:8,background:"#fff",color:"#49385a",cursor:"pointer"};
const cardRow:React.CSSProperties={display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,padding:"12px 0",borderTop:"1px solid #eee9f2"};
