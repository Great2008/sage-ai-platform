"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type Student={auth_user_id:string;full_name:string;email:string;reads_user_id:string|null;last_event_at:string|null;last_event_type:"arrived"|"departed"|null;has_active_card?:boolean};
type Settings={sms_on_arrival:boolean;sms_on_departure:boolean;timezone_name:string};
type SmsRecipient={child_auth_user_id:string;child_name:string;guardian_auth_user_id:string;guardian_name:string;event_type:"arrived"|"departed";phone_number:string|null;enabled:boolean;consent_confirmed:boolean};
type Wallet={balance_units:number;unit_price_ngn:number;recent_transactions:{entry_type:string;units:number;description:string;created_at:string}[]};
type QRDetection={rawValue:string};
type QRDetector={detect:(source:CanvasImageSource)=>Promise<QRDetection[]>};
type QRDetectorConstructor=new(options?:{formats?:string[]})=>QRDetector;

export default function AttendancePage(){
  const [role,setRole]=useState<string|null>(null);
  const [query,setQuery]=useState("");
  const [students,setStudents]=useState<Student[]>([]);
  const [family,setFamily]=useState<Student[]>([]);
  const [selected,setSelected]=useState<string[]>([]);
  const [eventType,setEventType]=useState<"arrived"|"departed">("arrived");
  const [source,setSource]=useState<"manual"|"id_card">("manual");
  const [qrToken,setQrToken]=useState("");
  const [cameraActive,setCameraActive]=useState(false);
  const videoRef=useRef<HTMLVideoElement|null>(null);
  const cameraStreamRef=useRef<MediaStream|null>(null);
  const scanActiveRef=useRef(false);
  const [settings,setSettings]=useState<Settings>({sms_on_arrival:false,sms_on_departure:false,timezone_name:"Africa/Lagos"});
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [smsStatus,setSmsStatus]=useState("");
  const [smsRecipients,setSmsRecipients]=useState<SmsRecipient[]>([]);
  const [wallet,setWallet]=useState<Wallet>({balance_units:0,unit_price_ngn:8,recent_transactions:[]});
  const [purchaseUnits,setPurchaseUnits]=useState("500");

  const load=useCallback(async()=>{
    setError("");
    try{
      const profile=await getAuthenticatedProfile();
      setRole(profile.role);
      const [roster,config]=await Promise.all([
        sageApiFetch<{students:Student[]}>("/api/v1/attendance/students"),
        profile.role==="institution_admin"
          ? sageApiFetch<Settings>("/api/v1/attendance/settings")
          : Promise.resolve({sms_on_arrival:false,sms_on_departure:false,timezone_name:"Africa/Lagos"}),
      ]);
      setStudents(roster.students);setSettings(config);
      if(profile.role==="institution_admin"){
        const [recipientData,walletData]=await Promise.all([
          sageApiFetch<{recipients:SmsRecipient[]}>("/api/v1/attendance/sms-recipients"),
          sageApiFetch<Wallet>("/api/v1/attendance/sms-wallet"),
        ]);
        setSmsRecipients(recipientData.recipients);setWallet(walletData);
      }
    }catch(e){setError(e instanceof Error?e.message:"Could not load attendance.");}
  },[]);
  useEffect(()=>{void load();},[load]);
  useEffect(()=>{
    const reference=new URLSearchParams(window.location.search).get("reference");
    if(!reference)return;
    sageApiFetch<{credited:boolean;balance_units:number}>("/api/v1/attendance/sms-wallet/verify/"+encodeURIComponent(reference),{method:"POST"})
      .then(result=>{setNotice(result.credited?"SMS wallet funded. New balance: "+result.balance_units+" units.":"Payment not yet confirmed.");void load();})
      .catch(e=>setError(e instanceof Error?e.message:"Could not verify SMS wallet payment."));
  },[load]);

  useEffect(()=>{
    let active=true;
    const timer=window.setTimeout(()=>{
      sageApiFetch<{students:Student[]}>("/api/v1/attendance/students?q="+encodeURIComponent(query))
        .then(result=>{if(active)setStudents(result.students);})
        .catch(e=>{if(active)setError(e instanceof Error?e.message:"Could not search students.");});
    },250);
    return ()=>{active=false;window.clearTimeout(timer);};
  },[query]);
  const visible=students;

  const stopCamera=useCallback(()=>{
    scanActiveRef.current=false;
    cameraStreamRef.current?.getTracks().forEach(track=>track.stop());
    cameraStreamRef.current=null;
    if(videoRef.current)videoRef.current.srcObject=null;
    setCameraActive(false);
  },[]);
  useEffect(()=>()=>stopCamera(),[stopCamera]);

  async function startCamera(){
    setError("");setNotice("");
    const Detector=(window as Window&{BarcodeDetector?:QRDetectorConstructor}).BarcodeDetector;
    if(!Detector){
      setError("Live QR scanning is not supported by this browser. Use a USB/Bluetooth QR scanner or paste the QR credential instead.");
      return;
    }
    if(!navigator.mediaDevices?.getUserMedia){
      setError("Camera access is unavailable. Use a QR scanner or paste the QR credential.");
      return;
    }
    try{
      const detector=new Detector({formats:["qr_code"]});
      const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});
      cameraStreamRef.current=stream;
      setCameraActive(true);
      await new Promise<void>(resolve=>window.requestAnimationFrame(()=>resolve()));
      if(!videoRef.current)throw new Error("Camera preview is unavailable.");
      videoRef.current.srcObject=stream;
      await videoRef.current.play();
      scanActiveRef.current=true;
      const scan=async()=>{
        if(!scanActiveRef.current||!videoRef.current)return;
        try{
          const results=await detector.detect(videoRef.current);
          if(!scanActiveRef.current)return;
          const token=results.find(item=>item.rawValue)?.rawValue;
          if(token){
            setQrToken(token);stopCamera();
            setNotice("QR credential captured. Verify the card to select the student.");
            return;
          }
        }catch{/* Keep scanning; the next video frame may decode correctly. */}
        if(scanActiveRef.current)window.requestAnimationFrame(()=>void scan());
      };
      window.requestAnimationFrame(()=>void scan());
    }catch(e){
      stopCamera();
      setError(e instanceof Error?"Could not start camera: "+e.message:"Could not start the camera.");
    }
  }

  async function chooseStudent(student:Student){
    setError("");setNotice("");
    try{
      const result=await sageApiFetch<{students:Student[]}>("/api/v1/attendance/family/"+student.auth_user_id);
      const members=result.students.length?result.students:[student];
      setFamily(members);
      setSelected([student.auth_user_id]);
      setSource("manual");
      if(members.length>1)setNotice("This student belongs to a family with "+members.length+" enrolled children at this school. Select the other children who are also arriving or leaving.");
    }catch(e){setError(e instanceof Error?e.message:"Could not load this student's family.");}
  }

  async function scanCard(){
    stopCamera();
    setBusy(true);setError("");setNotice("");
    try{
      const result=await sageApiFetch<{student:{auth_user_id:string;full_name:string};family_students:Student[];family_selection_required:boolean}>("/api/v1/attendance/scan",{
        method:"POST",body:JSON.stringify({qr_token:qrToken.trim(),event_type:eventType}),
      });
      const members=result.family_students.length?result.family_students:[{...result.student,email:"",reads_user_id:null,last_event_at:null,last_event_type:null}];
      setFamily(members);setSelected([result.student.auth_user_id]);setSource("id_card");
      setNotice(result.family_selection_required?"Family detected. Select each additional child who is also "+(eventType==="arrived"?"arriving":"leaving")+".":"Student card verified. Confirm the attendance event below.");
      setQrToken("");
    }catch(e){setError(e instanceof Error?e.message:"Could not verify student card.");}
    finally{setBusy(false);}
  }

  async function buySmsUnits(){
    const units=Number(purchaseUnits);
    if(!Number.isInteger(units)||units<10||units>100000){setError("Purchase between 10 and 100,000 SMS units.");return;}
    setBusy(true);setError("");
    try{
      const result=await sageApiFetch<{checkout_url:string}>("/api/v1/attendance/sms-wallet/purchase",{method:"POST",body:JSON.stringify({units})});
      window.location.assign(result.checkout_url);
    }catch(e){setError(e instanceof Error?e.message:"Could not start SMS wallet checkout.");setBusy(false);}
  }

  async function saveRecipient(item:SmsRecipient,patch:Partial<SmsRecipient>){
    const next={...item,...patch};
    setBusy(true);setError("");setNotice("");
    try{
      await sageApiFetch("/api/v1/attendance/sms-recipients",{method:"PUT",body:JSON.stringify({
        child_auth_user_id:next.child_auth_user_id,guardian_auth_user_id:next.guardian_auth_user_id,
        event_type:next.event_type,phone_number:next.phone_number||"",enabled:next.enabled,
        consent_confirmed:false,
      })});
      setSmsRecipients(current=>current.map(row=>row.child_auth_user_id===item.child_auth_user_id&&row.guardian_auth_user_id===item.guardian_auth_user_id&&row.event_type===item.event_type?next:row));
      setNotice("Parent SMS recipient settings saved.");
    }catch(e){setError(e instanceof Error?e.message:"Could not save SMS recipient.");}
    finally{setBusy(false);}
  }

  function toggleStudent(id:string,checked:boolean){setSelected(current=>checked?[...new Set([...current,id])]:current.filter(x=>x!==id));}

  async function saveSettings(next:Settings){
    setBusy(true);setError("");setNotice("");
    try{const saved=await sageApiFetch<Settings>("/api/v1/attendance/settings",{method:"PUT",body:JSON.stringify(next)});setSettings(saved);setNotice("Parent SMS preferences saved. Delivery remains pending until the SMS gateway and parent mobile contacts are connected.");}
    catch(e){setError(e instanceof Error?e.message:"Could not save SMS settings.");}
    finally{setBusy(false);}
  }

  async function record(){
    if(!selected.length)return;
    setBusy(true);setError("");setNotice("");setSmsStatus("");
    try{
      const result=await sageApiFetch<{recorded:{event_id:string;student_auth_user_id:string}[];skipped_duplicates:number;sms_enabled:boolean;sms_status:string}>("/api/v1/attendance/events",{
        method:"POST",body:JSON.stringify({student_auth_user_ids:selected,event_type:eventType,source}),
      });
      setNotice(result.recorded.length+" student attendance event(s) recorded."+(result.skipped_duplicates?" "+result.skipped_duplicates+" duplicate event(s) skipped.":""));
      setSmsStatus(result.sms_status);
      setFamily([]);setSelected([]);setSource("manual");await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not record attendance.");}
    finally{setBusy(false);}
  }

  return <AppShell title="Student Attendance">
    <main style={{maxWidth:1100,margin:"0 auto",padding:"12px 0 48px"}}>
      <header style={{marginBottom:20}}>
        <p style={{color:"#6b4b8e",fontSize:12,fontWeight:800,letterSpacing:1}}>SCHOOL OPERATIONS</p>
        <h1 style={{color:"#2b2035",fontSize:29,margin:"7px 0"}}>Student arrival & departure</h1>
        <p style={muted}>Search for students or scan a student ID card. READS checks enrolled siblings and lets staff select exactly who arrived or is leaving.</p>
      </header>
      {error&&<p role="alert" style={failure}>{error}</p>}
      {notice&&<p role="status" style={success}>{notice}</p>}
      {smsStatus&&<p role="status" style={panel}>{smsStatus}</p>}

      {role==="institution_admin"&&<section style={panel}>
        <h2 style={heading}>Parent SMS notifications</h2>
        <p style={muted}>Choose which events should create parent SMS notifications. Actual delivery will begin after parent mobile contacts and the school's SMS gateway are connected. These switches do not affect attendance recording.</p>
        <div style={checks}>
          <label><input type="checkbox" checked={settings.sms_on_arrival} disabled={busy} onChange={e=>void saveSettings({...settings,sms_on_arrival:e.target.checked})}/> Send SMS when a child arrives</label>
          <label><input type="checkbox" checked={settings.sms_on_departure} disabled={busy} onChange={e=>void saveSettings({...settings,sms_on_departure:e.target.checked})}/> Send SMS when a child leaves</label>
          <label style={{...field,minWidth:220}}>School timezone<input style={input} value={settings.timezone_name} disabled={busy} onChange={e=>setSettings(current=>({...current,timezone_name:e.target.value}))} onBlur={()=>void saveSettings(settings)}/></label>
        </div>
      </section>}

      {role==="institution_admin"&&<section style={panel}>
        <h2 style={heading}>SMS wallet</h2>
        <p style={muted}>Each SMS segment costs ₦8. Your available balance is shown below. Delivery must stop when the balance is exhausted.</p>
        <p style={{fontSize:26,fontWeight:800,color:"#30243b",margin:"8px 0"}}>{wallet.balance_units.toLocaleString()} <span style={{fontSize:13,fontWeight:500}}>SMS units</span></p>
        <p style={muted}>Unit price: ₦{wallet.unit_price_ngn}. Failed or unverified payments do not add units.</p>
        <div style={{display:"flex",gap:10,alignItems:"end",flexWrap:"wrap",marginTop:12}}>
          <label style={field}>Units to purchase<input style={input} type="number" min="10" max="100000" step="10" value={purchaseUnits} onChange={e=>setPurchaseUnits(e.target.value)}/></label>
          <button type="button" disabled={busy} onClick={()=>void buySmsUnits()} style={primary}>Buy for ₦{(Math.max(0,Number(purchaseUnits)||0)*8).toLocaleString()}</button>
        </div>
        {wallet.balance_units===0&&<p role="alert" style={failure}>Your SMS units are exhausted. Purchase more units before outgoing SMS can be sent.</p>}
      </section>}

      {role==="institution_admin"&&<section style={panel}>
        <h2 style={heading}>Choose parent SMS recipients</h2>
        <p style={muted}>Parents must verify their own mobile number and grant consent in their READS parent portal. Schools can only enable or disable delivery after consent is recorded.</p>
        {smsRecipients.length?smsRecipients.map(item=><div key={item.child_auth_user_id+item.guardian_auth_user_id+item.event_type} style={{borderTop:"1px solid #eee9f2",padding:"12px 0",display:"grid",gap:8}}>
          <strong style={{color:"#30243b"}}>{item.child_name} - {item.guardian_name}</strong>
          <span style={muted}>{item.event_type==="arrived"?"Arrival notification":"Departure notification"}</span>
          <span style={muted}>Verified parent number: {item.phone_number||"Not verified yet"}</span>
          <label style={checks}><input type="checkbox" checked={item.enabled} disabled={busy||!item.phone_number} onChange={e=>void saveRecipient(item,{enabled:e.target.checked})}/> Send this notification</label>
          <span style={muted}>{item.consent_confirmed?"Parent consent recorded":"Awaiting parent verification and consent"}</span>
        </div>):<p style={muted}>No active parent-school links were found for this school.</p>}
      </section>}

      <section style={panel}>
        <h2 style={heading}>Record attendance</h2>
        <div style={fields}>
          <label style={field}>Event type<select style={input} value={eventType} onChange={e=>setEventType(e.target.value as "arrived"|"departed")}><option value="arrived">Arrived at school</option><option value="departed">Leaving school</option></select></label>
          <label style={field}>Search students<input style={input} value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search name or READS User ID"/></label>
        </div>
        <div style={scanRow}>
          <label style={{...field,flex:1}}>Student QR credential<input style={input} value={qrToken} onChange={e=>setQrToken(e.target.value)} placeholder="Scan with a camera/QR reader or paste token"/></label>
          <button type="button" disabled={busy||cameraActive} onClick={()=>void startCamera()} style={secondary}>Start camera</button>
          <button type="button" disabled={busy||qrToken.trim().length<40} onClick={()=>void scanCard()} style={primary}>Verify card</button>
        </div>
        {cameraActive&&<div style={cameraPanel}>
          <video ref={videoRef} autoPlay playsInline muted style={cameraVideo}/>
          <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:10}}>
            <span style={muted}>Hold the student's QR code inside the camera view.</span>
            <button type="button" style={secondary} onClick={stopCamera}>Stop camera</button>
          </div>
        </div>}
        <div style={studentList}>
          {visible.length?visible.map(student=><button key={student.auth_user_id} type="button" disabled={busy} onClick={()=>void chooseStudent(student)} style={studentButton}>
            <span><strong>{student.full_name}</strong><small>{student.reads_user_id||student.email}</small></span>
            <span style={muted}>{student.last_event_type==="arrived"?"Last recorded: arrived":student.last_event_type==="departed"?"Last recorded: departed":"No event recorded"}</span>
          </button>):<p style={muted}>No matching students.</p>}
        </div>
      </section>

      {family.length>0&&<section style={panel}>
        <h2 style={heading}>Confirm family selection</h2>
        <p style={muted}>Only select children who are physically arriving or leaving now. Selecting one child does not automatically mark siblings.</p>
        {family.map(student=><label key={student.auth_user_id} style={familyRow}>
          <input type="checkbox" checked={selected.includes(student.auth_user_id)} onChange={e=>toggleStudent(student.auth_user_id,e.target.checked)}/>
          <span><strong>{student.full_name}</strong><small>{student.reads_user_id||"Student"}</small></span>
          {selected.includes(student.auth_user_id)&&<span style={selectedTag}>Selected</span>}
        </label>)}
        <div style={{display:"flex",alignItems:"center",gap:12,flexWrap:"wrap",marginTop:16}}>
          <button type="button" disabled={busy||selected.length===0} onClick={()=>void record()} style={primary}>{busy?"Saving…":(eventType==="arrived"?"Record arrival":"Record departure")+" for "+selected.length+" student(s)"}</button>
          <button type="button" disabled={busy} onClick={()=>{setFamily([]);setSelected([]);}} style={secondary}>Cancel</button>
        </div>
      </section>}
    </main>
  </AppShell>;
}

