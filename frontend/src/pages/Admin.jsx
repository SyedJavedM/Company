import React from "react";
import { Link, useNavigate, Outlet, NavLink } from "react-router-dom";
import { toast } from "sonner";
import { http, API } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { LayoutDashboard, GraduationCap, BookOpen, Presentation, Mic, Rocket, FileText, Award, Users, Megaphone, LogOut, Wrench, Cpu, MessageSquare, Package, CreditCard } from "lucide-react";

export function AdminLogin() {
  const [email, setEmail] = React.useState("admin@codevora.com");
  const [password, setPassword] = React.useState("");
  const [err, setErr] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const { login } = useAuth();
  const nav = useNavigate();
  const submit = async (e) => {
    e.preventDefault();
    setLoading(true); setErr("");
    try {
      const u = await login(email, password);
      if (u.role !== "admin") { setErr("Not an admin account"); return; }
      toast.success("Welcome back");
      nav("/admin");
    } catch (e) {
      setErr(e?.response?.data?.detail || "Login failed");
    } finally { setLoading(false); }
  };
  return (
    <div className="min-h-screen grid place-items-center bg-[#F9F9F7] px-4">
      <form onSubmit={submit} className="w-full max-w-md bg-white border border-bone-300 rounded-2xl p-8">
        <Link to="/" className="flex items-center gap-2 mb-6">
          <span className="w-8 h-8 rounded-md bg-brand text-white grid place-items-center font-display font-extrabold">C</span>
          <span className="font-display text-xl font-extrabold tracking-tighter">Codevora Admin</span>
        </Link>
        <h1 className="font-display text-2xl font-bold tracking-tight">Sign in</h1>
        <div className="mt-6 space-y-3">
          <input data-testid="admin-login-email" value={email} onChange={(e)=>setEmail(e.target.value)} placeholder="admin@codevora.com" className="w-full px-4 py-3 rounded-lg border border-bone-300 focus:ring-2 focus:ring-brand outline-none transition-colors" />
          <input data-testid="admin-login-password" type="password" value={password} onChange={(e)=>setPassword(e.target.value)} placeholder="Password" className="w-full px-4 py-3 rounded-lg border border-bone-300 focus:ring-2 focus:ring-brand outline-none transition-colors" />
        </div>
        {err && <div className="mt-3 text-sm text-red-600" data-testid="admin-login-error">{err}</div>}
        <button data-testid="admin-login-submit" disabled={loading} className="mt-6 w-full px-4 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60">
          {loading ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}

export function AdminLayout() {
  const { user, loading, logout } = useAuth();
  const nav = useNavigate();
  React.useEffect(() => {
    if (!loading && (!user || user.role !== "admin")) nav("/admin/login", { replace: true });
  }, [user, loading, nav]);
  if (loading) return <div className="min-h-screen grid place-items-center">Loading...</div>;
  if (!user || user.role !== "admin") return null;

  const menu = [
    { to:"/admin", label:"Dashboard", Icon:LayoutDashboard, end:true },
    { to:"/admin/internships", label:"Internships", Icon:GraduationCap },
    { to:"/admin/courses", label:"Courses", Icon:BookOpen },
    { to:"/admin/workshops", label:"Workshops", Icon:Presentation },
    { to:"/admin/webinars", label:"Webinars", Icon:Mic },
    { to:"/admin/bootcamps", label:"Bootcamps", Icon:Rocket },
    { to:"/admin/services", label:"Services", Icon:Wrench },
    { to:"/admin/technologies", label:"Technologies", Icon:Cpu },
    { to:"/admin/blog", label:"Blog", Icon:FileText },
    { to:"/admin/faqs", label:"FAQs", Icon:MessageSquare },
    { to:"/admin/testimonials", label:"Testimonials", Icon:Users },
    { to:"/admin/certificates", label:"Certificates", Icon:Award },
    { to:"/admin/payments", label:"Payments", Icon:CreditCard },
    { to:"/admin/leads", label:"Leads", Icon:Package },
    { to:"/admin/announcement", label:"Announcement", Icon:Megaphone },
  ];
  return (
    <div className="min-h-screen bg-bone-100 flex">
      <aside className="w-64 shrink-0 bg-white border-r border-bone-300 sticky top-0 h-screen overflow-y-auto">
        <div className="p-5 border-b border-bone-300">
          <Link to="/" className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-md bg-brand text-white grid place-items-center font-display font-extrabold">C</span>
            <span className="font-display font-extrabold tracking-tighter">Codevora Admin</span>
          </Link>
        </div>
        <nav className="p-3 space-y-0.5">
          {menu.map((m) => (
            <NavLink key={m.to} to={m.to} end={m.end} data-testid={`admin-nav-${m.label.toLowerCase()}`} className={({isActive}) => `flex items-center gap-2 px-3 py-2 rounded-md text-sm ${isActive ? "bg-brand text-white" : "hover:bg-bone-200"}`}>
              <m.Icon size={16} /> {m.label}
            </NavLink>
          ))}
          <button data-testid="admin-logout" onClick={() => { logout(); nav("/"); }} className="w-full mt-4 flex items-center gap-2 px-3 py-2 rounded-md text-sm hover:bg-bone-200"><LogOut size={16} /> Logout</button>
        </nav>
      </aside>
      <main className="flex-1 p-8"><Outlet /></main>
    </div>
  );
}

export function AdminDashboard() {
  const [stats, setStats] = React.useState(null);
  React.useEffect(() => {
    // mount-once fetch; http is a stable module import
    http.get("/admin/stats").then((r)=>setStats(r.data)).catch((e)=>{ console.warn(e); toast.error("Failed to load stats"); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!stats) return <div>Loading...</div>;
  return (
    <div>
      <h1 className="font-display text-3xl font-bold tracking-tight">Dashboard</h1>
      <p className="text-stone-600 mt-2">Overview of content and leads.</p>
      <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          ["New Applications", stats.leads.new_applications],
          ["Applications", stats.leads.applications],
          ["Contact Msgs", stats.leads.contact],
          ["Project Inquiries", stats.leads.project],
          ["Institution Inquiries", stats.leads.institution],
          ["Corporate Inquiries", stats.leads.corporate],
          ["Students", stats.users],
          ["Certificates", stats.content.certificates],
        ].map(([l, v]) => (
          <div key={l} className="bg-white border border-bone-300 rounded-lg p-4">
            <div className="text-xs font-mono uppercase tracking-widest text-stone-500">{l}</div>
            <div className="text-3xl font-display font-bold mt-2">{v}</div>
          </div>
        ))}
      </div>
      <h2 className="mt-12 font-display text-2xl font-bold">Content</h2>
      <div className="mt-4 grid grid-cols-2 md:grid-cols-3 gap-4">
        {Object.entries(stats.content).map(([k, v]) => (
          <div key={k} className="bg-white border border-bone-300 rounded-lg p-4">
            <div className="text-xs font-mono uppercase tracking-widest text-stone-500">{k.replace(/_/g,' ')}</div>
            <div className="text-2xl font-display font-bold mt-2">{v}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

// Generic resource manager (list + create/edit modal + delete)
const RESOURCE_SCHEMA = {
  internships: ["title","category","duration","mode","level","cover_image","description","eligibility"],
  courses:     ["title","category","level","duration","instructor","cover_image","description","price"],
  workshops:   ["title","category","duration","mode","date","instructor","cover_image","description","price"],
  webinars:    ["title","speaker","date","time","duration","cover_image","description","status"],
  bootcamps:   ["title","category","duration","mode","level","cover_image","description","price"],
  services:    ["title","icon","cover_image","description","order"],
  technologies:["title","icon","summary","cover_image","order"],
  blog:        ["title","category","author","reading_time","cover_image","excerpt","content"],
  faqs:        ["question","category","answer","order"],
  testimonials:["name","designation","institution","program","photo","quote"],
};

const ARRAY_FIELDS = {
  internships: ["objectives","technologies","projects"],
  courses:     ["modules","prerequisites"],
  workshops:   ["outcomes"],
  webinars:    ["agenda"],
  bootcamps:   ["curriculum"],
  services:    ["capabilities","process","technologies"],
  technologies:["tags"],
  blog:        ["tags"],
};

export function AdminResource({ resource }) {
  const [items, setItems] = React.useState([]);
  const [editing, setEditing] = React.useState(null);
  const fields = [...RESOURCE_SCHEMA[resource], ...(ARRAY_FIELDS[resource] || [])];
  const arrayFields = ARRAY_FIELDS[resource] || [];
  const load = React.useCallback(() => http.get(`/admin/resources/${resource}`).then((r)=>setItems(r.data)).catch((e)=>{ console.warn(e); toast.error("Failed to load"); }), [resource]);
  React.useEffect(() => { load(); }, [load]);

  const save = async (data) => {
    try {
      const payload = { ...data };
      arrayFields.forEach((f) => {
        if (typeof payload[f] === "string") payload[f] = payload[f].split("\n").map((s) => s.trim()).filter(Boolean);
      });
      if (editing?.id) await http.put(`/admin/resources/${resource}/${editing.id}`, payload);
      else await http.post(`/admin/resources/${resource}`, payload);
      toast.success("Saved"); setEditing(null); load();
    } catch (e) { toast.error(e?.response?.data?.detail || "Save failed"); }
  };
  const del = async (id) => {
    if (!confirm("Delete this item?")) return;
    await http.delete(`/admin/resources/${resource}/${id}`);
    toast.success("Deleted"); load();
  };
  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="font-display text-3xl font-bold capitalize">{resource}</h1>
        <button data-testid="admin-new-btn" onClick={()=>setEditing({})} className="px-4 py-2 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors">+ New</button>
      </div>
      <div className="mt-6 bg-white border border-bone-300 rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-bone-100 border-b border-bone-300"><tr>
            <th className="text-left px-4 py-2">Title</th><th className="text-left px-4 py-2">Category</th><th className="text-left px-4 py-2">Published</th><th></th>
          </tr></thead>
          <tbody>
            {items.map((it) => (
              <tr key={it.id} className="border-b border-bone-200" data-testid={`admin-row-${it.id}`}>
                <td className="px-4 py-2">{it.title || it.question || it.name}</td>
                <td className="px-4 py-2 text-stone-600">{it.category || "-"}</td>
                <td className="px-4 py-2">{it.published !== false ? "Yes" : "No"}</td>
                <td className="px-4 py-2 text-right">
                  <button onClick={()=>setEditing(it)} className="text-brand hover:underline mr-3" data-testid={`admin-edit-${it.id}`}>Edit</button>
                  <button onClick={()=>del(it.id)} className="text-red-600 hover:underline" data-testid={`admin-delete-${it.id}`}>Delete</button>
                </td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan={4} className="text-center py-8 text-stone-500">No items yet.</td></tr>}
          </tbody>
        </table>
      </div>
      {editing && <ResourceEditor initial={editing} fields={fields} arrayFields={arrayFields} onClose={()=>setEditing(null)} onSave={save} resource={resource} />}
    </div>
  );
}

const RESOURCE_LABELS = {
  internships: "Internship", courses: "Course", workshops: "Workshop", webinars: "Webinar",
  bootcamps: "Bootcamp", services: "Service", technologies: "Technology", blog: "Blog Post",
  faqs: "FAQ", testimonials: "Testimonial",
};

function AdminImageUpload({ onUploaded, testId }) {
  const [busy, setBusy] = React.useState(false);
  const pick = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) { toast.error("Image too large (max 5MB)"); return; }
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", f);
      const r = await http.post("/admin/uploads", fd);
      onUploaded(r.data.url);
      toast.success("Image uploaded");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Upload failed");
    } finally { setBusy(false); e.target.value = ""; }
  };
  return (
    <label className="mt-1.5 inline-flex items-center gap-2 text-xs font-medium text-brand cursor-pointer hover:underline">
      <input type="file" accept=".jpg,.jpeg,.png,.webp,.gif" className="hidden" onChange={pick} data-testid={testId} />
      {busy ? "Uploading..." : "Upload image"}
    </label>
  );
}

function ResourceEditor({ initial, fields, arrayFields = [], onClose, onSave, resource }) {
  const init = { published: true, ...initial };
  arrayFields.forEach((f) => { if (Array.isArray(init[f])) init[f] = init[f].join("\n"); });
  const [form, setForm] = React.useState(init);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  return (
    <div className="fixed inset-0 bg-black/50 z-50 grid place-items-center p-4 overflow-y-auto">
      <div className="bg-white rounded-2xl p-6 w-full max-w-3xl my-8">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-display text-2xl font-bold">{initial.id ? "Edit" : "New"} {RESOURCE_LABELS[resource] || resource}</h2>
          <button onClick={onClose} className="text-stone-500" data-testid="admin-editor-close">✕</button>
        </div>
        <div className="grid md:grid-cols-2 gap-3">
          {fields.map((f) => (
            <label key={f} className={`block ${["description","excerpt","content","answer","summary","quote",...arrayFields].includes(f) ? "md:col-span-2" : ""}`}>
              <span className="block text-xs font-mono uppercase tracking-widest text-stone-500 mb-1">{f}{arrayFields.includes(f) ? " (one per line)" : ""}</span>
              {["description","excerpt","content","answer","summary","quote",...arrayFields].includes(f) ? (
                <textarea data-testid={`admin-field-${f}`} rows={4} value={form[f]||""} onChange={set(f)} className="w-full px-3 py-2 rounded-lg border border-bone-300 focus:ring-2 focus:ring-brand outline-none" />
              ) : (
                <input data-testid={`admin-field-${f}`} value={form[f]||""} onChange={set(f)} className="w-full px-3 py-2 rounded-lg border border-bone-300 focus:ring-2 focus:ring-brand outline-none" />
              )}
              {(f === "cover_image" || f === "photo") && (
                <AdminImageUpload testId={`admin-upload-${f}`} onUploaded={(url) => setForm({ ...form, [f]: url })} />
              )}
            </label>
          ))}
          <label className="flex items-center gap-2 md:col-span-2 mt-2">
            <input type="checkbox" data-testid="admin-field-published" checked={form.published !== false} onChange={(e)=>setForm({...form, published: e.target.checked})} />
            <span className="text-sm">Published</span>
          </label>
        </div>
        <div className="mt-6 flex justify-end gap-2">
          <button onClick={onClose} className="px-4 py-2 rounded-full border border-bone-300">Cancel</button>
          <button data-testid="admin-editor-save" onClick={()=>onSave(form)} className="px-5 py-2 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors">Save</button>
        </div>
      </div>
    </div>
  );
}

export function AdminLeads() {
  const TYPES = [["applications","Program Applications"],["contact","Contact Messages"],["project","Project Inquiries"],["institution","Institution Inquiries"],["corporate","Corporate Inquiries"]];
  const [tab, setTab] = React.useState("applications");
  const [items, setItems] = React.useState([]);
  const load = React.useCallback(() => http.get(`/admin/leads/${tab}`).then((r)=>setItems(r.data)).catch((e)=>{ console.warn(e); toast.error("Failed to load leads"); }), [tab]);
  React.useEffect(() => { load(); }, [load]);
  const updateStatus = async (id, s) => { await http.patch(`/admin/leads/${tab}/${id}`, { status: s }); load(); };
  const del = async (id) => { if(!confirm("Delete?"))return; await http.delete(`/admin/leads/${tab}/${id}`); load(); };
  return (
    <div>
      <h1 className="font-display text-3xl font-bold">Leads</h1>
      <div className="mt-6 flex flex-wrap gap-2">
        {TYPES.map(([k, l]) => (
          <button key={k} data-testid={`admin-leads-tab-${k}`} onClick={()=>setTab(k)} className={`px-4 py-2 rounded-full text-sm transition-colors ${tab===k ? "bg-brand text-white" : "bg-white border border-bone-300"}`}>{l}</button>
        ))}
      </div>
      <div className="mt-6 bg-white border border-bone-300 rounded-lg overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-bone-100 border-b border-bone-300"><tr>
            <th className="text-left px-4 py-2">Name</th><th className="text-left px-4 py-2">Email</th><th className="text-left px-4 py-2">Type/Detail</th><th className="text-left px-4 py-2">Status</th><th></th>
          </tr></thead>
          <tbody>
            {items.map((it) => (
              <tr key={it.id} className="border-b border-bone-200" data-testid={`lead-row-${it.id}`}>
                <td className="px-4 py-2">{it.name || it.contact_person || it.institution_name || it.company_name}</td>
                <td className="px-4 py-2">{it.email}</td>
                <td className="px-4 py-2 text-stone-600">{it.program_title || it.project_type || it.program_required || it.training_type || it.subject || "-"}{it.attachment && <a href={`${API}/files/${it.attachment}`} target="_blank" rel="noreferrer" data-testid={`lead-attachment-${it.id}`} className="ml-2 text-brand hover:underline">Attachment</a>}</td>
                <td className="px-4 py-2">
                  <select data-testid={`lead-status-${it.id}`} value={it.status || "new"} onChange={(e)=>updateStatus(it.id, e.target.value)} className="border border-bone-300 rounded px-2 py-1 text-xs">
                    {["new","contacted","qualified","proposal","won","lost"].map((s)=><option key={s} value={s}>{s}</option>)}
                  </select>
                </td>
                <td className="px-4 py-2 text-right"><button onClick={()=>del(it.id)} className="text-red-600 hover:underline" data-testid={`lead-delete-${it.id}`}>Delete</button></td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan={5} className="text-center py-8 text-stone-500">No leads yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminCertificates() {
  const [items, setItems] = React.useState([]);
  const [form, setForm] = React.useState({ student_name:"", student_email:"", program_name:"", program_type:"Internship", duration:"", grade:"" });
  const load = React.useCallback(() => http.get("/admin/certificates").then((r)=>setItems(r.data)).catch((e)=>{ console.warn(e); toast.error("Failed to load certificates"); }), []);
  React.useEffect(() => { load(); }, [load]);
  const revoke = async (id) => {
    if (!confirm("Revoke this certificate? It will no longer verify publicly.")) return;
    await http.delete(`/admin/certificates/${id}`);
    toast.success("Certificate revoked"); load();
  };
  const issue = async (e) => {
    e.preventDefault();
    try { await http.post("/admin/certificates", form); toast.success("Certificate issued"); setForm({ student_name:"", student_email:"", program_name:"", program_type:"Internship", duration:"", grade:"" }); load(); }
    catch(e){ toast.error(e?.response?.data?.detail||"Failed"); }
  };
  return (
    <div>
      <h1 className="font-display text-3xl font-bold">Certificates</h1>
      <form onSubmit={issue} className="mt-6 bg-white border border-bone-300 rounded-lg p-4 grid md:grid-cols-3 gap-3">
        {[["student_name","Student Name"],["student_email","Student Email"],["program_name","Program"],["program_type","Type"],["duration","Duration"],["grade","Grade"]].map(([k,l])=>(
          <input key={k} data-testid={`cert-field-${k}`} value={form[k]} onChange={(e)=>setForm({...form,[k]:e.target.value})} placeholder={l} required={["student_name","student_email","program_name"].includes(k)} className="px-3 py-2 rounded-lg border border-bone-300" />
        ))}
        <button data-testid="cert-issue-btn" className="md:col-span-3 md:justify-self-start px-5 py-2 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors">Issue Certificate</button>
      </form>
      <div className="mt-6 bg-white border border-bone-300 rounded-lg overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-bone-100 border-b border-bone-300"><tr><th className="text-left px-4 py-2">Cert ID</th><th className="text-left px-4 py-2">Student</th><th className="text-left px-4 py-2">Program</th><th className="text-left px-4 py-2">Status</th><th></th></tr></thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.id} className="border-b border-bone-200" data-testid={`cert-row-${c.id}`}>
                <td className="px-4 py-2 font-mono text-xs">{c.certificate_id}</td>
                <td className="px-4 py-2">{c.student_name}</td>
                <td className="px-4 py-2">{c.program_name}</td>
                <td className="px-4 py-2">{c.status}</td>
                <td className="px-4 py-2 text-right">{c.status !== "revoked" && <button onClick={()=>revoke(c.id)} className="text-red-600 hover:underline" data-testid={`cert-revoke-${c.id}`}>Revoke</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminPayments() {
  const [items, setItems] = React.useState(null);
  const [config, setConfig] = React.useState(null);
  React.useEffect(() => {
    // mount-once fetch; http is a stable module import
    http.get("/admin/payments").then((r) => setItems(r.data)).catch((e) => { console.warn(e); toast.error("Failed to load payments"); });
    http.get("/payments/config").then((r) => setConfig(r.data)).catch((e) => console.warn(e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <div>
      <h1 className="font-display text-3xl font-bold">Payments</h1>
      {config && !config.enabled && (
        <div data-testid="payments-not-configured" className="mt-4 p-4 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 text-sm">
          Razorpay is not configured yet. Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to the backend environment to enable checkout.
        </div>
      )}
      <div className="mt-6 bg-white border border-bone-300 rounded-lg overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-bone-100 border-b border-bone-300"><tr>
            <th className="text-left px-4 py-2">Order ID</th><th className="text-left px-4 py-2">Program</th><th className="text-left px-4 py-2">Customer</th><th className="text-left px-4 py-2">Amount</th><th className="text-left px-4 py-2">Status</th><th className="text-left px-4 py-2">Date</th>
          </tr></thead>
          <tbody>
            {(items || []).map((p) => (
              <tr key={p.id} className="border-b border-bone-200" data-testid={`payment-row-${p.id}`}>
                <td className="px-4 py-2 font-mono text-xs">{p.order_id}</td>
                <td className="px-4 py-2">{p.program_title}<span className="text-stone-500 text-xs ml-1">({p.program_type})</span></td>
                <td className="px-4 py-2">{p.customer?.name}<div className="text-xs text-stone-500">{p.customer?.email}</div></td>
                <td className="px-4 py-2">₹{(p.amount / 100).toLocaleString("en-IN")}</td>
                <td className="px-4 py-2">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${p.status === "paid" ? "bg-green-100 text-green-800" : p.status === "failed" ? "bg-red-100 text-red-800" : "bg-bone-200 text-stone-600"}`}>{p.status}</span>
                </td>
                <td className="px-4 py-2 text-xs text-stone-500">{(p.created_at || "").split("T")[0]}</td>
              </tr>
            ))}
            {items && items.length === 0 && <tr><td colSpan={6} className="text-center py-8 text-stone-500">No payments yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminAnnouncement() {
  const [form, setForm] = React.useState({ message:"", link:"", active: true });
  const [loaded, setLoaded] = React.useState(false);
  React.useEffect(() => {
    // mount-once fetch; http is a stable module import
    http.get("/admin/announcement").then((r)=>{ if(r.data) setForm({message:r.data.message||"", link:r.data.link||"", active:r.data.active}); }).catch((e)=>console.warn(e)).finally(()=>setLoaded(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const save = async (e) => {
    e.preventDefault();
    try { await http.post("/admin/announcement", form); toast.success("Announcement updated"); }
    catch(e) { toast.error("Failed"); }
  };
  return (
    <div>
      <h1 className="font-display text-3xl font-bold">Announcement Bar</h1>
      <form onSubmit={save} className="mt-6 max-w-2xl bg-white border border-bone-300 rounded-lg p-6 space-y-3">
        {!loaded && <div className="text-sm text-stone-500">Loading current announcement...</div>}
        <fieldset disabled={!loaded} className="space-y-3">
        <label className="block"><span className="block text-xs font-mono uppercase mb-1">Message</span>
          <input data-testid="announcement-message" value={form.message} onChange={(e)=>setForm({...form,message:e.target.value})} className="w-full px-3 py-2 rounded-lg border border-bone-300" /></label>
        <label className="block"><span className="block text-xs font-mono uppercase mb-1">Link (optional)</span>
          <input data-testid="announcement-link-input" value={form.link} onChange={(e)=>setForm({...form,link:e.target.value})} className="w-full px-3 py-2 rounded-lg border border-bone-300" /></label>
        <label className="flex items-center gap-2"><input type="checkbox" data-testid="announcement-active" checked={form.active} onChange={(e)=>setForm({...form,active:e.target.checked})} /> Active</label>
        <button data-testid="announcement-save" className="px-5 py-2 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors disabled:opacity-60">Save</button>
        </fieldset>
      </form>
    </div>
  );
}
