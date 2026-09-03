import React from "react";
import { Link } from "react-router-dom";
import { http } from "@/lib/api";
import Layout from "@/components/Layout";
import { ArrowRight, Sparkles, Code2, Building2, GraduationCap, ShieldCheck, Cpu, Cloud, BarChart3, Shield, Workflow, Brain, Globe, Smartphone, Lightbulb } from "lucide-react";

const ICONS = { Code: Code2, Globe, Smartphone, Brain, BarChart3, Cloud, Shield, Workflow, Lightbulb, Cpu };

export default function Home() {
  const [data, setData] = React.useState({ internships: [], services: [], technologies: [], testimonials: [], blog: [] });

  React.useEffect(() => {
    // Mount-once homepage data fetch; http is a stable module import
    Promise.all([
      http.get("/internships"), http.get("/services"),
      http.get("/technologies"), http.get("/testimonials"), http.get("/blog"),
    ]).then(([i, s, t, tm, b]) => setData({
      internships: i.data.slice(0, 6), services: s.data.slice(0, 6),
      technologies: t.data.slice(0, 8), testimonials: tm.data, blog: b.data.slice(0, 3),
    })).catch((e) => console.warn("Homepage data fetch failed:", e?.message || e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <Layout>
      <HeroSection />
      <ValueStrip />
      <PillarsSection />
      <InternshipsSection items={data.internships} />
      <ServicesSection items={data.services} />
      <TechMarquee items={data.technologies} />
      <DualCTA />
      <BlogSection posts={data.blog} />
    </Layout>
  );
}

function HeroSection() {
  return (
    <section className="wrap pt-16 md:pt-24 pb-16 grain">
      <div className="grid lg:grid-cols-12 gap-8 items-end">
        <div className="lg:col-span-8 fade-up">
          <div className="overline mb-6">Codevora · Education & Technology</div>
          <h1 className="font-display text-5xl md:text-7xl lg:text-8xl font-extrabold tracking-tighter leading-[0.95]">
            Learn. Build.<br /><span className="text-brand">Innovate.</span>
          </h1>
          <p className="mt-8 text-lg md:text-xl text-stone-600 max-w-2xl leading-relaxed">
            We help students and professionals build real-world technology skills, and we help organizations design, build and adopt modern digital solutions.
          </p>
          <div className="mt-10 flex flex-wrap gap-3">
            <Link to="/internships" data-testid="hero-explore-programs" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors">
              Explore Programs <ArrowRight size={16} />
            </Link>
            <Link to="/services" data-testid="hero-services-btn" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-brand-ink text-white font-medium hover:bg-black transition-colors">
              Our Technology Services
            </Link>
            <Link to="/verify" data-testid="hero-verify-btn" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-white border border-bone-300 font-medium hover:bg-bone-200 transition-colors">
              <ShieldCheck size={16} /> Verify Certificate
            </Link>
          </div>
        </div>
        <div className="lg:col-span-4 space-y-3">
          <div className="bg-white border border-bone-300 rounded-2xl p-5 hover:-translate-y-1 transition-transform">
            <div className="flex items-center gap-2 text-brand"><GraduationCap size={18} /><div className="overline !text-brand">Learn</div></div>
            <div className="font-display text-xl font-bold mt-2">Internships · Training · Certifications</div>
            <div className="text-sm text-stone-600 mt-1">Structured, project-based programs.</div>
          </div>
          <div className="bg-brand-ink text-white rounded-2xl p-5 hover:-translate-y-1 transition-transform">
            <div className="flex items-center gap-2 text-brand"><Code2 size={18} /><div className="overline">Build</div></div>
            <div className="font-display text-xl font-bold mt-2">Software · AI · Data · Cloud</div>
            <div className="text-sm text-bone-300 mt-1">End-to-end technology services.</div>
          </div>
          <div className="bg-white border border-bone-300 rounded-2xl p-5 hover:-translate-y-1 transition-transform">
            <div className="flex items-center gap-2 text-brand"><Building2 size={18} /><div className="overline !text-brand">Partner</div></div>
            <div className="font-display text-xl font-bold mt-2">Colleges · Enterprises · Startups</div>
            <div className="text-sm text-stone-600 mt-1">Institutional & corporate programs.</div>
          </div>
        </div>
      </div>
    </section>
  );
}

function ValueStrip() {
  const values = ["Industry-Oriented Learning", "Practical Projects", "Expert-Led Training", "Verified Certifications", "Technology Solutions", "Career-Focused"];
  return (
    <section className="border-y border-bone-300 bg-white">
      <div className="wrap py-6 flex flex-wrap items-center gap-x-10 gap-y-3 justify-between">
        {values.map((v) => (
          <span key={v} className="text-xs font-mono uppercase tracking-widest text-stone-600">{v}</span>
        ))}
      </div>
    </section>
  );
}

const PILLARS = [
  { t: "Learn", items: ["Online Internships","Technical Training","Certification Programs","Workshops","Webinars","Bootcamps"], cta: "Explore Learning", to: "/internships", icon: GraduationCap },
  { t: "Build", items: ["Software Development","Web & Mobile","AI/ML Solutions","Data Analytics","Cloud & Cybersecurity","Automation"], cta: "Explore Technology", to: "/services", icon: Code2, dark: true },
  { t: "Partner", items: ["College Programs","Corporate Training","IT Consulting","Custom Solutions","Institutional Partnerships"], cta: "Partner With Us", to: "/institutions", icon: Building2 },
];

function PillarsSection() {
  return (
    <section className="wrap py-24">
      <div className="max-w-3xl mb-16">
        <div className="overline mb-4">What we do</div>
        <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tighter">Everything you need to learn, build and grow.</h2>
      </div>
      <div className="grid md:grid-cols-3 gap-6">
        {PILLARS.map((p) => (
          <div key={p.t} className={`rounded-2xl p-8 hover:-translate-y-1 transition-transform ${p.dark ? "bg-brand-ink text-white" : "bg-white border border-bone-300"}`}>
            <p.icon size={28} className="text-brand" />
            <div className="font-display text-3xl font-bold mt-4">{p.t}</div>
            <ul className={`mt-4 space-y-1.5 text-sm ${p.dark ? "text-bone-300" : "text-stone-600"}`}>
              {p.items.map((i) => <li key={i}>· {i}</li>)}
            </ul>
            <Link to={p.to} data-testid={`pillar-${p.t.toLowerCase()}-cta`} className="mt-8 inline-flex items-center gap-2 text-sm font-medium text-brand hover:gap-3 transition-all">
              {p.cta} <ArrowRight size={14} />
            </Link>
          </div>
        ))}
      </div>
    </section>
  );
}

function InternshipsSection({ items }) {
  return (
    <section className="wrap py-24">
      <div className="flex items-end justify-between mb-12 flex-wrap gap-4">
        <div className="max-w-2xl">
          <div className="overline mb-4">Internships</div>
          <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tighter">Build your career through real-world experience.</h2>
        </div>
        <Link to="/internships" data-testid="internships-all-link" className="inline-flex items-center gap-2 font-medium hover:text-brand transition-colors">See all <ArrowRight size={14} /></Link>
      </div>
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
        {items.map((it) => (
          <Link key={it.slug} to={`/internships/${it.slug}`} data-testid={`home-internship-${it.slug}`} className="group bg-white border border-bone-300 rounded-2xl overflow-hidden hover:-translate-y-1 hover:shadow-xl hover:border-stone-400 transition-all">
            <div className="aspect-[4/3] overflow-hidden">
              <img src={it.cover_image} alt={it.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" loading="lazy" />
            </div>
            <div className="p-5">
              <div className="text-xs font-mono uppercase tracking-widest text-brand">{it.category}</div>
              <div className="font-display text-xl font-bold mt-2 tracking-tight">{it.title}</div>
              <div className="mt-3 flex items-center gap-3 text-xs font-mono text-stone-600">
                <span>{it.duration}</span><span>·</span><span>{it.mode}</span>
              </div>
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}

function ServicesSection({ items }) {
  return (
    <section className="wrap py-24 border-t border-bone-300">
      <div className="grid lg:grid-cols-12 gap-8 mb-12">
        <div className="lg:col-span-6">
          <div className="overline mb-4">Technology Services</div>
          <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tighter">Software that ships. Solutions that scale.</h2>
        </div>
        <p className="lg:col-span-6 text-lg text-stone-600 leading-relaxed self-end">From custom software to AI, data, cloud and security — we help organizations design, build and operate modern digital systems.</p>
      </div>
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
        {items.map((s) => {
          const Icon = ICONS[s.icon] || Sparkles;
          return (
            <Link key={s.slug} to={`/services/${s.slug}`} data-testid={`home-service-${s.slug}`} className="group bg-white border border-bone-300 rounded-2xl p-6 hover:-translate-y-1 hover:shadow-xl transition-all">
              <Icon size={24} className="text-brand" />
              <div className="font-display text-xl font-bold mt-4">{s.title}</div>
              <div className="text-sm text-stone-600 mt-2 leading-relaxed">{s.description}</div>
              <div className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-brand group-hover:gap-3 transition-all">Explore <ArrowRight size={14} /></div>
            </Link>
          );
        })}
      </div>
    </section>
  );
}

function TechMarquee({ items }) {
  return (
    <section className="py-16 border-y border-bone-300 bg-white overflow-hidden">
      <div className="marquee-track flex gap-4 whitespace-nowrap">
        {[...items, ...items].map((t, i) => (
          <span key={`${t.slug}-${i}`} className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full border border-bone-300 font-mono text-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-brand" />{t.title}
          </span>
        ))}
      </div>
    </section>
  );
}

function DualCTA() {
  return (
    <section className="wrap py-24">
      <div className="grid md:grid-cols-2 gap-6">
        <div className="bg-brand-ink text-white rounded-2xl p-10">
          <div className="overline mb-4">For Businesses</div>
          <h3 className="font-display text-3xl font-bold tracking-tight">Have a project in mind?</h3>
          <p className="text-bone-300 mt-4">From MVP to scale, our team ships production-grade software.</p>
          <Link to="/start-project" data-testid="cta-start-project" className="mt-8 inline-flex items-center gap-2 px-5 py-3 rounded-full bg-brand text-white hover:bg-brand-hover transition-colors">
            Start a Project <ArrowRight size={16} />
          </Link>
        </div>
        <div className="bg-brand rounded-2xl p-10 text-white">
          <div className="overline !text-white/90 mb-4">For Institutions</div>
          <h3 className="font-display text-3xl font-bold tracking-tight">Empower your students with industry-ready skills.</h3>
          <p className="text-white/90 mt-4">From internships to placement-oriented training.</p>
          <Link to="/institutions" data-testid="cta-partner" className="mt-8 inline-flex items-center gap-2 px-5 py-3 rounded-full bg-white text-brand-ink hover:bg-bone-100 transition-colors">
            Partner With Us <ArrowRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}

function BlogSection({ posts }) {
  if (!posts.length) return null;
  return (
    <section className="wrap py-24 border-t border-bone-300">
      <div className="flex items-end justify-between mb-12 flex-wrap gap-4">
        <div>
          <div className="overline mb-4">Insights</div>
          <h2 className="font-display text-4xl font-bold tracking-tighter">From the Codevora Journal</h2>
        </div>
        <Link to="/blog" className="inline-flex items-center gap-2 font-medium hover:text-brand transition-colors">All posts <ArrowRight size={14} /></Link>
      </div>
      <div className="grid md:grid-cols-3 gap-6">
        {posts.map((b) => (
          <Link key={b.slug} to={`/blog/${b.slug}`} data-testid={`home-blog-${b.slug}`} className="group">
            <div className="aspect-[16/10] rounded-2xl overflow-hidden border border-bone-300">
              <img src={b.cover_image} alt={b.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" loading="lazy" />
            </div>
            <div className="mt-4 text-xs font-mono uppercase tracking-widest text-brand">{b.category}</div>
            <div className="font-display text-xl font-bold mt-2 group-hover:text-brand transition-colors">{b.title}</div>
            <div className="text-sm text-stone-600 mt-2">{b.excerpt}</div>
          </Link>
        ))}
      </div>
    </section>
  );
}
