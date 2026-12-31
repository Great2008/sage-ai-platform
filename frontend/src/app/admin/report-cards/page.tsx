"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type SchoolClass = { id: string; name: string; academic_session_id: string; grade_level: string };
type AcademicSession = { id: string; name: string; is_current: boolean };
type GradeBand = { minimum_score: number; grade: string; remark: string };
type Configuration = {
  school_name: string | null; school_address: string | null; logo_url: string | null;
  primary_colour: string; show_attendance: boolean; show_class_position: boolean;
  show_teacher_comment: boolean; show_principal_comment: boolean; show_behaviour: boolean;
  show_skills: boolean; show_next_term_begins: boolean; grading_scale: GradeBand[];
  subject_weights: Record<string, number>; custom_fields: string[];
};
type Template = { id: string; name: string; configuration: Configuration; is_default: boolean };
type ReportCard = { id: string; student_name: string; class_name: string; status: string; published_at: string | null; withheld_reason?: string | null; withholding_history?: {action:string;reason:string;created_at:string;actor_user_id:string;actor_name?:string|null}[]; snapshot?: { attendance?: string | null; class_position?: string | null; teacher_comment?: string | null; principal_comment?: string | null; next_term_begins?: string | null; behaviour?: Record<string,string>; skills?: Record<string,string>; custom_fields?: Record<string,string> } };

