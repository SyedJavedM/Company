import React from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";
import { http, formatApiErrorDetail } from "@/lib/api";
import Layout from "@/components/Layout";
import { Input } from "@/components/shared";

export function GoogleSignInButton() {
  const onClick = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + '/';
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };
  return (
    <button type="button" data-testid="google-signin-btn" onClick={onClick}
      className="w-full px-5 py-3 rounded-full bg-white border border-bone-300 font-medium hover:bg-bone-100 transition-colors flex items-center justify-center gap-2">
      <svg width="16" height="16" viewBox="0 0 24 24"><path fill="#4285F4" d="M23.5 12.3c0-.9-.1-1.5-.3-2.2H12v4.1h6.5c-.1 1.1-.8 2.7-2.4 3.8l-.02.15 3.5 2.7.24.03c2.2-2 3.4-5 3.4-8.5z"/><path fill="#34A853" d="M12 24c3.2 0 5.9-1.1 7.9-2.9l-3.8-2.9c-1 .7-2.4 1.2-4.1 1.2-3.1 0-5.8-2.1-6.7-5l-.14.01-3.1 2.4-.04.14C4 21.3 7.7 24 12 24z"/><path fill="#FBBC05" d="M5.3 14.4c-.2-.7-.4-1.5-.4-2.4s.2-1.7.4-2.4l-.01-.16L2.1 7.1l-.13.06C.7 8.7 0 10.3 0 12s.7 3.3 2 4.8l3.3-2.4z"/><path fill="#EA4335" d="M12 4.6c2.3 0 3.8 1 4.7 1.8l3.4-3.3C18.1 1.1 15.2 0 12 0 7.7 0 4 2.7 2 7.2l3.3 2.4c.9-2.9 3.6-5 6.7-5z"/></svg>
      Continue with Google
    </button>
  );
}

export function AuthCallback() {
  const hasProcessed = React.useRef(false);
  const { applyUser } = useAuth();
  const nav = useNavigate();
  React.useEffect(() => {
    // hasProcessed is a stable ref; http is a stable module import
    if (hasProcessed.current) return;
    hasProcessed.current = true;
    const sessionId = window.location.hash.split('session_id=')[1]?.split('&')[0];
    http.post('/auth/google/session', { session_id: sessionId })
      .then((r) => {
        applyUser(r.data);
        window.history.replaceState(null, '', window.location.pathname);
        toast.success(`Welcome, ${r.data.name}`);
        nav(r.data.role === 'admin' ? '/admin' : '/', { replace: true, state: { user: r.data } });
      })
      .catch(() => { toast.error('Google sign-in failed'); nav('/login', { replace: true }); });
  }, [applyUser, nav]);
  return (
    <div className="min-h-screen grid place-items-center bg-[#F9F9F7]">
      <div className="text-center">
        <div className="overline mb-3">Signing you in</div>
        <div className="font-display text-2xl font-bold">One moment...</div>
      </div>
    </div>
  );
}

export function ForgotPassword() {
  const [email, setEmail] = React.useState("");
  const [done, setDone] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await http.post("/auth/forgot-password", { email });
      setDone(true);
    } catch (e) {
      toast.error(formatApiErrorDetail(e?.response?.data?.detail));
    } finally { setLoading(false); }
  };
  return (
    <Layout>
      <section className="wrap py-24 max-w-md">
        <div className="overline mb-4">Account Recovery</div>
        <h1 className="font-display text-4xl font-extrabold tracking-tighter">Forgot password</h1>
        <div className="mt-8 bg-white border border-bone-300 rounded-2xl p-6">
          {done ? (
            <div data-testid="forgot-success" className="p-4 rounded-lg bg-green-50 border border-green-200 text-green-800 text-sm">
              If an account exists for <span className="font-medium">{email}</span>, a reset link has been sent. The link is valid for 1 hour.
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <Input label="Email*" type="email" testId="forgot-email" value={email} onChange={(e)=>setEmail(e.target.value)} required />
              <button data-testid="forgot-submit" disabled={loading} className="w-full px-5 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60">
                {loading ? "Sending..." : "Send reset link"}
              </button>
            </form>
          )}
          <p className="mt-4 text-sm text-stone-600 text-center"><Link to="/login" className="text-brand font-medium">Back to sign in</Link></p>
        </div>
      </section>
    </Layout>
  );
}

