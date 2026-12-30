"use client";

import { useEffect, useMemo, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type SchoolClass = { id: string; name: string; grade_level: string; section: string | null };
type Assignment = { id: string; subject: string; teacher_name: string };
type QuestionDraft = { prompt: string; options: string[]; correct_answer: number; explanation: string };
type SchoolAssessment = {
  id: string; class_id: string; class_name: string; teaching_assignment_id: string;
  title: string; subject: string; instructions: string | null;
  opens_at: string; due_at: string; max_attempts: number; status: string;
  questions: { id: string; prompt: string; options: string[]; correct_answer: number; explanation: string }[];
};
type Result = { attempt_id: string; student_name: string; attempt_number: number; score: number; correct_count: number; total_questions: number; submitted_at: string };

const inputStyle: React.CSSProperties = { width: "100%", padding: "10px 12px", border: "1px solid #d8d1df", borderRadius: 9, background: "#fff", color: "#282230", boxSizing: "border-box" };
const buttonStyle: React.CSSProperties = { border: 0, borderRadius: 9, padding: "10px 14px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const initialQuestions = (): QuestionDraft[] => [0,1,2].map(() => ({ prompt: "", options: ["","","",""], correct_answer: 0, explanation: "" }));

export default function InstitutionAssessmentsPage() {
  const [classes,setClasses]=useState<SchoolClass[]>([]);
  const [assignments,setAssignments]=useState<Assignment[]>([]);
  const [assessments,setAssessments]=useState<SchoolAssessment[]>([]);
  const [classId,setClassId]=useState("");
  const [assignmentId,setAssignmentId]=useState("");
  const [title,setTitle]=useState("");
  const [instructions,setInstructions]=useState("");
  const [opensAt,setOpensAt]=useState("");
  const [dueAt,setDueAt]=useState("");
  const [maxAttempts,setMaxAttempts]=useState("1");
  const [questions,setQuestions]=useState<QuestionDraft[]>(initialQuestions);
  const [results,setResults]=useState<Record<string,Result[]>>({});
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");

  async function load() {
    setLoading(true); setError("");
    try {
      const profile=await getAuthenticatedProfile();
      if (!["institution_admin","teacher"].includes(profile.role ?? "")) throw new Error("This page is for school administrators and teachers.");
      const [classData,assessmentData]=await Promise.all([
        sageApiFetch<{classes:SchoolClass[]}>("/api/v1/institutions/academic/classes"),
        sageApiFetch<{assessments:SchoolAssessment[]}>("/api/v1/institution-assessments/teacher")
      ]);
      setClasses(classData.classes); setAssessments(assessmentData.assessments);
      if (!classId && classData.classes[0]) setClassId(classData.classes[0].id);
    } catch(e) { setError(e instanceof Error ? e.message : "Could not load school assessments."); }
    finally { setLoading(false); }
  }
  useEffect(()=>{void load();},[]);
  useEffect(()=>{
    if(!classId)return;
    sageApiFetch<{assignments:Assignment[]}>(`/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/assignments`)
      .then(data=>{setAssignments(data.assignments);setAssignmentId(data.assignments[0]?.id ?? "");})
      .catch(e=>setError(e instanceof Error?e.message:"Could not load teaching assignments."));
  },[classId]);

  const selectedAssignment=assignments.find(x=>x.id===assignmentId);
  const canCreate=!!classId&&!!assignmentId&&!!title.trim()&&questions.length>=3&&questions.every(q=>q.prompt.trim()&&q.explanation.trim()&&q.options.length>=2&&q.options.every(x=>x.trim())&&q.correct_answer<q.options.length)&&!!opensAt&&!!dueAt;

  function updateQuestion(index:number,patch:Partial<QuestionDraft>){
    setQuestions(current=>current.map((q,i)=>i===index?{...q,...patch}:q));
  }
  async function createDraft(){
    if(!canCreate)return;
    setBusy(true);setError("");setNotice("");
    try{
      const response=await sageApiFetch<{assessment:{id:string}}>("/api/v1/institution-assessments",{
        method:"POST",body:JSON.stringify({
          class_id:classId,teaching_assignment_id:assignmentId,title:title.trim(),
          subject:selectedAssignment?.subject,instructions:instructions.trim()||null,
          questions,opens_at:new Date(opensAt).toISOString(),due_at:new Date(dueAt).toISOString(),
          max_attempts:Number(maxAttempts)
        })
      });
      setNotice("Draft saved. Review it and publish when it is ready.");
      setTitle("");setInstructions("");setQuestions(initialQuestions());await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not save assessment.");}
    finally{setBusy(false);}
  }
  async function publish(id:string){
    setBusy(true);setError("");setNotice("");
    try{await sageApiFetch(`/api/v1/institution-assessments/${id}/publish`,{method:"POST"});setNotice("Assessment published to the class.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not publish assessment.");}
    finally{setBusy(false);}
  }
  async function showResults(id:string){
    setError("");
    try{const data=await sageApiFetch<{results:Result[]}>(`/api/v1/institution-assessments/${id}/results`);setResults(current=>({...current,[id]:data.results}));}
    catch(e){setError(e instanceof Error?e.message:"Could not load results.");}
  }

  return <AppShell title="Class Assessments"><main style={{maxWidth:1050,margin:"0 auto",padding:"16px 0 48px"}}>
    <div style={{marginBottom:24}}><div style={{fontSize:12,fontWeight:800,letterSpacing:1,color:"#6b4b8e"}}>SCHOOL LEARNING</div><h1 style={{fontSize:28,color:"#2b2035",margin:"6px 0"}}>Class assessments</h1><p style={{color:"#6b6472",lineHeight:1.6}}>Create objective assessments for your assigned classes, publish them to enrolled learners and review their scores.</p></div>
    {error&&<p role="alert" style={{background:"#fff0f0",color:"#a23b3b",padding:12,borderRadius:9}}>{error}</p>}
    {notice&&<p role="status" style={{background:"#edf7f0",color:"#176b40",padding:12,borderRadius:9}}>{notice}</p>}
    <section style={{background:"#fff",border:"1px solid #e8e1ef",borderRadius:16,padding:22,marginBottom:24}}>
      <h2 style={{marginTop:0,color:"#30243b"}}>Create an assessment</h2>
      <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(190px,1fr))",gap:12}}>
        <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700}}>Class<select value={classId} onChange={e=>setClassId(e.target.value)} style={inputStyle}><option value="">Choose class</option>{classes.map(c=><option key={c.id} value={c.id}>{c.name} · {c.grade_level}</option>)}</select></label>
        <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700}}>Subject assignment<select value={assignmentId} onChange={e=>setAssignmentId(e.target.value)} style={inputStyle}><option value="">Choose assignment</option>{assignments.map(a=><option key={a.id} value={a.id}>{a.subject} · {a.teacher_name}</option>)}</select></label>
        <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700}}>Assessment title<input value={title} onChange={e=>setTitle(e.target.value)} maxLength={200} placeholder="e.g. Algebra test 1" style={inputStyle}/></label>
        <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700}}>Maximum attempts<select value={maxAttempts} onChange={e=>setMaxAttempts(e.target.value)} style={inputStyle}>{[1,2,3,4,5].map(n=><option key={n}>{n}</option>)}</select></label>
        <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700}}>Opens at<input type="datetime-local" value={opensAt} onChange={e=>setOpensAt(e.target.value)} style={inputStyle}/></label>
        <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700}}>Due at<input type="datetime-local" value={dueAt} onChange={e=>setDueAt(e.target.value)} style={inputStyle}/></label>
      </div>
      <label style={{display:"grid",gap:6,fontSize:13,fontWeight:700,marginTop:12}}>Instructions<textarea value={instructions} onChange={e=>setInstructions(e.target.value)} rows={2} maxLength={2000} style={inputStyle}/></label>
      <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,margin:"22px 0 10px"}}><h3 style={{margin:0,color:"#30243b"}}>Questions ({questions.length})</h3><button type="button" onClick={()=>setQuestions(q=>[...q,{prompt:"",options:["","","",""],correct_answer:0,explanation:""}])} disabled={questions.length>=50} style={{...buttonStyle,background:"#eee7f5",color:"#4b267d"}}>Add question</button></div>
      {questions.map((q,i)=><div key={i} style={{borderTop:"1px solid #eee9f2",padding:"16px 0"}}>
        <div style={{display:"flex",justifyContent:"space-between",gap:12,alignItems:"center"}}><strong style={{color:"#4b267d"}}>Question {i+1}</strong>{questions.length>3&&<button type="button" onClick={()=>setQuestions(v=>v.filter((_,j)=>j!==i))} style={{border:0,background:"transparent",color:"#a23b3b",cursor:"pointer"}}>Remove</button>}</div>
        <input aria-label={`Question ${i+1} prompt`} value={q.prompt} onChange={e=>updateQuestion(i,{prompt:e.target.value})} placeholder="Enter the question" style={{...inputStyle,margin:"8px 0"}}/>
        <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(180px,1fr))",gap:8}}>
          {q.options.map((option,j)=><label key={j} style={{display:"flex",gap:7,alignItems:"center",fontSize:13}}><input type="radio" name={`correct-${i}`} checked={q.correct_answer===j} onChange={()=>updateQuestion(i,{correct_answer:j})}/><input aria-label={`Question ${i+1} option ${j+1}`} value={option} onChange={e=>updateQuestion(i,{options:q.options.map((v,k)=>k===j?e.target.value:v)})} placeholder={`Option ${j+1}`} style={inputStyle}/></label>)}
        </div>
        <input aria-label={`Question ${i+1} explanation`} value={q.explanation} onChange={e=>updateQuestion(i,{explanation:e.target.value})} placeholder="Explanation shown after submission" style={{...inputStyle,marginTop:8}}/>
      </div>)}
      <button type="button" disabled={!canCreate||busy} onClick={()=>void createDraft()} style={{...buttonStyle,opacity:!canCreate||busy?.55:1}}>{busy?"Saving…":"Save assessment draft"}</button>
      <p style={{fontSize:12,color:"#777",marginBottom:0}}>This first release supports automatically marked multiple-choice questions. The answer key is never sent to learners before submission.</p>
    </section>
    <section><h2 style={{color:"#30243b"}}>Your class assessments</h2>{loading?<p>Loading assessments…</p>:assessments.length===0?<p style={{color:"#6b6472"}}>No assessments have been created yet.</p>:assessments.map(a=><article key={a.id} style={{background:"#fff",border:"1px solid #e8e1ef",borderRadius:14,padding:18,marginBottom:12}}>
      <div style={{display:"flex",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}><div><strong style={{color:"#30243b"}}>{a.title}</strong><div style={{fontSize:13,color:"#6b6472",marginTop:5}}>{a.class_name} · {a.subject} · {a.questions.length} questions</div><div style={{fontSize:12,color:"#777",marginTop:4}}>Due {new Date(a.due_at).toLocaleString()}</div></div><span style={{fontSize:12,fontWeight:800,color:a.status==="published"?"#176b40":"#6b4b8e"}}>{a.status.toUpperCase()}</span></div>
      <div style={{display:"flex",gap:8,marginTop:14,flexWrap:"wrap"}}>{a.status==="draft"&&<button type="button" disabled={busy} onClick={()=>void publish(a.id)} style={buttonStyle}>Publish to class</button>}<button type="button" onClick={()=>void showResults(a.id)} style={{...buttonStyle,background:"#eee7f5",color:"#4b267d"}}>View results</button></div>
      {results[a.id]&&<div style={{marginTop:14,overflowX:"auto"}}><table style={{width:"100%",borderCollapse:"collapse",fontSize:13}}><thead><tr><th style={{textAlign:"left",padding:8}}>Student</th><th style={{padding:8}}>Attempt</th><th style={{padding:8}}>Score</th><th style={{padding:8}}>Submitted</th></tr></thead><tbody>{results[a.id].map(r=><tr key={r.attempt_id}><td style={{padding:8,borderTop:"1px solid #eee"}}>{r.student_name}</td><td style={{padding:8,textAlign:"center",borderTop:"1px solid #eee"}}>{r.attempt_number}</td><td style={{padding:8,textAlign:"center",borderTop:"1px solid #eee"}}>{r.score}%</td><td style={{padding:8,textAlign:"center",borderTop:"1px solid #eee"}}>{new Date(r.submitted_at).toLocaleString()}</td></tr>)}</tbody></table>{results[a.id].length===0&&<p>No submissions yet.</p>}</div>}
    </article>)}</section>
  </main></AppShell>;
}
