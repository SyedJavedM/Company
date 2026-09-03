import React from "react";
import { useParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { http, formatApiErrorDetail, loadRazorpay } from "@/lib/api";
import Layout from "@/components/Layout";
import { PageHero, CardGrid, ApplyForm } from "@/components/shared";
import { ArrowLeft, CheckCircle2 } from "lucide-react";

// Config for each resource type
const CONFIG = {
  internships: { title:"Internships", overline:"Learn · Internships", desc:"Structured, project-based online internships built around what teams actually build.", detailIntro:"Internship overview", cta:"Apply Now", submitPath:(slug)=>`/internships/${slug}/apply`, list:"/internships" },
  courses:     { title:"Courses", overline:"Learn · Courses", desc:"Practical courses built for real-world outcomes.", detailIntro:"Course overview", cta:"Enroll Now", submitPath:(slug)=>`/courses/${slug}/enroll`, list:"/courses" },
  workshops:   { title:"Workshops", overline:"Learn · Workshops", desc:"Live, hands-on workshops led by practitioners.", detailIntro:"Workshop overview", cta:"Register", submitPath:(slug)=>`/workshops/${slug}/register`, list:"/workshops" },
  webinars:    { title:"Webinars", overline:"Learn · Webinars", desc:"Free live sessions on modern technology and careers.", detailIntro:"Webinar details", cta:"Register", submitPath:(slug)=>`/webinars/${slug}/register`, list:"/webinars" },
  bootcamps:   { title:"Bootcamps", overline:"Learn · Bootcamps", desc:"Intensive, mentor-led programs with projects and certification.", detailIntro:"Bootcamp overview", cta:"Register", submitPath:(slug)=>`/bootcamps/${slug}/register`, list:"/bootcamps" },
  blog:        { title:"Journal", overline:"Resources · Journal", desc:"Ideas, tutorials and career insights.", list:"/blog" },
};

const PAID_TYPES = ["courses", "workshops", "bootcamps"];

export function ResourceList({ type }) {
  const cfg = CONFIG[type];
  const [items, setItems] = React.useState([]);
  React.useEffect(() => {
    http.get(`/${type === "blog" ? "blog" : type}`)
      .then((r) => setItems(r.data))
      .catch((e) => console.warn(`${type} fetch failed:`, e?.message || e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type]);
  return (
    <Layout>
      <PageHero overline={cfg.overline} title={cfg.title} description={cfg.desc} />
      <section className="wrap py-8 pb-24">
        <CardGrid items={items} testIdPrefix={type} getHref={(it) => `${cfg.list}/${it.slug}`} />
      </section>
    </Layout>
  );
}

export function ResourceDetail({ type }) {
  const cfg = CONFIG[type];
  const { slug } = useParams();
  const [item, setItem] = React.useState(null);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitted, setSubmitted] = React.useState(null);
  const path = type === "blog" ? "blog" : type;

  React.useEffect(() => {
    http.get(`/${path}/${slug}`).then((r) => setItem(r.data)).catch(() => setItem(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, slug]);

  if (item === null) return <Layout><div className="wrap py-24">Loading...</div></Layout>;
  if (item === false) return <Layout><div className="wrap py-24"><h1 className="font-display text-3xl font-bold">Not found</h1><Link to={cfg.list} className="text-brand mt-4 inline-block">← Back</Link></div></Layout>;

  const isPaid = PAID_TYPES.includes(type) && parseFloat(item.price || 0) > 0;

  const handleApply = async (form) => {
    setSubmitting(true);
    try {
      if (isPaid) {
        form.payment_id = await processPayment({ type, slug, item, form });
      }
      const r = await http.post(cfg.submitPath(slug), form);
      setSubmitted(r.data);
      toast.success(isPaid ? "Payment verified — enrollment confirmed!" : "Submitted successfully!");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      toast.error(formatApiErrorDetail(e?.response?.data?.detail) || e.message || "Submission failed");
    } finally { setSubmitting(false); }
  };

  return (
    <Layout>
      <section className="wrap py-12 grain">
        <Link to={cfg.list} data-testid="detail-back-link" className="inline-flex items-center gap-2 text-sm text-stone-600 hover:text-brand transition-colors"><ArrowLeft size={14} /> Back to {cfg.title}</Link>
        <div className="grid lg:grid-cols-12 gap-12 mt-6">
          <DetailContent item={item} />
          <DetailSidebar item={item} cfg={cfg} isPaid={isPaid} />
        </div>
      </section>

      {cfg.submitPath && (
        <section id="apply" className="wrap pb-24">
          <div className="max-w-3xl bg-white border border-bone-300 rounded-2xl p-8">
            <h2 className="font-display text-3xl font-bold tracking-tighter">{cfg.cta} — {item.title}</h2>
            {submitted ? (
              <div className="mt-6 flex items-start gap-3 p-4 rounded-lg bg-green-50 border border-green-200 text-green-800" data-testid="submit-success">
                <CheckCircle2 size={20} /><div><div className="font-medium">Submitted!</div><div className="text-sm">Reference ID: <span className="font-mono">{submitted.id || submitted.registration_id || submitted.application_id}</span></div></div>
              </div>
            ) : (
              <div className="mt-6">
                <ApplyForm onSubmit={handleApply} submitting={submitting} cta={isPaid ? `Pay ₹${item.price} & ${cfg.cta}` : cfg.cta} testIdPrefix="apply" allowAttachment={type === "internships"} />
              </div>
            )}
          </div>
        </section>
      )}
    </Layout>
  );
}

async function processPayment({ type, slug, item, form }) {
  const orderRes = await http.post("/payments/order", {
    program_type: type.replace(/s$/, ""), slug,
    name: form.name, email: form.email, phone: form.phone,
  });
  const o = orderRes.data;
  const Razorpay = await loadRazorpay();
  const rzpResponse = await new Promise((resolve, reject) => {
    const rzp = new Razorpay({
      key: o.key_id, amount: o.amount, currency: o.currency, order_id: o.order_id,
      name: "Codevora", description: item.title,
      prefill: { name: form.name, email: form.email, contact: form.phone },
      handler: resolve,
      modal: { ondismiss: () => reject(new Error("Payment cancelled")) },
    });
    rzp.open();
  });
  await http.post("/payments/verify", {
    razorpay_order_id: rzpResponse.razorpay_order_id,
    razorpay_payment_id: rzpResponse.razorpay_payment_id,
    razorpay_signature: rzpResponse.razorpay_signature,
  });
  return rzpResponse.razorpay_payment_id;
}

function DetailContent({ item }) {
  return (
    <div className="lg:col-span-8">
      {item.category && <div className="overline mb-4">{item.category}</div>}
      <h1 className="font-display text-4xl md:text-6xl font-extrabold tracking-tighter leading-[1.05]">{item.title}</h1>
      {item.cover_image && <img src={item.cover_image} alt={item.title} className="mt-8 w-full aspect-[16/9] object-cover rounded-2xl border border-bone-300" />}
      {item.description && <p className="mt-8 text-lg text-stone-600 leading-relaxed">{item.description}</p>}
      {item.content && <div className="mt-8 text-stone-700 leading-relaxed whitespace-pre-line">{item.content}</div>}

      {item.objectives && <ListSection title="Learning Outcomes" items={item.objectives} />}
      {item.modules && <ListSection title="Modules" items={item.modules} />}
      {item.curriculum && <ListSection title="Curriculum" items={item.curriculum} />}
      {item.agenda && <ListSection title="Agenda" items={item.agenda} />}
      {item.outcomes && <ListSection title="What you'll walk away with" items={item.outcomes} />}
      {item.technologies && <ListSection title="Technologies" items={item.technologies} pills />}
      {item.projects && <ListSection title="Projects" items={item.projects} />}
      {item.eligibility && <div className="mt-10"><h3 className="font-display text-2xl font-bold">Eligibility</h3><p className="mt-3 text-stone-600">{item.eligibility}</p></div>}
    </div>
  );
}

function DetailSidebar({ item, cfg, isPaid }) {
  return (
    <aside className="lg:col-span-4">
      <div className="lg:sticky lg:top-28 bg-white border border-bone-300 rounded-2xl p-6 space-y-4">
        <div className="text-xs font-mono uppercase tracking-widest text-brand">Program details</div>
        {item.duration && <Meta label="Duration" value={item.duration} />}
        {item.mode && <Meta label="Mode" value={item.mode} />}
        {item.level && <Meta label="Level" value={item.level} />}
        {item.date && <Meta label="Date" value={item.date} />}
        {item.time && <Meta label="Time" value={item.time} />}
        {item.speaker && <Meta label="Speaker" value={item.speaker} />}
        {item.instructor && <Meta label="Instructor" value={item.instructor} />}
        {isPaid && <Meta label="Price" value={`₹${item.price}`} />}
        {item.certificate && <Meta label="Certificate" value="Included on completion" />}
        {cfg.submitPath && (
          <a href="#apply" data-testid="detail-scroll-apply" className="mt-4 block text-center px-5 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors">
            {isPaid ? `Pay ₹${item.price} & ${cfg.cta}` : cfg.cta}
          </a>
        )}
      </div>
    </aside>
  );
}

function Meta({ label, value }) {
  return <div className="text-sm"><div className="text-xs font-mono uppercase tracking-widest text-stone-500">{label}</div><div className="mt-0.5 font-medium">{value}</div></div>;
}

function ListSection({ title, items, pills }) {
  return (
    <div className="mt-10">
      <h3 className="font-display text-2xl font-bold tracking-tight">{title}</h3>
      {pills ? (
        <div className="mt-4 flex flex-wrap gap-2">{items.map((i) => <span key={i} className="px-3 py-1 rounded-full border border-bone-300 bg-white text-sm font-mono">{i}</span>)}</div>
      ) : (
        <ul className="mt-4 space-y-2">{items.map((i) => <li key={i} className="flex items-start gap-2 text-stone-700"><span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-brand" />{i}</li>)}</ul>
      )}
    </div>
  );
}
