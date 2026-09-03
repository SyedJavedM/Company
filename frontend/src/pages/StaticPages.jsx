import React from "react";
import { useParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { http } from "@/lib/api";
import Layout from "@/components/Layout";
import { PageHero, Input, Textarea, Select } from "@/components/shared";
import { ArrowLeft, ArrowRight, CheckCircle2, Sparkles } from "lucide-react";

export function ServicesList() {
  const [items, setItems] = React.useState([]);
  React.useEffect(() => {
    http.get("/services").then((r) => setItems(r.data)).catch((e) => console.warn("Services fetch failed:", e?.message || e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <Layout>
      <PageHero overline="Technology Services" title="Software that ships. Solutions that scale." description="Custom software, AI, data, cloud and cybersecurity — designed and delivered end to end." />
      <section className="wrap pb-24">
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {items.map((s) => (
            <Link key={s.slug} to={`/services/${s.slug}`} data-testid={`service-card-${s.slug}`} className="group bg-white border border-bone-300 rounded-2xl overflow-hidden hover:-translate-y-1 hover:shadow-xl transition-all">
              {s.cover_image && <img src={s.cover_image} alt={s.title} className="w-full aspect-[16/10] object-cover group-hover:scale-105 transition-transform duration-500" loading="lazy" />}
              <div className="p-6">
                <div className="font-display text-xl font-bold">{s.title}</div>
                <p className="text-sm text-stone-600 mt-2 leading-relaxed">{s.description}</p>
                <div className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-brand group-hover:gap-3 transition-all">Explore <ArrowRight size={14} /></div>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </Layout>
  );
}

export function ServiceDetail() {
  const { slug } = useParams();
  const [item, setItem] = React.useState(null);
  React.useEffect(() => {
    http.get(`/services/${slug}`).then((r)=>setItem(r.data)).catch(()=>setItem(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);
  if (item === null) return <Layout><div className="wrap py-24">Loading...</div></Layout>;
  if (item === false) return <Layout><div className="wrap py-24">Not found. <Link to="/services" className="text-brand">Back</Link></div></Layout>;
  return (
    <Layout>
      <section className="wrap py-12">
        <Link to="/services" className="inline-flex items-center gap-2 text-sm text-stone-600 hover:text-brand transition-colors"><ArrowLeft size={14} /> All services</Link>
        <div className="grid lg:grid-cols-12 gap-12 mt-6">
          <div className="lg:col-span-8">
            <h1 className="font-display text-5xl md:text-6xl font-extrabold tracking-tighter leading-[1.05]">{item.title}</h1>
            {item.cover_image && <img src={item.cover_image} alt={item.title} className="mt-8 w-full aspect-[16/9] object-cover rounded-2xl" />}
            <p className="mt-8 text-lg text-stone-600 leading-relaxed">{item.description}</p>
            {item.capabilities && <ListBlock title="Capabilities" items={item.capabilities} />}
            {item.process && <ListBlock title="Our Process" items={item.process} />}
            {item.technologies && <div className="mt-10"><h3 className="font-display text-2xl font-bold">Technologies</h3><div className="mt-4 flex flex-wrap gap-2">{item.technologies.map((t)=><span key={t} className="px-3 py-1 rounded-full border border-bone-300 bg-white font-mono text-sm">{t}</span>)}</div></div>}
          </div>
          <aside className="lg:col-span-4">
            <div className="lg:sticky lg:top-28 bg-brand-ink text-white rounded-2xl p-6">
              <Sparkles size={24} className="text-brand" />
              <div className="font-display text-2xl font-bold mt-4">Discuss your project</div>
              <p className="text-bone-300 text-sm mt-2">Share your requirements and we&rsquo;ll get back within 1-2 business days.</p>
              <Link to="/start-project" data-testid="service-detail-cta" className="mt-6 inline-flex items-center gap-2 px-5 py-3 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors">Start a Project <ArrowRight size={16} /></Link>
            </div>
          </aside>
        </div>
      </section>
    </Layout>
  );
}

function ListBlock({ title, items }) {
  return (
    <div className="mt-10">
      <h3 className="font-display text-2xl font-bold tracking-tight">{title}</h3>
      <ul className="mt-4 grid md:grid-cols-2 gap-2">
        {items.map((i)=><li key={i} className="flex items-start gap-2 text-stone-700"><span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-brand shrink-0" />{i}</li>)}
      </ul>
    </div>
  );
}

// Technology pages
export function TechnologyList() {
  const [items, setItems] = React.useState([]);
  React.useEffect(() => {
    http.get("/technologies").then((r)=>setItems(r.data)).catch((e)=>console.warn("Technologies fetch failed:", e?.message || e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <Layout>
      <PageHero overline="Technology" title="Technology that builds the future." description="From AI to Cybersecurity — the practices and tools our teams work with every day." />
      <section className="wrap pb-24 grid grid-cols-1 md:grid-cols-12 gap-6">
        {items.map((t, i) => {
          const span = i % 5 === 0 ? "md:col-span-8" : i % 5 === 3 ? "md:col-span-6" : "md:col-span-4";
          return (
            <Link key={t.slug} to={`/technology/${t.slug}`} data-testid={`tech-card-${t.slug}`} className={`group relative overflow-hidden rounded-2xl border border-bone-300 bg-white hover:-translate-y-1 hover:shadow-xl transition-all ${span}`}>
              {t.cover_image && <img src={t.cover_image} alt={t.title} className="w-full h-48 md:h-56 object-cover group-hover:scale-105 transition-transform duration-500" loading="lazy" />}
              <div className="p-5">
                <div className="font-display text-xl font-bold">{t.title}</div>
                <p className="text-sm text-stone-600 mt-2">{t.summary}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">{(t.tags||[]).slice(0,4).map((tag)=><span key={tag} className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-bone-300">{tag}</span>)}</div>
              </div>
            </Link>
          );
        })}
      </section>
    </Layout>
  );
}

export function TechnologyDetail() {
  const { slug } = useParams();
  const [item, setItem] = React.useState(null);
  React.useEffect(() => {
    http.get(`/technologies/${slug}`).then((r)=>setItem(r.data)).catch(()=>setItem(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);
  if (item === null) return <Layout><div className="wrap py-24">Loading...</div></Layout>;
  if (item === false) return <Layout><div className="wrap py-24">Not found. <Link to="/technology" className="text-brand">Back</Link></div></Layout>;
  return (
    <Layout>
      <PageHero overline={`Technology · ${item.title}`} title={item.title} description={item.summary} />
      <section className="wrap pb-24">
        {item.cover_image && <img src={item.cover_image} alt={item.title} className="w-full max-h-[420px] object-cover rounded-2xl border border-bone-300" />}
        <div className="mt-8 flex flex-wrap gap-2">{(item.tags||[]).map((t)=><span key={t} className="px-3 py-1 rounded-full border border-bone-300 bg-white font-mono text-sm">{t}</span>)}</div>
        <div className="mt-12 grid md:grid-cols-2 gap-6">
          <Link to="/services" className="bg-white border border-bone-300 rounded-2xl p-6 hover:-translate-y-1 transition-transform" data-testid="tech-detail-services-link">
            <div className="overline mb-2">Services</div>
            <div className="font-display text-2xl font-bold">Explore related services</div>
          </Link>
          <Link to="/internships" className="bg-brand-ink text-white rounded-2xl p-6 hover:-translate-y-1 transition-transform" data-testid="tech-detail-learn-link">
            <div className="overline mb-2">Learn</div>
            <div className="font-display text-2xl font-bold">Explore related internships</div>
          </Link>
        </div>
      </section>
    </Layout>
  );
}

// Contact / Start Project / Institutions / Corporate — form pages
export function ContactPage() {
  return <FormPage overline="Contact" title="Let's talk." description="We respond within 1-2 business days." endpoint="/contact" fields={[
    { name:"name", label:"Full Name*", required:true },
    { name:"email", label:"Email*", type:"email", required:true },
    { name:"phone", label:"Phone" },
    { name:"subject", label:"Subject" },
    { name:"message", label:"Message*", textarea:true, required:true },
  ]} testId="contact" />;
}
export function StartProjectPage() {
  return <FormPage overline="For Businesses" title="Start a project." description="Share your idea, budget and timeline. We'll respond within 1-2 business days." endpoint="/project-inquiry" fields={[
    { name:"name", label:"Full Name*", required:true },
    { name:"email", label:"Email*", type:"email", required:true },
    { name:"company", label:"Company" },
    { name:"phone", label:"Phone" },
    { name:"project_type", label:"Project Type*", required:true, select:["Website","Mobile App","Software","AI","ML","Data Analytics","Cloud","Cybersecurity","Automation","Other"] },
    { name:"budget_range", label:"Budget Range", select:["< ₹1L","₹1L - ₹5L","₹5L - ₹15L","₹15L+","Not sure"] },
    { name:"timeline", label:"Timeline", select:["ASAP","1-2 months","3-6 months","6+ months"] },
    { name:"description", label:"Describe your project*", textarea:true, required:true },
    { name:"attachment", label:"Attachments (optional — PDF, DOC, JPG, PNG, max 5MB)", file:true },
  ]} testId="project" />;
}
export function InstitutionsPage() {
  return <FormPage overline="For Institutions" title="Empower your students with industry-ready technology skills." description="Internships, workshops, faculty programs and placement-oriented training for colleges & universities." endpoint="/institution-inquiry" fields={[
    { name:"institution_name", label:"Institution Name*", required:true },
    { name:"contact_person", label:"Contact Person*", required:true },
    { name:"designation", label:"Designation" },
    { name:"email", label:"Email*", type:"email", required:true },
    { name:"phone", label:"Phone*", required:true },
    { name:"institution_type", label:"Type", select:["University","Engineering College","Arts & Science","Polytechnic","School","Other"] },
    { name:"students_count", label:"Approx. Students" },
    { name:"program_required", label:"Program Required", select:["Internships","Workshops","Faculty Development","Placement Training","Certification","Bootcamp","Custom"] },
    { name:"preferred_date", label:"Preferred Date" },
    { name:"message", label:"Additional Notes", textarea:true },
  ]} testId="institution" />;
}
export function CorporatePage() {
  return <FormPage overline="Corporate Training" title="Upskill your team." description="Custom corporate training on AI, Python, Data, Cloud, Cybersecurity, Generative AI and more." endpoint="/corporate-inquiry" fields={[
    { name:"company_name", label:"Company Name*", required:true },
    { name:"contact_person", label:"Contact Person*", required:true },
    { name:"email", label:"Email*", type:"email", required:true },
    { name:"phone", label:"Phone*", required:true },
    { name:"company_size", label:"Company Size", select:["1-10","11-50","51-200","201-1000","1000+"] },
    { name:"training_type", label:"Training Type", select:["AI/ML","Data Analytics","Cloud","Cybersecurity","Full Stack","Python","Generative AI","Custom"] },
    { name:"participants", label:"Participants Count" },
    { name:"message", label:"Additional Notes", textarea:true },
  ]} testId="corporate" />;
}

function FormField({ field: f, value, onChange, testId }) {
  const id = `${testId}-${f.name}`;
  if (f.file) return (
    <label className="block md:col-span-2">
      <span className="block text-xs font-mono uppercase tracking-widest text-stone-600 mb-1.5">{f.label}</span>
      <input type="file" data-testid={id} accept=".pdf,.doc,.docx,.jpg,.jpeg,.png"
        onChange={(e) => onChange(e.target.files?.[0] || null)}
        className="w-full text-sm file:mr-3 file:px-4 file:py-2 file:rounded-full file:border-0 file:bg-bone-200 file:font-medium hover:file:bg-bone-300 file:transition-colors file:cursor-pointer" />
    </label>
  );
  const props = { value: value || "", onChange: (e) => onChange(e.target.value), required: f.required, testId: id };
  if (f.select) return <Select label={f.label} options={f.select} {...props} />;
  if (f.textarea) return <div className="md:col-span-2"><Textarea label={f.label} {...props} /></div>;
  return <Input label={f.label} type={f.type || "text"} {...props} />;
}

function FormPage({ overline, title, description, endpoint, fields, testId }) {
  const [form, setForm] = React.useState({});
  const [submitting, setSubmitting] = React.useState(false);
  const [done, setDone] = React.useState(null);
  const submit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = { ...form };
      for (const f of fields) {
        if (f.file && payload[f.name] instanceof File) {
          if (payload[f.name].size > 5 * 1024 * 1024) { toast.error("File too large (max 5MB)"); setSubmitting(false); return; }
          const fd = new FormData();
          fd.append("file", payload[f.name]);
          const r = await http.post("/uploads", fd);
          payload[f.name] = r.data.path;
        }
      }
      const r = await http.post(endpoint, payload);
      setDone(r.data);
      toast.success(r.data.message || "Submitted");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Submission failed");
    } finally { setSubmitting(false); }
  };
  return (
    <Layout>
      <PageHero overline={overline} title={title} description={description} />
      <section className="wrap pb-24">
        <div className="max-w-3xl bg-white border border-bone-300 rounded-2xl p-8">
          {done ? (
            <div className="flex items-start gap-3 p-4 rounded-lg bg-green-50 border border-green-200 text-green-800" data-testid={`${testId}-success`}>
              <CheckCircle2 size={20} />
              <div><div className="font-medium">Thanks — we got it.</div><div className="text-sm">Reference: <span className="font-mono">{done.id}</span></div></div>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <div className="grid md:grid-cols-2 gap-4">
                {fields.map((f) => (
                  <FormField key={f.name} field={f} value={form[f.name]} onChange={(v) => setForm({ ...form, [f.name]: v })} testId={testId} />
                ))}
              </div>
              <button data-testid={`${testId}-submit`} disabled={submitting} className="px-6 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60 inline-flex items-center gap-2">
                {submitting ? "Submitting..." : "Submit"} <ArrowRight size={16} />
              </button>
            </form>
          )}
        </div>
      </section>
    </Layout>
  );
}

// Verify certificate
export function VerifyPage() {
  const [id, setId] = React.useState("");
  const [result, setResult] = React.useState(null);
  const [error, setError] = React.useState("");
  const [revoked, setRevoked] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const check = async (e) => {
    e.preventDefault();
    if (!id.trim()) return;
    setLoading(true); setError(""); setResult(null); setRevoked(false);
    try {
      const r = await http.get(`/verify/${id.trim()}`);
      setResult(r.data);
    } catch (e) {
      if (e?.response?.status === 410) {
        setRevoked(true);
        setError(e.response.data.detail || "This certificate has been revoked.");
      } else {
        setError("Certificate not found. Please check the ID and try again.");
      }
    } finally { setLoading(false); }
  };
  return (
    <Layout>
      <PageHero overline="Verify Certificate" title="Certificate verification" description="Enter a Codevora Certificate ID (e.g., CDVR-2026-DEMO0001) to verify." />
      <section className="wrap pb-24">
        <div className="max-w-2xl bg-white border border-bone-300 rounded-2xl p-8">
          <form onSubmit={check} className="flex gap-3">
            <input data-testid="verify-cert-input" value={id} onChange={(e)=>setId(e.target.value)} placeholder="CDVR-2026-XXXXXXXX" className="flex-1 px-4 py-3 rounded-full border border-bone-300 bg-white focus:ring-2 focus:ring-brand outline-none font-mono transition-colors" />
            <button data-testid="verify-cert-submit" disabled={loading} className="px-6 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors">{loading ? "..." : "Verify"}</button>
          </form>
          {error && <div data-testid="verify-error" className={`mt-6 p-4 rounded-lg border text-sm ${revoked ? "bg-amber-50 border-amber-300 text-amber-900" : "bg-red-50 border-red-200 text-red-800"}`}>{revoked ? "⚠ " : ""}{error}</div>}
          {result && (
            <div data-testid="verify-result" className="mt-8">
              <div className="flex items-center gap-2 text-green-700"><CheckCircle2 size={20} /><span className="font-medium">Verified Certificate</span></div>
              <div className="mt-6 divide-y divide-bone-300">
                {[["Certificate ID", result.certificate_id],["Student Name", result.student_name],["Program", result.program_name],["Program Type", result.program_type],["Duration", result.duration],["Issued On", (result.issued_at||"").split("T")[0]],["Status", result.status],["Issued By", result.issuing_organization]].map(([k,v]) => v && (
                  <div key={k} className="grid grid-cols-2 py-2.5">
                    <div className="text-xs font-mono uppercase tracking-widest text-stone-500">{k}</div>
                    <div className="text-sm font-medium">{v}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>
    </Layout>
  );
}

// About
export function AboutPage() {
  return (
    <Layout>
      <PageHero overline="About Codevora" title="We help people learn technology and help organizations adopt it." description="Codevora is a technology and education company. We build learning programs, run internships and workshops, and deliver software, AI, data and cloud services." />
      <section className="wrap pb-24 grid md:grid-cols-3 gap-6">
        {[
          {t:"Our Mission",d:"To bridge the gap between classroom learning and real-world technology work through structured, practical experiences."},
          {t:"Our Vision",d:"A future where learning technology is inseparable from building with it — for individuals and organizations."},
          {t:"Our Approach",d:"Project-based learning, mentor-guided programs and honest, outcome-focused engagements."},
          {t:"What We Do",d:"Internships, courses, workshops, webinars, bootcamps — and software, AI, data, cloud and cybersecurity services."},
          {t:"Why Choose Us",d:"Industry-oriented curriculum, verified certificates, and a technology team that ships real products."},
          {t:"Our Values",d:"Honesty · Craftsmanship · Practicality · Curiosity · Impact."},
        ].map((x) => (
          <div key={x.t} className="bg-white border border-bone-300 rounded-2xl p-6 hover:-translate-y-1 transition-transform">
            <div className="overline mb-2">{x.t}</div>
            <p className="text-stone-700 leading-relaxed">{x.d}</p>
          </div>
        ))}
      </section>
    </Layout>
  );
}

// FAQ
export function FAQPage() {
  const [items, setItems] = React.useState([]);
  React.useEffect(() => {
    http.get("/faqs").then((r)=>setItems(r.data)).catch((e)=>console.warn("FAQs fetch failed:", e?.message || e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const byCat = items.reduce((acc, x) => { (acc[x.category] ||= []).push(x); return acc; }, {});
  return (
    <Layout>
      <PageHero overline="Resources · FAQ" title="Frequently asked questions" />
      <section className="wrap pb-24 space-y-10">
        {Object.entries(byCat).map(([cat, arr]) => (
          <div key={cat}>
            <div className="overline mb-4">{cat}</div>
            <div className="space-y-3">
              {arr.map((f) => (
                <details key={f.id} data-testid={`faq-${f.id}`} className="bg-white border border-bone-300 rounded-xl p-5">
                  <summary className="font-display text-lg font-bold cursor-pointer">{f.question}</summary>
                  <p className="mt-3 text-stone-600 leading-relaxed">{f.answer}</p>
                </details>
              ))}
            </div>
          </div>
        ))}
      </section>
    </Layout>
  );
}

// Legal (single component, renders content per path)
const LEGAL = {
  "/privacy-policy": { t:"Privacy Policy", c:"We collect only the information required to provide our services (name, email, phone, application details). We do not sell personal data. Contact hello@codevora.com for data requests." },
  "/terms": { t:"Terms & Conditions", c:"By using Codevora you agree to our terms of service. All programs and services are governed by the plan and package selected at time of purchase or enrollment. This is a placeholder — replace with your legal counsel's terms." },
  "/refund-policy": { t:"Refund Policy", c:"Refund eligibility depends on the specific program. Please contact us within 7 days of enrollment for refund requests. Placeholder — replace with your final policy." },
  "/cookie-policy": { t:"Cookie Policy", c:"We use essential cookies to keep sessions active and improve the experience. You can disable cookies in your browser settings." },
  "/disclaimer": { t:"Disclaimer", c:"Codevora programs are educational. Certificates issued by Codevora are not equivalent to a university degree or government accreditation." },
};
export function LegalPage({ path }) {
  const p = LEGAL[path];
  return (
    <Layout>
      <PageHero overline="Legal" title={p.t} />
      <section className="wrap pb-24 max-w-3xl text-stone-700 leading-relaxed">{p.c}</section>
    </Layout>
  );
}

export function NotFoundPage() {
  return (
    <Layout>
      <section className="wrap py-32 text-center">
        <div className="overline mb-4">404</div>
        <h1 className="font-display text-6xl font-extrabold tracking-tighter">Page not found</h1>
        <Link to="/" data-testid="notfound-home-link" className="mt-8 inline-flex items-center gap-2 px-5 py-3 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors">Back home <ArrowRight size={16} /></Link>
      </section>
    </Layout>
  );
}
