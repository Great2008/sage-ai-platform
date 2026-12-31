"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type SchoolClass = { id:string; name:string; academic_session_id:string; grade_level:string };
type Session = { id:string; name:string; is_current:boolean };
type Student = { id:string; admission_number:string; full_name:string; class_id:string|null; status:string };
type Score = { score:string; max_score:string; teacher_remark:string };
type History = { id:string; full_name:string; admission_number:string; from_class:string|null; to_class:string; from_session:string|null; to_session:string; reason:string; promoted_at:string; promoted_by:string };

const panel:React.CSSProperties={background:"#fff",border:"1px solid #e8e1ef",borderRadius:14,padding:18,marginBottom:16};
const field:React.CSSProperties={display:"grid",gap:5,fontSize:13,fontWeight:650,color:"#4c4058"};
const input:React.CSSProperties={width:"100%",boxSizing:"border-box",padding:"9px 11px",border:"1px solid #ded6e7",borderRadius:8,background:"#fff",color:"#30243b"};
const primary:React.CSSProperties={border:0,borderRadius:8,padding:"10px 14px",background:"#4b267d",color:"#fff",fontWeight:700,cursor:"pointer"};
const secondary:React.CSSProperties={border:"1px solid #d8cde3",borderRadius:8,padding:"9px 12px",background:"#fff",color:"#4b267d",fontWeight:700,cursor:"pointer"};

