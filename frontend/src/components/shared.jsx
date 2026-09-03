import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { toast } from "sonner";
import { http } from "@/lib/api";

export function PageHero({ overline, title, description, right }) {
  return (
    <section className="wrap pt-16 md:pt-24 pb-12 grain">
      <div className="grid lg:grid-cols-12 gap-8 items-end">
        <div className="lg:col-span-8 fade-up">
          {overline && <div className="overline mb-4">{overline}</div>}
          <h1 className="font-display text-4xl md:text-6xl font-extrabold tracking-tighter leading-[1.05]">{title}</h1>
          {description && <p className="mt-6 text-lg text-stone-600 max-w-2xl leading-relaxed">{description}</p>}
        </div>
        {right && <div className="lg:col-span-4">{right}</div>}
      </div>
    </section>
  );
}

export function CardGrid({ items, prefix, getHref, testIdPrefix }) {
  if (!items?.length) return <div className="text-stone-600">Nothing available yet. Check back soon.</div>;
  return (
    <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
      {items.map((it) => (
        <Link key={it.slug || it.id} to={getHref(it)} data-testid={`${testIdPrefix}-${it.slug || it.id}`} className="group bg-white border border-bone-300 rounded-2xl overflow-hidden hover:-translate-y-1 hover:shadow-xl transition-all">
          {it.cover_image && (
            <div className="aspect-[4/3] overflow-hidden">
              <img src={it.cover_image} alt={it.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" loading="lazy" />
            </div>
          )}
          <div className="p-5">
            {it.category && <div className="text-xs font-mono uppercase tracking-widest text-brand">{it.category}</div>}
            <div className="font-display text-xl font-bold mt-2 tracking-tight">{it.title}</div>
            {it.description && <div className="text-sm text-stone-600 mt-2 line-clamp-2">{it.description}</div>}
            <div className="mt-4 flex items-center gap-3 text-xs font-mono text-stone-600">
              {it.duration && <span>{it.duration}</span>}
              {it.mode && <><span>·</span><span>{it.mode}</span></>}
              {it.date && <><span>·</span><span>{it.date}</span></>}
            </div>
          </div>
        </Link>
      ))}
    </div>
  );
}

export function ApplyForm({ onSubmit, submitting, cta="Apply Now", testIdPrefix="apply", allowAttachment=false }) {
  const [form, setForm] = React.useState({ name:"", email:"", phone:"", college:"", course:"", branch:"", graduation_year:"", github:"", linkedin:"", message:"" });
  const [file, setFile] = React.useState(null);
  const [uploading, setUploading] = React.useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (file) {
      if (file.size > 5 * 1024 * 1024) { toast.error("File too large (max 5MB)"); return; }
      setUploading(true);
      try {
        const fd = new FormData();
        fd.append("file", file);
        const r = await http.post("/uploads", fd);
        onSubmit({ ...form, attachment: r.data.path });
      } catch (err) {
        toast.error(err?.response?.data?.detail || "File upload failed");
      } finally { setUploading(false); }
    } else {
      onSubmit(form);
    }
  };
  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid md:grid-cols-2 gap-4">
        <Input label="Full Name*" testId={`${testIdPrefix}-name`} value={form.name} onChange={set("name")} required />
        <Input label="Email*" type="email" testId={`${testIdPrefix}-email`} value={form.email} onChange={set("email")} required />
        <Input label="Mobile*" testId={`${testIdPrefix}-phone`} value={form.phone} onChange={set("phone")} required />
        <Input label="College/Institution" testId={`${testIdPrefix}-college`} value={form.college} onChange={set("college")} />
        <Input label="Course" testId={`${testIdPrefix}-course`} value={form.course} onChange={set("course")} />
        <Input label="Branch" testId={`${testIdPrefix}-branch`} value={form.branch} onChange={set("branch")} />
        <Input label="Graduation Year" testId={`${testIdPrefix}-year`} value={form.graduation_year} onChange={set("graduation_year")} />
        <Input label="GitHub (optional)" testId={`${testIdPrefix}-github`} value={form.github} onChange={set("github")} />
        <Input label="LinkedIn (optional)" testId={`${testIdPrefix}-linkedin`} value={form.linkedin} onChange={set("linkedin")} />
      </div>
      <Textarea label="Anything else?" testId={`${testIdPrefix}-message`} value={form.message} onChange={set("message")} />
      {allowAttachment && (
        <label className="block">
          <span className="block text-xs font-mono uppercase tracking-widest text-stone-600 mb-1.5">Resume / Attachment (optional — PDF, DOC, JPG, PNG, max 5MB)</span>
          <input type="file" data-testid={`${testIdPrefix}-file`} accept=".pdf,.doc,.docx,.jpg,.jpeg,.png"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="w-full text-sm file:mr-3 file:px-4 file:py-2 file:rounded-full file:border-0 file:bg-bone-200 file:font-medium hover:file:bg-bone-300 file:transition-colors file:cursor-pointer" />
        </label>
      )}
      <button data-testid={`${testIdPrefix}-submit`} disabled={submitting || uploading} className="w-full md:w-auto px-6 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60 inline-flex items-center gap-2">
        {submitting || uploading ? "Submitting..." : cta} <ArrowRight size={16} />
      </button>
    </form>
  );
}

export function Input({ label, testId, ...rest }) {
  return (
    <label className="block">
      <span className="block text-xs font-mono uppercase tracking-widest text-stone-600 mb-1.5">{label}</span>
      <input data-testid={testId} {...rest} className="w-full px-3 py-2.5 rounded-lg border border-bone-300 bg-white focus:ring-2 focus:ring-brand focus:border-brand outline-none transition-colors" />
    </label>
  );
}
export function Textarea({ label, testId, ...rest }) {
  return (
    <label className="block">
      <span className="block text-xs font-mono uppercase tracking-widest text-stone-600 mb-1.5">{label}</span>
      <textarea data-testid={testId} rows={4} {...rest} className="w-full px-3 py-2.5 rounded-lg border border-bone-300 bg-white focus:ring-2 focus:ring-brand focus:border-brand outline-none transition-colors" />
    </label>
  );
}
export function Select({ label, testId, options, ...rest }) {
  return (
    <label className="block">
      <span className="block text-xs font-mono uppercase tracking-widest text-stone-600 mb-1.5">{label}</span>
      <select data-testid={testId} {...rest} className="w-full px-3 py-2.5 rounded-lg border border-bone-300 bg-white focus:ring-2 focus:ring-brand focus:border-brand outline-none transition-colors">
        <option value="">Select...</option>
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </label>
  );
}
