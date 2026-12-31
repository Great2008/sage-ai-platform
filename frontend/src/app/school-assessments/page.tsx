"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch, SageApiError } from "@/lib/api";

type StudentAssessment = {
  id: string; title: string; subject: string; instructions: string | null;
  questions: { id: string; prompt: string; options: string[] }[];
  opens_at: string; due_at: string; max_attempts: number; status: string;
  class_name: string; attempts_used: number; best_score: number | null; can_attempt: boolean;
};
type Submission = { id: string; score: number; correct_count: number; total_questions: number; attempt_number: number; submitted_at: string };

export default function SchoolAssessmentsPage() {
  const [items,setItems]=useState<StudentAssessment[]>([]);
  const [active,setActive]=useState<StudentAssessment|null>(null);
  const [answers,setAnswers]=useState<Record<string,number>>({});
  const [result,setResult]=useState<Submission|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [independentLearner,setIndependentLearner]=useState(false);

  async function load(){
    setLoading(true);setError("");
    try{
      const profile=await getAuthenticatedProfile();
      if(profile.role!=="student")throw new Error("This page is for enrolled students.");
      const data=await sageApiFetch<{assessments:StudentAssessment[]}>("/api/v1/institution-assessments/student");
      setItems(data.assessments);
    }catch(e){
      if(e instanceof SageApiError && e.status===403){setIndependentLearner(true);setError("School assessments are available only to students with an active school enrolment.");}
      else setError(e instanceof Error?e.message:"Could not load your class assessments.");
    }
    finally{setLoading(false);}
  }
  useEffect(()=>{void load();},[]);

  async function submit(){
    if(!active||Object.keys(answers).length!==active.questions.length)return;
    setBusy(true);setError("");setNotice("");
    try{
      const data=await sageApiFetch<{attempt:Submission}>(`/api/v1/institution-assessments/${active.id}/submit`,{
        method:"POST",body:JSON.stringify({answers})
      });
      setResult(data.attempt);setNotice("Your answers have been submitted and scored.");
      setActive(null);setAnswers({});await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not submit your assessment.");}
    finally{setBusy(false);}
  }

  return <AppShell title="My Assessments"><main style={{maxWidth:900,margin:"0 auto",padding:"16px 0 48px"}}>
    <div style={{marginBottom:24}}><div style={{fontSize:12,fontWeight:800,letterSpacing:1,color:"#6b4b8e"}}>LEARNING</div><h1 style={{fontSize:28,color:"#2b2035",margin:"6px 0"}}>My class assessments</h1><p style={{color:"#6b6472",lineHeight:1.6}}>Complete assessments assigned to your currently enrolled classes and review your scores.</p></div>
    {error&&<p role="alert" style={{background:"#fff0f0",color:"#a23b3b",padding:12,borderRadius:9}}>{error}{independentLearner&&<> <Link href="/assessments" style={{color:"#4b267d",fontWeight:700}}>Open independent assessments</Link></>}</p>}
    {notice&&<p role="status" style={{background:"#edf7f0",color:"#176b40",padding:12,borderRadius:9}}>{notice}</p>}
    {result&&<section style={{background:"#f5f0fa",border:"1px solid #e2d6ef",borderRadius:14,padding:18,marginBottom:18}}><strong>Latest submission</strong><div style={{fontSize:28,fontWeight:800,color:"#4b267d",marginTop:6}}>{result.score}%</div><p style={{margin:"4px 0",color:"#5f5668"}}>{result.correct_count} of {result.total_questions} correct · Attempt {result.attempt_number}</p></section>}
    {active?<section style={{background:"#fff",border:"1px solid #e8e1ef",borderRadius:16,padding:22}}>
      <button type="button" onClick={()=>{setActive(null);setAnswers({});}} style={{border:0,background:"transparent",color:"#4b267d",fontWeight:700,cursor:"pointer",padding:0}}>← Back to assessments</button>
      <h2 style={{color:"#30243b",marginBottom:4}}>{active.title}</h2><p style={{color:"#6b6472",marginTop:0}}>{active.class_name} · {active.subject}</p>
      {active.instructions&&<p style={{background:"#f8f6fa",padding:12,borderRadius:9,color:"#51465f"}}>{active.instructions}</p>}
      {active.questions.map((q,i)=><section key={q.id} style={{borderTop:"1px solid #eee9f2",padding:"18px 0"}}><h3 style={{fontSize:16,color:"#30243b"}}>{i+1}. {q.prompt}</h3><div style={{display:"grid",gap:8}}>{q.options.map((option,j)=><label key={j} style={{display:"flex",gap:9,alignItems:"center",padding:10,border:"1px solid #e8e1ef",borderRadius:9,cursor:"pointer"}}><input type="radio" name={q.id} checked={answers[q.id]===j} onChange={()=>setAnswers(v=>({...v,[q.id]:j}))}/><span>{option}</span></label>)}</div></section>)}
      <button type="button" disabled={busy||Object.keys(answers).length!==active.questions.length} onClick={()=>void submit()} style={{border:0,borderRadius:9,padding:"11px 16px",background:"#4b267d",color:"#fff",fontWeight:700,cursor:"pointer",opacity:busy||Object.keys(answers).length!==active.questions.length?0.55:1}}>{busy?"Submitting…":"Submit answers"}</button>
      <p style={{fontSize:12,color:"#777"}}>You have answered {Object.keys(answers).length} of {active.questions.length} questions. Your answers cannot be changed after submission.</p>
    </section>:loading?<p>Loading assessments…</p>:items.length===0?<p style={{color:"#6b6472"}}>There are no published assessments for your active classes yet.</p>:items.map(a=><article key={a.id} style={{background:"#fff",border:"1px solid #e8e1ef",borderRadius:14,padding:18,marginBottom:12}}>
      <div style={{display:"flex",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}><div><strong style={{color:"#30243b"}}>{a.title}</strong><div style={{fontSize:13,color:"#6b6472",marginTop:5}}>{a.class_name} · {a.subject} · {a.questions.length} questions</div><div style={{fontSize:12,color:"#777",marginTop:4}}>Due {new Date(a.due_at).toLocaleString()}</div></div><div style={{textAlign:"right",fontSize:12,color:"#6b4b8e"}}>Attempts {a.attempts_used}/{a.max_attempts}{a.best_score!==null&&<div style={{fontWeight:800,marginTop:5}}>Best: {a.best_score}%</div>}</div></div>
      <button type="button" disabled={!a.can_attempt} onClick={()=>{setActive(a);setAnswers({});setResult(null);}} style={{marginTop:13,border:0,borderRadius:9,padding:"9px 14px",background:a.can_attempt?"#4b267d":"#e7e2eb",color:a.can_attempt?"#fff":"#777",fontWeight:700,cursor:a.can_attempt?"pointer":"not-allowed"}}>{a.can_attempt?"Start assessment":a.status==="closed"?"Closed":a.attempts_used>=a.max_attempts?"Attempts used":"Not currently open"}</button>
    </article>)}
  </main></AppShell>;
}
