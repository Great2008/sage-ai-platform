"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type SchoolClass={id:string;name:string;academic_session_id:string};
type Session={id:string;name:string};
type FeeSchedule={id:string;title:string;term:string;status:string;class_name:string;academic_session:string;items:{label:string;amount:string}[];total_amount:string};
type Invoice={id:string;invoice_number:string;student_name:string;admission_number:string;class_name:string;term:string;academic_session_name:string;total_amount:string;amount_paid:string;balance:string;status:string};
type Summary={invoice_count:number;invoiced:string;collected:string;outstanding:string};
type Receipt=Record<string,string>;
const panel:React.CSSProperties={background:"#fff",border:"1px solid #e8e1ef",borderRadius:14,padding:18,marginBottom:16};
const field:React.CSSProperties={display:"grid",gap:5,fontSize:13,fontWeight:650,color:"#4c4058"};
const input:React.CSSProperties={width:"100%",boxSizing:"border-box",padding:"9px 11px",border:"1px solid #ded6e7",borderRadius:8,background:"#fff",color:"#30243b"};
const primary:React.CSSProperties={border:0,borderRadius:8,padding:"10px 14px",background:"#4b267d",color:"#fff",fontWeight:700,cursor:"pointer"};
const secondary:React.CSSProperties={border:"1px solid #d8cde3",borderRadius:8,padding:"9px 12px",background:"#fff",color:"#4b267d",fontWeight:700,cursor:"pointer"};
const money=(v:string|number)=>"₦"+Number(v||0).toLocaleString("en-NG",{minimumFractionDigits:2,maximumFractionDigits:2});