const defaults: Configuration = {
  school_name: "", school_address: "", logo_url: "", primary_colour: "#4b267d",
  show_attendance: true, show_class_position: false, show_teacher_comment: true,
  show_principal_comment: true, show_behaviour: true, show_skills: true,
  show_next_term_begins: true,
  grading_scale: [
    { minimum_score: 80, grade: "A", remark: "Excellent" },
    { minimum_score: 70, grade: "B", remark: "Very good" },
    { minimum_score: 60, grade: "C", remark: "Good" },
    { minimum_score: 50, grade: "D", remark: "Pass" },
    { minimum_score: 0, grade: "F", remark: "Needs improvement" },
  ],
  subject_weights: {}, custom_fields: [],
};
const panel: React.CSSProperties = { background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 20, marginBottom: 16 };
const field: React.CSSProperties = { display: "grid", gap: 6, color: "#4c4058", fontSize: 13, fontWeight: 700 };
const input: React.CSSProperties = { width: "100%", boxSizing: "border-box", padding: "10px 12px", border: "1px solid #ded6e7", borderRadius: 9, background: "#fff", color: "#30243b" };
const primary: React.CSSProperties = { border: 0, borderRadius: 9, padding: "10px 14px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const secondary: React.CSSProperties = { border: "1px solid #d8cde3", borderRadius: 9, padding: "10px 14px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };

export default function SchoolReportCardsPage() {
  const [role, setRole] = useState("");
  const [templateName, setTemplateName] = useState("School report card");
  const [config, setConfig] = useState<Configuration>(defaults);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [sessions, setSessions] = useState<AcademicSession[]>([]);
  const [classId, setClassId] = useState("");
  const [term, setTerm] = useState("First Term");
  const [reports, setReports] = useState<ReportCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [bandText, setBandText] = useState("80|A|Excellent\n70|B|Very good\n60|C|Good\n50|D|Pass\n0|F|Needs improvement");
  const [customFieldText, setCustomFieldText] = useState("");
  const [subjectWeightText, setSubjectWeightText] = useState("");
  const [termStartsOn, setTermStartsOn] = useState("");
  const [termEndsOn, setTermEndsOn] = useState("");
  const [draftEdits, setDraftEdits] = useState<Record<string, Record<string, string>>>({});
  const [withholdReasons, setWithholdReasons] = useState<Record<string, string>>({});

  const selectedClass = classes.find(item => item.id === classId);
  const selectedSession = sessions.find(item => item.id === selectedClass?.academic_session_id);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const profile = await getAuthenticatedProfile();
      setRole(profile.role ?? "");
      if (profile.role !== "institution_admin" && profile.role !== "teacher") throw new Error("Only authorised school staff can manage report cards.");
      const [templateData, classData, sessionData] = await Promise.all([
        sageApiFetch<{ template: Template | null }>("/api/v1/institution-report-cards/template"),
        sageApiFetch<{ classes: SchoolClass[] }>("/api/v1/institutions/academic/classes"),
        sageApiFetch<{ sessions: AcademicSession[] }>("/api/v1/institutions/academic/sessions"),
      ]);
      setClasses(classData.classes); setSessions(sessionData.sessions);
      if (classData.classes.length) setClassId(current => current || classData.classes[0].id);
      if (templateData.template) {
        const item = templateData.template;
        setTemplateName(item.name); setConfig(item.configuration);
        setBandText(item.configuration.grading_scale.map(b => [b.minimum_score,b.grade,b.remark].join("|")).join("\n"));
        setCustomFieldText(item.configuration.custom_fields.join(", "));
        setSubjectWeightText(Object.entries(item.configuration.subject_weights ?? {}).map(([subject,weight])=>subject+"|"+weight).join("\n"));
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load report card settings."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function saveTemplate() {
    setBusy(true); setError(""); setNotice("");
    try {
      const grading_scale = bandText.split("\n").map(line => {
        const [minimum, grade, remark] = line.split("|").map(part => part.trim());
        if (!minimum || !grade || !remark || !Number.isInteger(Number(minimum))) throw new Error("Use one grade band per line: minimum score | grade | remark.");
        return { minimum_score: Number(minimum), grade, remark };
      });
      const subject_weights: Record<string, number> = {};
      for (const line of subjectWeightText.split("\n").filter(value => value.trim())) {
        const [subject, weight] = line.split("|").map(value => value.trim());
        const numericWeight = Number(weight);
        if (!subject || !Number.isFinite(numericWeight) || numericWeight <= 0 || numericWeight > 100) {
          throw new Error("Use one subject weight per line: subject | weight (greater than 0 and up to 100).");
        }
        subject_weights[subject] = numericWeight;
      }
      const configuration = { ...config, grading_scale, subject_weights, custom_fields: customFieldText.split(",").map(v => v.trim()).filter(Boolean) };
      await sageApiFetch("/api/v1/institution-report-cards/template", {
        method: "PUT", body: JSON.stringify({ name: templateName, configuration }),
      });
      setNotice("Your school's report card template has been saved.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save the template."); }
    finally { setBusy(false); }
  }

  async function loadReports() {
    if (!selectedClass || !selectedSession || !term.trim()) return;
    setBusy(true); setError("");
    try {
      const params = new URLSearchParams({ class_id: selectedClass.id, academic_session_id: selectedSession.id, term });
      const data = await sageApiFetch<{ report_cards: ReportCard[] }>("/api/v1/institution-report-cards/class?" + params.toString());
      setReports(data.report_cards);
      setDraftEdits(Object.fromEntries(data.report_cards.map(item => [item.id, {
        attendance: item.snapshot?.attendance ?? "",
        class_position: item.snapshot?.class_position ?? "",
        teacher_comment: item.snapshot?.teacher_comment ?? "",
        principal_comment: item.snapshot?.principal_comment ?? "",
        next_term_begins: item.snapshot?.next_term_begins ?? "",
        behaviour: JSON.stringify(item.snapshot?.behaviour ?? {}, null, 2),
        skills: JSON.stringify(item.snapshot?.skills ?? {}, null, 2),
        custom_fields: JSON.stringify(item.snapshot?.custom_fields ?? {}, null, 2),
      }])));
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load report cards."); }
    finally { setBusy(false); }
  }

  async function generate() {
    if (!selectedClass || !selectedSession || !term.trim()) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const data = await sageApiFetch<{ count: number }>("/api/v1/institution-report-cards/generate", {
        method: "POST", body: JSON.stringify({ class_id: selectedClass.id, academic_session_id: selectedSession.id, term, term_starts_on: termStartsOn, term_ends_on: termEndsOn }),
      });
      setNotice(data.count + " draft report cards generated. Review the batch before publishing.");
      await loadReports();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not generate report cards."); }
    finally { setBusy(false); }
  }

  async function publish() {
    if (!selectedClass || !selectedSession) return;
    if (!window.confirm("Publish all draft report cards for this class and term? Students will be able to view them.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const params = new URLSearchParams({ class_id: selectedClass.id, academic_session_id: selectedSession.id, term });
      const data = await sageApiFetch<{ published_count: number }>("/api/v1/institution-report-cards/publish?" + params.toString(), { method: "POST" });
      setNotice(data.published_count + " report cards published.");
      await loadReports();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not publish report cards."); }
    finally { setBusy(false); }
  }


  async function saveDraft(item: ReportCard) {
    const values = draftEdits[item.id] ?? {};
    setBusy(true); setError(""); setNotice("");
    try {
      const payload: Record<string, unknown> = { ...values,
        behaviour: JSON.parse(values.behaviour || "{}"),
        skills: JSON.parse(values.skills || "{}"),
        custom_fields: JSON.parse(values.custom_fields || "{}"),
      };
      if (role === "teacher") {
        delete payload.principal_comment;
        delete payload.next_term_begins;
      }
      await sageApiFetch("/api/v1/institution-report-cards/" + item.id + "/draft", {
        method: "PUT", body: JSON.stringify(payload),
      });
      setNotice("Draft details saved for " + item.student_name + ".");
      await loadReports();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save report details."); }
    finally { setBusy(false); }
  }

  async function withhold(item: ReportCard) {
    const reason = (withholdReasons[item.id] ?? "").trim();
    if (reason.length < 10) { setError("Enter a clear withholding reason of at least 10 characters."); return; }
    if (!window.confirm("Withhold " + item.student_name + "'s result? The learner will no longer see it.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await sageApiFetch("/api/v1/institution-report-cards/" + item.id + "/withhold", {
        method: "POST", body: JSON.stringify({ reason }),
      });
      setNotice("Result withheld. The reason has been recorded.");
      await loadReports();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not withhold this result."); }
    finally { setBusy(false); }
  }

  async function release(item: ReportCard) {
    if (!window.confirm("Release this withheld result? Previously published results will become visible again.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await sageApiFetch("/api/v1/institution-report-cards/" + item.id + "/release", { method: "POST" });
      setNotice("Withholding lifted. The result's previous draft/published state has been restored.");
      await loadReports();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not release this result."); }
    finally { setBusy(false); }
  }

  function toggle(key: keyof Configuration, value: boolean) {
    setConfig(current => ({ ...current, [key]: value }));
  }

  return <AppShell title="School Report Cards"><main style={{ maxWidth: 1080, margin: "0 auto", padding: "16px 0 48px" }}>
    <header style={{ marginBottom: 20 }}>
      <p style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>SCHOOL LEARNING</p>
      <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>{role==="teacher"?"Complete class report cards":"Customise report cards"}</h1>
      <p style={{ color: "#6b6472", lineHeight: 1.6 }}>Set your school's grading scale, branding and the sections that appear on every learner's report.</p>
    </header>
    {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 12, borderRadius: 9 }}>{error}</p>}
    {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 12, borderRadius: 9 }}>{notice}</p>}
    {loading ? <p>Loading school settings…</p> : <>
      <section style={panel}>
        <h2 style={{ marginTop: 0, color: "#30243b" }}>School identity and appearance</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(210px,1fr))", gap: 12 }}>
          <label style={field}>Template name<input value={templateName} onChange={e => setTemplateName(e.target.value)} maxLength={120} style={input}/></label>
          <label style={field}>School name<input value={config.school_name ?? ""} onChange={e => setConfig(c => ({...c,school_name:e.target.value}))} maxLength={200} style={input}/></label>
          <label style={field}>School address<input value={config.school_address ?? ""} onChange={e => setConfig(c => ({...c,school_address:e.target.value}))} maxLength={500} style={input}/></label>
          <label style={field}>Logo image URL<input type="url" value={config.logo_url ?? ""} onChange={e => setConfig(c => ({...c,logo_url:e.target.value}))} placeholder="https://…" style={input}/></label>
          <label style={field}>Primary colour<input type="color" value={config.primary_colour} onChange={e => setConfig(c => ({...c,primary_colour:e.target.value}))} style={{...input,height:42,padding:4}}/></label>
        </div>
      </section>
      <section style={panel}>
        <h2 style={{ marginTop: 0, color: "#30243b" }}>Choose report sections</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(230px,1fr))", gap: 12 }}>
          {([
            ["show_attendance","Attendance summary"],["show_class_position","Class position"],
            ["show_teacher_comment","Class teacher's comment"],["show_principal_comment","Principal's comment"],
            ["show_behaviour","Behaviour and conduct"],["show_skills","Skills and development"],
            ["show_next_term_begins","Next term resumption date"],
          ] as [keyof Configuration,string][]).map(([key,label]) => <label key={key} style={{display:"flex",alignItems:"center",gap:9,color:"#4c4058",fontSize:14}}>
            <input type="checkbox" checked={Boolean(config[key])} onChange={e=>toggle(key,e.target.checked)}/>{label}
          </label>)}
        </div>
        <label style={{...field,marginTop:18}}>Additional school-defined fields (comma-separated)
          <input value={customFieldText} onChange={e=>setCustomFieldText(e.target.value)} placeholder="Club participation, Leadership, Special awards" style={input}/>
        </label>
        <label style={{...field,marginTop:18}}>Subject weighting (optional)
          <textarea value={subjectWeightText} onChange={e=>setSubjectWeightText(e.target.value)} rows={3} placeholder={"Mathematics | 2\nEnglish | 1"} style={{...input,fontFamily:"monospace"}}/>
          <span style={{fontWeight:400,color:"#6b6472"}}>Subjects without a weight use 1.0. The overall average uses these weights.</span>
        </label>
      </section>
      <section style={panel}>
        <h2 style={{ marginTop: 0, color: "#30243b" }}>School grading scale</h2>
        <p style={{color:"#6b6472",fontSize:13,lineHeight:1.5}}>Enter one band per line, from highest to lowest: minimum score | grade | remark. Include a 0 threshold.</p>
        <textarea value={bandText} onChange={e=>setBandText(e.target.value)} rows={6} style={{...input,fontFamily:"monospace",lineHeight:1.6}}/>
      </section>
      <button type="button" onClick={()=>void saveTemplate()} disabled={busy||role!=="institution_admin"||!templateName.trim()} style={primary}>{busy?"Saving…":"Save school template"}</button>

      <section style={{...panel,marginTop:24}}>
        <h2 style={{marginTop:0,color:"#30243b"}}>Generate and publish a class batch</h2>
        <p style={{color:"#6b6472",fontSize:13,lineHeight:1.5}}>Generate draft reports from submitted class assessment scores, review the batch, then publish. Published reports are preserved as snapshots.</p>
        <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(190px,1fr))",gap:12}}>
          <label style={field}>Class<select value={classId} onChange={e=>{setClassId(e.target.value);setReports([]);}} style={input}><option value="">Select class</option>{classes.map(item=><option key={item.id} value={item.id}>{item.name} · {item.grade_level}</option>)}</select></label>
          <label style={field}>Academic session<input readOnly value={selectedSession?.name ?? "Choose a class"} style={input}/></label>
          <label style={field}>Term<input value={term} onChange={e=>setTerm(e.target.value)} maxLength={80} placeholder="First Term" style={input}/></label>
          <label style={field}>Term starts<input type="date" value={termStartsOn} onChange={e=>setTermStartsOn(e.target.value)} style={input}/></label>
          <label style={field}>Term ends<input type="date" min={termStartsOn || undefined} value={termEndsOn} onChange={e=>setTermEndsOn(e.target.value)} style={input}/></label>
        </div>
        <div style={{display:"flex",gap:9,flexWrap:"wrap",marginTop:14}}>
          <button type="button" onClick={()=>void generate()} disabled={busy||role!=="institution_admin"||!selectedClass||!selectedSession||!term.trim()||!termStartsOn||!termEndsOn||termEndsOn<termStartsOn} style={primary}>Generate draft reports</button>
          <button type="button" onClick={()=>void loadReports()} disabled={busy||!selectedClass||!selectedSession||!term.trim()} style={secondary}>Load existing batch</button>
          <button type="button" onClick={()=>void publish()} disabled={busy||role!=="institution_admin"||!reports.some(item=>item.status==="draft")} style={secondary}>Publish draft batch</button>
        </div>
        <div style={{marginTop:16}}>
          {reports.length===0?<p style={{color:"#6b6472",fontSize:13}}>No batch loaded yet.</p>:reports.map(item=><article key={item.id} style={{borderTop:"1px solid #eee9f2",padding:"14px 0",fontSize:14}}>
            <div style={{display:"flex",justifyContent:"space-between",gap:12,alignItems:"center",flexWrap:"wrap"}}>
              <strong style={{color:"#30243b"}}>{item.student_name}</strong>
              <span style={{color:item.status==="published"?"#176b40":item.status==="withheld"?"#a23b3b":"#805d9e",fontWeight:700,fontSize:12}}>{item.status.toUpperCase()}</span>
            </div>
            {item.status==="withheld"&&<p style={{background:"#fff5f2",padding:10,borderRadius:8,color:"#8a3325",fontSize:13}}>Withheld reason: {item.withheld_reason}</p>}
            {role==="institution_admin"&&(item.withholding_history?.length??0)>0&&<details style={{marginTop:8,color:"#62566d",fontSize:12}}>
              <summary>Withholding history ({item.withholding_history?.length})</summary>
              {item.withholding_history?.map((event,index)=><p key={index}>{event.action.toUpperCase()} · {new Date(event.created_at).toLocaleString()} · {event.actor_name||"School staff"} · {event.reason}</p>)}
            </details>}
            {item.status==="draft"&&<div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:10,marginTop:12}}>
              {([["attendance","Attendance summary"],["class_position","Class position"],["teacher_comment","Class teacher comment"],["principal_comment","Principal comment"],["next_term_begins","Next term begins"]] as [string,string][]).map(([key,label])=><label key={key} style={field}>{label}
                {key.includes("comment")?<textarea rows={3} value={draftEdits[item.id]?.[key]??""} onChange={e=>setDraftEdits(current=>({...current,[item.id]:{...current[item.id],[key]:e.target.value}}))} style={input}/>:<input value={draftEdits[item.id]?.[key]??""} onChange={e=>setDraftEdits(current=>({...current,[item.id]:{...current[item.id],[key]:e.target.value}}))} style={input}/>}
              </label>)}
              {(["behaviour","skills","custom_fields"] as string[]).map(key=><label key={key} style={field}>{key.replace("_"," ")} (JSON object)
                <textarea rows={3} value={draftEdits[item.id]?.[key]??"{}"} onChange={e=>setDraftEdits(current=>({...current,[item.id]:{...current[item.id],[key]:e.target.value}}))} style={{...input,fontFamily:"monospace"}}/>
              </label>)}
              <div style={{display:"flex",alignItems:"end"}}><button type="button" disabled={busy} onClick={()=>void saveDraft(item)} style={secondary}>Save report details</button></div>
            </div>}
            {item.status!=="withheld"?<div style={{display:"flex",gap:9,flexWrap:"wrap",marginTop:12,alignItems:"end"}}>
              <label style={{...field,flex:1,minWidth:220}}>Withholding reason (required)
                <input value={withholdReasons[item.id]??""} onChange={e=>setWithholdReasons(current=>({...current,[item.id]:e.target.value}))} maxLength={500} placeholder="e.g. Outstanding fees or pending disciplinary review" style={input}/>
              </label>
              <button type="button" disabled={busy||role!=="institution_admin"||(withholdReasons[item.id]??"").trim().length<10} onClick={()=>void withhold(item)} style={{...secondary,color:"#9b3329",borderColor:"#e7c3bd"}}>Withhold result</button>
            </div>:<button type="button" disabled={busy||role!=="institution_admin"} onClick={()=>void release(item)} style={{...secondary,marginTop:10}}>Release result</button>}
          </article>)}
        </div>
      </section>
      <aside style={{color:"#6b6472",fontSize:12,lineHeight:1.6}}>Subject averages use each learner's best submitted class-assessment scores. Authorised teachers can complete draft attendance, class position, behaviour, skills and teacher comments for their assigned classes; administrators control principal comments, publication and withholding. Missing values are never invented. Class scores remain separate from verified learning mastery.</aside>
    </>}
  </main></AppShell>;
}