const panel:React.CSSProperties={background:"#fff",border:"1px solid #e9e3ee",borderRadius:14,padding:20,marginBottom:16};
const heading:React.CSSProperties={color:"#30243b",fontSize:18,margin:"0 0 10px"};
const muted:React.CSSProperties={color:"#6b6472",fontSize:13,lineHeight:1.6};
const fields:React.CSSProperties={display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:12,margin:"14px 0"};
const field:React.CSSProperties={display:"grid",gap:6,color:"#51475b",fontSize:13,fontWeight:600};
const input:React.CSSProperties={padding:11,border:"1px solid #ded6e5",borderRadius:8,color:"#30243b",background:"#fff",width:"100%"};
const checks:React.CSSProperties={display:"flex",gap:20,flexWrap:"wrap",color:"#51475b",fontSize:14};
const scanRow:React.CSSProperties={display:"flex",gap:10,alignItems:"end",flexWrap:"wrap",marginBottom:14};
const cameraPanel:React.CSSProperties={display:"grid",gap:10,padding:12,border:"1px solid #e9e3ee",borderRadius:12,background:"#f8f6fa",marginBottom:14};
const cameraVideo:React.CSSProperties={width:"100%",maxHeight:320,background:"#17131d",borderRadius:8,objectFit:"cover"};
const studentList:React.CSSProperties={maxHeight:340,overflowY:"auto",borderTop:"1px solid #eee9f2"};
const studentButton:React.CSSProperties={width:"100%",display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,textAlign:"left",padding:"12px 4px",border:0,borderBottom:"1px solid #eee9f2",background:"#fff",cursor:"pointer",color:"#30243b"};
const familyRow:React.CSSProperties={display:"flex",alignItems:"center",gap:12,padding:"12px 0",borderTop:"1px solid #eee9f2",color:"#30243b"};
const selectedTag:React.CSSProperties={marginLeft:"auto",fontSize:11,fontWeight:700,color:"#176b40"};
const primary:React.CSSProperties={padding:"10px 16px",border:0,borderRadius:8,background:"#593d72",color:"#fff",fontWeight:700,cursor:"pointer"};
const secondary:React.CSSProperties={padding:"10px 16px",border:"1px solid #ded6e5",borderRadius:8,background:"#fff",color:"#49385a",cursor:"pointer"};
const success:React.CSSProperties={background:"#edf7f0",color:"#176b40",padding:13,borderRadius:10};
const failure:React.CSSProperties={background:"#fff0f0",color:"#a23b3b",padding:13,borderRadius:10};