export default function SchoolFinancePage(){
 const [role,setRole]=useState("");
 const [classes,setClasses]=useState<SchoolClass[]>([]);
 const [sessions,setSessions]=useState<Session[]>([]);
 const [classId,setClassId]=useState("");
 const [term,setTerm]=useState("First Term");
 const [title,setTitle]=useState("School fees");
 const [dueDate,setDueDate]=useState("");
 const [items,setItems]=useState([{label:"Tuition",amount:""}]);
 const [schedules,setSchedules]=useState<FeeSchedule[]>([]);
 const [invoices,setInvoices]=useState<Invoice[]>([]);
 const [summary,setSummary]=useState<Summary|null>(null);
 const [receipt,setReceipt]=useState<Receipt|null>(null);
 const [paymentInvoice,setPaymentInvoice]=useState("");
 const [paymentAmount,setPaymentAmount]=useState("");
 const [method,setMethod]=useState("bank_transfer");
 const [reference,setReference]=useState("");
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");

 async function refresh(){
  const results=await Promise.all([
   sageApiFetch<{fee_schedules:FeeSchedule[]}>("/api/v1/institution-finance/fee-schedules"),
   sageApiFetch<{invoices:Invoice[]}>("/api/v1/institution-finance/invoices"),
   sageApiFetch<Summary>("/api/v1/institution-finance/summary")
  ]);
  setSchedules(results[0].fee_schedules);setInvoices(results[1].invoices);setSummary(results[2]);
 }
 useEffect(()=>{(async()=>{try{
  const profile=await getAuthenticatedProfile();setRole(profile.role??"");
  if(profile.role!=="institution_admin")throw new Error("Only school administrators can access school finance.");
  const result=await Promise.all([
   sageApiFetch<{classes:SchoolClass[]}>("/api/v1/institutions/academic/classes"),
   sageApiFetch<{sessions:Session[]}>("/api/v1/institutions/academic/sessions")
  ]);
  setClasses(result[0].classes);setSessions(result[1].sessions);
  if(result[0].classes[0])setClassId(result[0].classes[0].id);
  await refresh();
 }catch(e){setError(e instanceof Error?e.message:"Unable to load school finance.");}finally{setLoading(false);}})();},[]);
 const selectedClass=classes.find(c=>c.id===classId);
 const addItem=()=>setItems(old=>[...old,{label:"",amount:""}]);
 const saveSchedule=async()=>{
  if(!selectedClass||!term.trim()||!title.trim())return setError("Choose a class and complete the fee schedule details.");
  const clean=items.filter(i=>i.label.trim()&&Number(i.amount)>0);
  if(!clean.length)return setError("Add at least one fee item with a positive amount.");
  setBusy(true);setError("");setNotice("");
  try{
   const created=await sageApiFetch<{fee_schedule_id:string}>("/api/v1/institution-finance/fee-schedules",{method:"POST",body:JSON.stringify({class_id:classId,academic_session_id:selectedClass.academic_session_id,term,title,due_date:dueDate||null,items:clean.map(i=>({label:i.label,amount:Number(i.amount)}))})});
   await sageApiFetch("/api/v1/institution-finance/fee-schedules/"+created.fee_schedule_id+"/publish",{method:"POST"});
   const issued=await sageApiFetch<{issued:number}>("/api/v1/institution-finance/fee-schedules/"+created.fee_schedule_id+"/issue",{method:"POST"});
   setNotice("Fee schedule published. "+issued.issued+" student invoice(s) issued.");
   setItems([{label:"Tuition",amount:""}]);await refresh();
  }catch(e){setError(e instanceof Error?e.message:"Could not create fee schedule.");}finally{setBusy(false);}
 };
 const recordPayment=async()=>{
  if(!paymentInvoice||Number(paymentAmount)<=0)return setError("Choose an invoice and enter a valid payment amount.");
  setBusy(true);setError("");setNotice("");
  try{
   const result=await sageApiFetch<{receipt:{id:string;receipt_number:string;balance:string}}>("/api/v1/institution-finance/payments",{method:"POST",body:JSON.stringify({invoice_id:paymentInvoice,amount:Number(paymentAmount),method,reference:reference||null})});
   const receiptData=await sageApiFetch<{receipt:Receipt}>("/api/v1/institution-finance/receipts/"+result.receipt.id);
   setReceipt(receiptData.receipt);
   setNotice("Payment recorded. Receipt "+result.receipt.receipt_number+". Remaining balance "+money(result.receipt.balance)+".");
   setPaymentAmount("");setReference("");setPaymentInvoice("");await refresh();
  }catch(e){setError(e instanceof Error?e.message:"Could not record payment.");}finally{setBusy(false);}
 };
 return <AppShell title="School Finance"><main style={{maxWidth:1100,margin:"0 auto",padding:24,color:"#30243b"}}>
  <h1 style={{fontSize:28,fontWeight:800}}>School Finance</h1>
  <p style={{color:"#70647b"}}>Manage class fee schedules, student invoices, recorded payments and receipts.</p>
  <p style={{fontSize:13,color:"#766b80"}}>This records payments received by the school. It does not process card, bank or wallet payments.</p>
  {error&&<p role="alert" style={{color:"#a12828"}}>{error}</p>}{notice&&<p role="status" style={{color:"#236b42"}}>{notice}</p>}
  {loading?<p>Loading finance records…</p>:role==="institution_admin"&&<>
   <section style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(180px,1fr))",gap:12,margin:"18px 0"}}>
    {[["Invoices",String(summary?.invoice_count??0)],["Total invoiced",money(summary?.invoiced??"0")],["Collected",money(summary?.collected??"0")],["Outstanding",money(summary?.outstanding??"0")]].map(([label,value])=><article key={label} style={panel}><small style={{color:"#70647b"}}>{label}</small><h2 style={{fontSize:22,margin:"8px 0 0"}}>{value}</h2></article>)}
   </section>
   <section style={panel}>
    <h2 style={{fontSize:19,fontWeight:750}}>Create a fee schedule</h2>
    <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(180px,1fr))",gap:12}}>
     <label style={field}>Class<select style={input} value={classId} onChange={e=>setClassId(e.target.value)}>{classes.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
     <label style={field}>Academic session<input style={input} value={sessions.find(s=>s.id===selectedClass?.academic_session_id)?.name??""} readOnly/></label>
     <label style={field}>Term<input style={input} value={term} onChange={e=>setTerm(e.target.value)}/></label>
     <label style={field}>Schedule title<input style={input} value={title} onChange={e=>setTitle(e.target.value)}/></label>
     <label style={field}>Due date<input style={input} type="date" value={dueDate} onChange={e=>setDueDate(e.target.value)}/></label>
    </div>
    <h3 style={{fontSize:15,marginTop:18}}>Fee items</h3>
    {items.map((item,index)=><div key={index} style={{display:"grid",gridTemplateColumns:"2fr 1fr",gap:10,marginBottom:8}}>
     <input aria-label="Fee item" style={input} placeholder="e.g. Tuition" value={item.label} onChange={e=>setItems(old=>old.map((x,i)=>i===index?{...x,label:e.target.value}:x))}/>
     <input aria-label="Amount in naira" style={input} type="number" min="0.01" step="0.01" placeholder="Amount (₦)" value={item.amount} onChange={e=>setItems(old=>old.map((x,i)=>i===index?{...x,amount:e.target.value}:x))}/>
    </div>)}
    <div style={{display:"flex",gap:10,flexWrap:"wrap",marginTop:12}}><button style={secondary} onClick={addItem}>Add fee item</button><button style={primary} disabled={busy} onClick={saveSchedule}>{busy?"Working…":"Publish schedule & issue invoices"}</button></div>
   </section>
   <section style={panel}>
    <h2 style={{fontSize:19,fontWeight:750}}>Fee schedules</h2>
    {schedules.length===0?<p>No fee schedules created yet.</p>:schedules.map(s=><div key={s.id} style={{padding:"12px 0",borderBottom:"1px solid #eee8f3"}}><strong>{s.title} · {s.class_name}</strong><p style={{margin:"4px 0",color:"#70647b"}}>{s.academic_session} · {s.term} · {s.status} · {money(s.total_amount)}</p><small>{s.items.map(i=>i.label+": "+money(i.amount)).join(" · ")}</small></div>)}
   </section>
   <section style={panel}>
    <h2 style={{fontSize:19,fontWeight:750}}>Record a payment</h2>
    <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(180px,1fr))",gap:12}}>
     <label style={field}>Invoice<select style={input} value={paymentInvoice} onChange={e=>setPaymentInvoice(e.target.value)}><option value="">Choose unpaid invoice</option>{invoices.filter(i=>Number(i.balance)>0&&i.status!=="void").map(i=><option key={i.id} value={i.id}>{i.invoice_number+" · "+i.student_name+" · balance "+money(i.balance)}</option>)}</select></label>
     <label style={field}>Amount (₦)<input style={input} type="number" min="0.01" step="0.01" value={paymentAmount} onChange={e=>setPaymentAmount(e.target.value)}/></label>
     <label style={field}>Payment method<select style={input} value={method} onChange={e=>setMethod(e.target.value)}>{["cash","bank_transfer","pos","cheque","other"].map(m=><option key={m} value={m}>{m.replace("_"," ")}</option>)}</select></label>
     <label style={field}>Payment reference<input style={input} value={reference} onChange={e=>setReference(e.target.value)} placeholder="Optional transaction reference"/></label>
    </div>
    <button style={{...primary,marginTop:14}} disabled={busy} onClick={recordPayment}>{busy?"Saving…":"Record payment & generate receipt"}</button>
   </section>
   {receipt&&<section style={panel} id="payment-receipt"><h2 style={{fontSize:19,fontWeight:750}}>Payment receipt</h2><p><strong>{receipt.school_name}</strong></p><p>Receipt: {receipt.receipt_number} · Invoice: {receipt.invoice_number}</p><p>{receipt.student_name} · {receipt.admission_number}</p><p>{receipt.class_name} · {receipt.term} · {receipt.academic_session_name}</p><p>Amount received: <strong>{money(receipt.amount)}</strong> · Method: {receipt.method}</p><p>Reference: {receipt.reference||"—"} · Date: {new Date(receipt.paid_at).toLocaleString("en-NG")}</p><button style={secondary} onClick={()=>window.print()}>Print / Save receipt</button></section>}
   <section style={panel}>
    <h2 style={{fontSize:19,fontWeight:750}}>Student invoices</h2>
    {invoices.length===0?<p>No invoices issued yet.</p>:<div style={{overflowX:"auto"}}><table style={{width:"100%",borderCollapse:"collapse",textAlign:"left",fontSize:13}}><thead><tr>{["Invoice","Student","Class / term","Total","Paid","Balance","Status"].map(h=><th key={h} style={{padding:9,borderBottom:"1px solid #e8e1ef"}}>{h}</th>)}</tr></thead><tbody>{invoices.map(i=><tr key={i.id}><td style={{padding:9}}>{i.invoice_number}</td><td style={{padding:9}}>{i.student_name}<br/><small>{i.admission_number}</small></td><td style={{padding:9}}>{i.class_name}<br/><small>{i.term+" · "+i.academic_session_name}</small></td><td style={{padding:9}}>{money(i.total_amount)}</td><td style={{padding:9}}>{money(i.amount_paid)}</td><td style={{padding:9}}>{money(i.balance)}</td><td style={{padding:9}}>{i.status}</td></tr>)}</tbody></table></div>}
   </section>
  </>}
 </main></AppShell>;
}
