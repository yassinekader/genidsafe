import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import RegistrationWizard from './components/RegistrationWizard';
import Dashboard from './pages/Dashboard';
import AdminDashboard from './pages/AdminDashboard';
import AdminLogin from './pages/AdminLogin';

const ProtectedAdmin = ({ children }) => {
  const isAuth = sessionStorage.getItem('adminAuth') === 'true';
  return isAuth ? children : <Navigate to="/admin/login" replace />;
};

const App = () => {
  return (
    <Router>
      <div className="min-h-screen bg-slate-950 text-slate-50 relative selection:bg-brand-500/30">
        <div className="fixed inset-0 bg-[url('https://grainy-gradients.vercel.app/noise.svg')] opacity-20 pointer-events-none z-0"></div>
        <div className="fixed inset-0 bg-gradient-to-tr from-slate-950 via-slate-900 to-slate-950 z-[-1]"></div>

        <Routes>
          <Route path="/" element={<Navigate to="/register" replace />} />
          <Route path="/register" element={
            <div className="flex-1 flex flex-col justify-center relative z-10 py-10">
              <header className="text-center mb-8">
                <div className="inline-flex items-center gap-2 mb-2">
                  <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
                    <svg viewBox="0 0 24 24" className="w-5 h-5 text-white" fill="none" stroke="currentColor" strokeWidth="2.5">
                      <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
                    </svg>
                  </div>
                  <h1 className="text-2xl font-display font-bold text-white tracking-tight">
                    GenID Safe
                  </h1>
                </div>
                <p className="text-slate-400 text-sm">Secure Insurance Identity Verification</p>
              </header>
              <RegistrationWizard />
            </div>
          } />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/admin/login" element={<AdminLogin />} />
          <Route path="/admin" element={
            <ProtectedAdmin>
              <AdminDashboard />
            </ProtectedAdmin>
          } />
        </Routes>
      </div>
    </Router>
  );
};

export default App;
