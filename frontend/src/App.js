import React from "react";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import "@/App.css";
import Home from "@/pages/Home";
import { ResourceList, ResourceDetail } from "@/pages/ResourcePages";
import { ServicesList, ServiceDetail, TechnologyList, TechnologyDetail, ContactPage, StartProjectPage, InstitutionsPage, CorporatePage, VerifyPage, AboutPage, FAQPage, LegalPage, NotFoundPage } from "@/pages/StaticPages";
import { AdminLogin, AdminLayout, AdminDashboard, AdminResource, AdminLeads, AdminCertificates, AdminAnnouncement, AdminPayments } from "@/pages/Admin";
import { StudentLogin, StudentRegister, AuthCallback, ForgotPassword, ResetPassword } from "@/pages/Auth";
import { AuthProvider } from "@/context/AuthContext";

function AppRouter() {
  const location = useLocation();
  // Detect session_id synchronously during render (prevents race conditions)
  if (location.hash?.includes('session_id=')) {
    return <AuthCallback />;
  }
  return (
        <Routes>
          <Route path="/" element={<Home />} />

          <Route path="/internships" element={<ResourceList type="internships" />} />
          <Route path="/internships/:slug" element={<ResourceDetail type="internships" />} />
          <Route path="/courses" element={<ResourceList type="courses" />} />
          <Route path="/courses/:slug" element={<ResourceDetail type="courses" />} />
          <Route path="/workshops" element={<ResourceList type="workshops" />} />
          <Route path="/workshops/:slug" element={<ResourceDetail type="workshops" />} />
          <Route path="/webinars" element={<ResourceList type="webinars" />} />
          <Route path="/webinars/:slug" element={<ResourceDetail type="webinars" />} />
          <Route path="/bootcamps" element={<ResourceList type="bootcamps" />} />
          <Route path="/bootcamps/:slug" element={<ResourceDetail type="bootcamps" />} />
          <Route path="/blog" element={<ResourceList type="blog" />} />
          <Route path="/blog/:slug" element={<ResourceDetail type="blog" />} />
          <Route path="/learn" element={<ResourceList type="internships" />} />

          <Route path="/services" element={<ServicesList />} />
          <Route path="/services/:slug" element={<ServiceDetail />} />
          <Route path="/technology" element={<TechnologyList />} />
          <Route path="/technology/:slug" element={<TechnologyDetail />} />

          <Route path="/institutions" element={<InstitutionsPage />} />
          <Route path="/corporate-training" element={<CorporatePage />} />
          <Route path="/start-project" element={<StartProjectPage />} />
          <Route path="/contact" element={<ContactPage />} />
          <Route path="/verify" element={<VerifyPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/faq" element={<FAQPage />} />
          <Route path="/careers" element={<ContactPage />} />

          <Route path="/privacy-policy" element={<LegalPage path="/privacy-policy" />} />
          <Route path="/terms" element={<LegalPage path="/terms" />} />
          <Route path="/refund-policy" element={<LegalPage path="/refund-policy" />} />
          <Route path="/cookie-policy" element={<LegalPage path="/cookie-policy" />} />
          <Route path="/disclaimer" element={<LegalPage path="/disclaimer" />} />

          <Route path="/admin/login" element={<AdminLogin />} />
          <Route path="/login" element={<StudentLogin />} />
          <Route path="/register" element={<StudentRegister />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<AdminDashboard />} />
            <Route path="internships" element={<AdminResource resource="internships" />} />
            <Route path="courses" element={<AdminResource resource="courses" />} />
            <Route path="workshops" element={<AdminResource resource="workshops" />} />
            <Route path="webinars" element={<AdminResource resource="webinars" />} />
            <Route path="bootcamps" element={<AdminResource resource="bootcamps" />} />
            <Route path="services" element={<AdminResource resource="services" />} />
            <Route path="technologies" element={<AdminResource resource="technologies" />} />
            <Route path="blog" element={<AdminResource resource="blog" />} />
            <Route path="faqs" element={<AdminResource resource="faqs" />} />
            <Route path="testimonials" element={<AdminResource resource="testimonials" />} />
            <Route path="certificates" element={<AdminCertificates />} />
            <Route path="payments" element={<AdminPayments />} />
            <Route path="leads" element={<AdminLeads />} />
            <Route path="announcement" element={<AdminAnnouncement />} />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
  );
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster position="top-right" richColors />
        <AppRouter />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