export function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [form, setForm] = React.useState({ password: "", confirm: "" });
  const [done, setDone] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (form.password !== form.confirm) { toast.error("Passwords do not match"); return; }
    setLoading(true);
    try {
      await http.post("/auth/reset-password", { token, password: form.password });
      setDone(true);
    } catch (e) {
      toast.error(formatApiErrorDetail(e?.response?.data?.detail));
    } finally { setLoading(false); }
  };
  return (
    <Layout>
      <section className="wrap py-24 max-w-md">
        <div className="overline mb-4">Account Recovery</div>
        <h1 className="font-display text-4xl font-extrabold tracking-tighter">Reset password</h1>
        <div className="mt-8 bg-white border border-bone-300 rounded-2xl p-6">
          {!token ? (
            <div data-testid="reset-no-token" className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">Invalid reset link — no token provided.</div>
          ) : done ? (
            <div data-testid="reset-success" className="p-4 rounded-lg bg-green-50 border border-green-200 text-green-800 text-sm">
              Password updated. <Link to="/login" className="font-medium underline">Sign in</Link> with your new password.
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <Input label="New Password* (min 8 chars)" type="password" testId="reset-password" value={form.password} onChange={(e)=>setForm({...form,password:e.target.value})} required />
              <Input label="Confirm Password*" type="password" testId="reset-confirm" value={form.confirm} onChange={(e)=>setForm({...form,confirm:e.target.value})} required />
              <button data-testid="reset-submit" disabled={loading} className="w-full px-5 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60">
                {loading ? "Updating..." : "Update password"}
              </button>
            </form>
          )}
        </div>
      </section>
    </Layout>
  );
}

export function StudentLogin() {
  const [form, setForm] = React.useState({ email: "", password: "" });
  const [loading, setLoading] = React.useState(false);
  const { login } = useAuth();
  const nav = useNavigate();
  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const u = await login(form.email, form.password);
      toast.success(`Welcome back, ${u.name}`);
      nav("/");
    } catch (e) {
      toast.error(formatApiErrorDetail(e?.response?.data?.detail) || "Login failed");
    } finally { setLoading(false); }
  };
  return (
    <Layout>
      <section className="wrap py-24 max-w-md">
        <div className="overline mb-4">Student Account</div>
        <h1 className="font-display text-4xl font-extrabold tracking-tighter">Sign in</h1>
        <form onSubmit={submit} className="mt-8 bg-white border border-bone-300 rounded-2xl p-6 space-y-4">
          <GoogleSignInButton />
          <div className="flex items-center gap-3 text-xs text-stone-500"><div className="flex-1 h-px bg-bone-300" />or with email<div className="flex-1 h-px bg-bone-300" /></div>
          <Input label="Email*" type="email" testId="student-login-email" value={form.email} onChange={(e)=>setForm({...form,email:e.target.value})} required />
          <Input label="Password*" type="password" testId="student-login-password" value={form.password} onChange={(e)=>setForm({...form,password:e.target.value})} required />
          <div className="text-right"><Link to="/forgot-password" data-testid="forgot-password-link" className="text-sm text-brand hover:underline">Forgot password?</Link></div>
          <button data-testid="student-login-submit" disabled={loading} className="w-full px-5 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60">
            {loading ? "Signing in..." : "Sign in"}
          </button>
          <p className="text-sm text-stone-600 text-center">No account? <Link to="/register" data-testid="student-login-register-link" className="text-brand font-medium">Create one</Link></p>
        </form>
      </section>
    </Layout>
  );
}

export function StudentRegister() {
  const [form, setForm] = React.useState({ name:"", email:"", password:"", phone:"", college:"" });
  const [loading, setLoading] = React.useState(false);
  const { register } = useAuth();
  const nav = useNavigate();
  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await register(form);
      toast.success("Account created");
      nav("/");
    } catch (e) {
      toast.error(formatApiErrorDetail(e?.response?.data?.detail) || "Registration failed");
    } finally { setLoading(false); }
  };
  return (
    <Layout>
      <section className="wrap py-24 max-w-md">
        <div className="overline mb-4">Student Account</div>
        <h1 className="font-display text-4xl font-extrabold tracking-tighter">Create account</h1>
        <form onSubmit={submit} className="mt-8 bg-white border border-bone-300 rounded-2xl p-6 space-y-4">
          <GoogleSignInButton />
          <div className="flex items-center gap-3 text-xs text-stone-500"><div className="flex-1 h-px bg-bone-300" />or with email<div className="flex-1 h-px bg-bone-300" /></div>
          <Input label="Full Name*" testId="student-register-name" value={form.name} onChange={(e)=>setForm({...form,name:e.target.value})} required />
          <Input label="Email*" type="email" testId="student-register-email" value={form.email} onChange={(e)=>setForm({...form,email:e.target.value})} required />
          <div>
            <Input label="Password*" type="password" testId="student-register-password" value={form.password} onChange={(e)=>setForm({...form,password:e.target.value})} required minLength={8} />
            <p className="text-xs text-stone-500 mt-1">Minimum 8 characters</p>
          </div>
          <Input label="Phone" testId="student-register-phone" value={form.phone} onChange={(e)=>setForm({...form,phone:e.target.value})} />
          <Input label="College/Institution" testId="student-register-college" value={form.college} onChange={(e)=>setForm({...form,college:e.target.value})} />
          <button data-testid="student-register-submit" disabled={loading} className="w-full px-5 py-3 rounded-full bg-brand text-white font-medium hover:bg-brand-hover transition-colors disabled:opacity-60">
            {loading ? "Creating..." : "Create account"}
          </button>
          <p className="text-sm text-stone-600 text-center">Already registered? <Link to="/login" data-testid="student-register-login-link" className="text-brand font-medium">Sign in</Link></p>
        </form>
      </section>
    </Layout>
  );
}