export default function OfficialResultsPage(){
 const [role,setRole]=useState("");
 const [classes,setClasses]=useState<SchoolClass[]>([]);
 const [sessions,setSessions]=useState<Session[]>([]);
 const [classId,setClassId]=useState("");
 const [term,setTerm]=useState("First Term");
 const [subject,setSubject]=useState("");
 const [students,setStudents]=useState<Student[]>([]);
 const [scores,setScores]=useState<Record<string,Score>>({});
 const [selected,setSelected]=useState<string[]>([]);
 const [targetClass,setTargetClass]=useState("");
 const [reason,setReason]=useState("Promoted at the end of the academic session");
 const [history,setHistory]=useState<History[]>([]);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");
 const selectedClass=classes.find(c=>c.id===classId);
 const target=classes.find(c=>c.id===targetClass);
 const currentSession=sessions.find(s=>s.id===selectedClass?.academic_session_id);

 useEffect(()=>{(async()=>{
  try{
   const profile=await getAuthenticatedProfile(); setRole(profile.role??"");
   if(profile.role!=="institution_admin"&&profile.role!=="teacher") throw new Error("Only school staff can manage official results.");
   const [c,s]=await Promise.all([
    sageApiFetch<{classes:SchoolClass[]}>("/api/v1/institutions/academic/classes"),
    sageApiFetch<{sessions:Session[]}>("/api/v1/institutions/academic/sessions")
   ]);
   setClasses(c.classes);setSessions(s.sessions);
   if(c.classes[0])setClassId(c.classes[0].id);
  }catch(e){setError(e instanceof Error?e.message:"Unable to load school academic records.");}
  finally{setLoading(false);}
 })();},[]);

 useEffect(()=>{if(!classId)return;(async()=>{
  try{
   const data=await sageApiFetch<{students:Student[]}>(`/api/v1/institutions/academic/students?class_id=${encodeURIComponent(classId)}`);
   const active=data.students.filter(s=>s.status==="active");setStudents(active);
   setScores(Object.fromEntries(active.map(s=>[s.id,{score:"",max_score:"100",teacher_remark:""}])));
   setSelected([]);
  }catch(e){setError(e instanceof Error?e.message:"Unable to load students.");}
 })();},[classId]);

 const loadHistory=async()=>{if(role!=="institution_admin")return;try{const x=await sageApiFetch<{history:History[]}>("/api/v1/institution-academics/promotion/history");setHistory(x.history);}catch{}};
 useEffect(()=>{if(role==="institution_admin")void loadHistory();},[role]);

 const saveDraft=async()=>{
  if(!classId||!selectedClass||!subject.trim())return setError("Choose a class and enter a subject.");
  const rows=students.filter(s=>scores[s.id]?.score.trim()!=="").map(s=>({school_student_id:s.id,subject,score:Number(scores[s.id].score),max_score:Number(scores[s.id].max_score),teacher_remark:scores[s.id].teacher_remark||null}));
  if(!rows.length)return setError("Enter at least one score.");
  setBusy(true);setError("");setNotice("");
  try{const x=await sageApiFetch<{saved:number}>("/api/v1/institution-academics/results/draft",{method:"POST",body:JSON.stringify({class_id:classId,academic_session_id:selectedClass.academic_session_id,term,results:rows})});setNotice(`${x.saved} draft result(s) saved.`);}
  catch(e){setError(e instanceof Error?e.message:"Could not save results.");}finally{setBusy(false);}
 };
 const publish=async()=>{
  if(role!=="institution_admin"||!selectedClass)return;
  setBusy(true);setError("");setNotice("");
  try{const x=await sageApiFetch<{published:number}>("/api/v1/institution-academics/results/publish",{method:"POST",body:JSON.stringify({class_id:classId,academic_session_id:selectedClass.academic_session_id,term})});setNotice(`${x.published} result(s) published.`);}
  catch(e){setError(e instanceof Error?e.message:"Could not publish results.");}finally{setBusy(false);}
 };
 const promote=async()=>{
  if(role!=="institution_admin"||!selected.length||!target)return setError("Select students and a destination class.");
  setBusy(true);setError("");setNotice("");
  try{const x=await sageApiFetch<{promoted:number}>("/api/v1/institution-academics/promotion",{method:"POST",body:JSON.stringify({student_ids:selected,to_class_id:target.id,to_session_id:target.academic_session_id,reason})});setNotice(`${x.promoted} student(s) promoted. Previous class records were retained in history.`);setSelected([]);await loadHistory();}
  catch(e){setError(e instanceof Error?e.message:"Could not promote students.");}finally{setBusy(false);}
 };
 const toggle=(id:string)=>setSelected(old=>old.includes(id)?old.filter(x=>x!==id):[...old,id]);
 if(loading)return <AppShell title="Official Results & Promotion"><main style={{padding:24}}>Loading official academic records…</main></AppShell>;
 return <AppShell title="Official Results & Promotion"><main style={{maxWidth:1100,margin:"0 auto",padding:24,color:"#30243b"}}>
  <header style={{marginBottom:18}}><h1 style={{fontSize:26,fontWeight:800,margin:0}}>Official Results & Promotion</h1><p style={{color:"#71677b",marginTop:6}}>Enter school term scores, publish approved results and maintain student progression history.</p></header>
  {error&&<div role="alert" style={{...panel,borderColor:"#d98b8b",color:"#8b2525"}}>{error}</div>}
  {notice&&<div role="status" style={{...panel,color:"#28613e"}}>{notice}</div>}
  <section style={panel}>
   <h2 style={{fontSize:18,fontWeight:750,marginTop:0}}>Term results</h2>
   <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(180px,1fr))",gap:12}}>
    <label style={field}>Class<select style={input} value={classId} onChange={e=>setClassId(e.target.value)}>{classes.map(c=><option key={c.id} value={c.id}>{c.name} · {c.grade_level}</option>)}</select></label>
    <label style={field}>Academic session<input style={input} value={currentSession?.name??""} readOnly /></label>
    <label style={field}>Term<input style={input} value={term} onChange={e=>setTerm(e.target.value)} maxLength={80}/></label>
    <label style={field}>Subject<input style={input} value={subject} onChange={e=>setSubject(e.target.value)} placeholder="e.g. Mathematics"/></label>
   </div>
   <div style={{overflowX:"auto",marginTop:16}}><table style={{width:"100%",borderCollapse:"collapse",fontSize:13}}>
    <thead><tr>{["Student","Admission no.","Score","Out of","Teacher remark"].map(x=><th key={x} style={{textAlign:"left",padding:9,borderBottom:"1px solid #e8e1ef"}}>{x}</th>)}</tr></thead>
    <tbody>{students.map(s=><tr key={s.id}><td style={{padding:8,borderBottom:"1px solid #f0ebf4"}}>{s.full_name}</td><td style={{padding:8,borderBottom:"1px solid #f0ebf4"}}>{s.admission_number}</td>
     {(["score","max_score","teacher_remark"] as const).map(k=><td key={k} style={{padding:6,borderBottom:"1px solid #f0ebf4"}}><input aria-label={`${s.full_name} ${k}`} style={{...input,minWidth:k==="teacher_remark"?170:75}} value={scores[s.id]?.[k]??""} onChange={e=>setScores(old=>({...old,[s.id]:{...old[s.id],[k]:e.target.value}}))} placeholder={k==="score"?"Score":k==="max_score"?"100":"Optional"}/></td>)}
    </tr>)}</tbody>
   </table></div>
   <div style={{display:"flex",gap:10,flexWrap:"wrap",marginTop:14}}><button style={primary} disabled={busy} onClick={()=>void saveDraft()}>Save draft results</button>{role==="institution_admin"&&<button style={secondary} disabled={busy} onClick={()=>void publish()}>Publish term results</button>}</div>
   <p style={{fontSize:12,color:"#756b80",marginBottom:0}}>Only students in the selected school roster class are listed. Published scores are locked against draft edits.</p>
  </section>
  {role==="institution_admin"&&<section style={panel}>
   <h2 style={{fontSize:18,fontWeight:750,marginTop:0}}>Promote students</h2>
   <p style={{fontSize:13,color:"#71677b"}}>Select current students and a destination class in an active academic session. Each move is recorded in the promotion history.</p>
   <label style={field}>Destination class<select style={input} value={targetClass} onChange={e=>setTargetClass(e.target.value)}><option value="">Choose class</option>{classes.map(c=><option key={c.id} value={c.id}>{c.name} · {sessions.find(s=>s.id===c.academic_session_id)?.name??"Session"}</option>)}</select></label>
   <label style={{...field,marginTop:12}}>Promotion reason<textarea style={{...input,minHeight:70}} value={reason} onChange={e=>setReason(e.target.value)}/></label>
   <div style={{display:"flex",gap:12,flexWrap:"wrap",margin:"14px 0"}}>{students.map(s=><label key={s.id} style={{display:"flex",gap:7,alignItems:"center",fontSize:13}}><input type="checkbox" checked={selected.includes(s.id)} onChange={()=>toggle(s.id)}/>{s.full_name}</label>)}</div>
   <button style={primary} disabled={busy||!selected.length||!targetClass} onClick={()=>void promote()}>Promote selected ({selected.length})</button>
  </section>}
  {role==="institution_admin"&&<section style={panel}><h2 style={{fontSize:18,fontWeight:750,marginTop:0}}>Promotion history</h2>{history.length===0?<p style={{color:"#71677b"}}>No promotion records yet.</p>:<div style={{overflowX:"auto"}}><table style={{width:"100%",borderCollapse:"collapse",fontSize:13}}><thead><tr>{["Student","From","To","Reason","Date","Approved by"].map(x=><th key={x} style={{textAlign:"left",padding:8,borderBottom:"1px solid #e8e1ef"}}>{x}</th>)}</tr></thead><tbody>{history.map(h=><tr key={h.id}>{[h.full_name,h.from_class??"Unassigned",h.to_class,h.reason,new Date(h.promoted_at).toLocaleDateString(),h.promoted_by].map((v,i)=><td key={i} style={{padding:8,borderBottom:"1px solid #f0ebf4"}}>{v}</td>)}</tr>)}</tbody></table></div>}</section>}
 </main></AppShell>;
}
