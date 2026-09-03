import React from "react";
import { Link } from "react-router-dom";
import { Mail, Phone, MapPin } from "lucide-react";

export default function Footer() {
  const cols = [
    { title: "Company", links: [["About", "/about"], ["Careers", "/careers"], ["Contact", "/contact"], ["Partners", "/institutions"]] },
    { title: "Learn", links: [["Internships", "/internships"], ["Courses", "/courses"], ["Workshops", "/workshops"], ["Webinars", "/webinars"], ["Bootcamps", "/bootcamps"]] },
    { title: "Technology", links: [["AI", "/technology/ai"], ["Machine Learning", "/technology/machine-learning"], ["Data Analytics", "/technology/data-analytics"], ["Cloud", "/technology/cloud"], ["Cybersecurity", "/technology/cybersecurity"], ["Automation", "/technology/automation"]] },
    { title: "Services", links: [["Software Development", "/services/software-development"], ["Web Development", "/services/web-development"], ["Mobile Apps", "/services/mobile-development"], ["AI Solutions", "/services/ai"], ["IT Consulting", "/services/consulting"]] },
    { title: "Resources", links: [["Blog", "/blog"], ["FAQs", "/faq"], ["Verify Certificate", "/verify"], ["Student Login", "/login"]] },
    { title: "Legal", links: [["Privacy Policy", "/privacy-policy"], ["Terms & Conditions", "/terms"], ["Refund Policy", "/refund-policy"], ["Cookie Policy", "/cookie-policy"], ["Disclaimer", "/disclaimer"]] },
  ];

  return (
    <footer className="bg-brand-ink text-bone-100 mt-24">
      <div className="wrap py-16">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-8">
          <div className="lg:col-span-1">
            <div className="flex items-center gap-2 mb-4">
              <span className="w-8 h-8 rounded-md bg-brand text-white grid place-items-center font-display font-extrabold">C</span>
              <span className="font-display text-xl font-extrabold tracking-tighter">Codevora</span>
            </div>
            <p className="text-sm text-bone-300 leading-relaxed">Learn technology. Build real projects. Earn credentials. Help organizations adopt modern technology.</p>
            <div className="mt-6 space-y-2 text-sm text-bone-300">
              <div className="flex items-center gap-2"><Mail size={14} /> hello@codevora.com</div>
              <div className="flex items-center gap-2"><Phone size={14} /> +91 [PHONE NUMBER]</div>
              <div className="flex items-start gap-2"><MapPin size={14} className="mt-0.5" /> [REGISTERED ADDRESS]</div>
            </div>
          </div>
          {cols.map((c) => (
            <div key={c.title}>
              <div className="text-xs font-mono uppercase tracking-widest text-brand mb-4">{c.title}</div>
              <ul className="space-y-2">
                {c.links.map(([l, to]) => (
                  <li key={l}>
                    <Link to={to} data-testid={`footer-link-${l.toLowerCase().replace(/\s+/g,'-')}`} className="text-sm text-bone-300 hover:text-brand transition-colors">
                      {l}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="mt-12 pt-8 border-t border-white/10 flex flex-col md:flex-row justify-between gap-4 text-xs text-bone-300">
          <div>© {new Date().getFullYear()} Codevora. All rights reserved.</div>
          <div>Codevora — Education, Training & Technology Services.</div>
        </div>
      </div>
    </footer>
  );
}
