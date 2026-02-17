import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Check, User, CreditCard, Video, ShieldCheck, ArrowRight, Lock, Car, Upload } from 'lucide-react';
import CameraCapture from './CameraCapture';
import { api } from '../services/api';
import { useNavigate } from 'react-router-dom';
import ErrorPopup from './ErrorPopup';

const steps = [
    { id: 1, title: 'Personal Info', icon: User },
    { id: 2, title: 'Document Scan', icon: CreditCard },
    { id: 3, title: 'Verification', icon: Video },
    { id: 4, title: 'Damage Analysis', icon: Car },
];

const RegistrationWizard = () => {
    const [currentStep, setCurrentStep] = useState(1);
    const [loading, setLoading] = useState(false);
    const [formData, setFormData] = useState({
        firstName: '', lastName: '', email: '', dob: '', idNumber: ''
    });
    const [sessionId, setSessionId] = useState(null);
    const [status, setStatus] = useState(null);
    const [rejectReason, setRejectReason] = useState("");
    const [damageResult, setDamageResult] = useState(null);
    const navigate = useNavigate();

    // Error Popup State
    const [errorPopup, setErrorPopup] = useState({
        isOpen: false,
        title: "",
        message: "",
        details: []
    });

    const showError = (title, message, details = []) => {
        setErrorPopup({ isOpen: true, title, message, details });
    };

    const closeError = () => {
        setErrorPopup(prev => ({ ...prev, isOpen: false }));
    };

    const handleInfoSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            const res = await api.registerInfo(formData);
            setSessionId(res.session_id);
            localStorage.setItem('session_id', res.session_id);
            localStorage.setItem('user_id', res.user_id); // Save user_id for dashboard
            setCurrentStep(2);
        } catch (err) {
            showError("Registration Failed", err.message);
        }
        setLoading(false);
    };

    const handleIDCapture = async (file) => {
        setLoading(true);
        try {
            const res = await api.uploadID(sessionId, file);
            if (res.success) {
                setCurrentStep(3);
            } else {
                showError("ID Validation Failed", res.error, res.details);
            }
        } catch (err) {
            showError("Upload Failed", err.message);
        }
        setLoading(false);
    };

    const handleVideoVerify = async (blob) => {
        setLoading(true);
        try {
            const res = await api.verifyVideo(sessionId, blob);
            setStatus(res.final_status);
            if (res.reject_reason) setRejectReason(res.reject_reason);

            if (res.final_status === 'approved') {
                setTimeout(() => setCurrentStep(4), 1500);
            }
        } catch (err) {
            showError("Verification Failed", err.message);
        }
        setLoading(false);
    };

    const handleDamageUpload = async (files) => {
        if (!files || files.length === 0) return;
        setLoading(true);
        try {
            const res = await api.analyzeDamage(sessionId, Array.from(files)); // files is FileList
            if (res.success) {
                setDamageResult(res.damage_description);
            } else {
                showError("Analysis Failed", res.error);
            }
        } catch (err) {
            console.error(err);
            showError("Analysis Failed", err.message || "Unknown error");
        }
        setLoading(false);
    };

    const handleClaimEvaluation = async (constatText) => {
        setCurrentStep(6);
        setStatus('evaluating');

        try {
            const res = await api.evaluateClaim({
                damage_description: damageResult,
                constat_text: constatText,
                session_id: sessionId
            });

            if (res.status) {
                setStatus('complete');
                // Reuse rejectReason for the status (approved/human_review)
                // Reuse damageResult to show the reasoning (or a new field)
                setRejectReason(res.status);
                // We overwrite damageResult with reasoning for the last step display?
                // Or maybe better to keep damageResult as is and use a new state?
                // In my UI code I used {damageResult} to display the text.
                // Let's overwite it with the reasoning for now as the user has already seen the damage analysis.
                setDamageResult(res.reasoning);
            } else {
                showError("Evaluation Failed", "Could not get a valid score.");
                setStatus(null);
                setCurrentStep(5);
            }
        } catch (err) {
            showError("Evaluation Failed", err.message);
            setStatus(null);
            setCurrentStep(5);
        }
    };

    return (
        <div className="w-full max-w-3xl mx-auto px-4">
            <ErrorPopup
                isOpen={errorPopup.isOpen}
                onClose={closeError}
                title={errorPopup.title}
                message={errorPopup.message}
                details={errorPopup.details}
            />

            {/* Professional Stepper */}
            <div className="flex justify-between items-center mb-12 px-6 relative">
                <div className="absolute top-1/2 left-0 w-full h-[1px] bg-slate-800 -z-10" />

                {steps.map((step, idx) => {
                    const Icon = step.icon;
                    const completed = currentStep > step.id;
                    const active = currentStep === step.id;

                    return (
                        <div key={step.id} className="flex flex-col items-center bg-slate-950 px-3">
                            <div className={`
                    w-10 h-10 rounded-full flex items-center justify-center border transition-all duration-300
                    ${completed || active ? 'bg-brand-600 border-brand-600 text-white' : 'bg-slate-900 border-slate-700 text-slate-500'}
                `}>
                                {completed ? <Check size={18} /> : <Icon size={18} />}
                            </div>
                            <span className={`mt-2 text-xs font-semibold tracking-wide uppercase ${active ? 'text-white' : 'text-slate-500'}`}>
                                {step.title}
                            </span>
                        </div>
                    );
                })}
            </div>

            {/* Main Card */}
            <motion.div
                layout
                className="glass-panel rounded-2xl p-8 md:p-10 min-h-[480px] shadow-2xl relative"
            >
                <AnimatePresence mode="wait">
                    {loading ? (
                        <motion.div
                            key="loader"
                            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                            className="flex flex-col items-center justify-center h-full min-h-[350px]"
                        >
                            <div className="w-12 h-12 border-4 border-slate-700 border-t-brand-600 rounded-full animate-spin mb-4" />
                            <p className="text-slate-300 font-medium">Processing secure data...</p>
                            <p className="text-slate-500 text-sm mt-2">This usually takes a few seconds</p>
                        </motion.div>
                    ) : (
                        <>
                            {currentStep === 1 && (
                                <motion.div
                                    key="step1"
                                    initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }}
                                    transition={{ duration: 0.3 }}
                                >
                                    <div className="mb-8">
                                        <h2 className="text-2xl font-display font-semibold text-white">Create Account</h2>
                                        <p className="text-slate-400 mt-1">Enter your legal details as they appear on your ID.</p>
                                    </div>

                                    <form onSubmit={handleInfoSubmit} className="space-y-6">
                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                            <div>
                                                <label className="text-label">First Name</label>
                                                <input
                                                    required type="text" placeholder="e.g. John"
                                                    className="input-field"
                                                    value={formData.firstName}
                                                    onChange={e => setFormData({ ...formData, firstName: e.target.value })}
                                                />
                                            </div>
                                            <div>
                                                <label className="text-label">Last Name</label>
                                                <input
                                                    required type="text" placeholder="e.g. Doe"
                                                    className="input-field"
                                                    value={formData.lastName}
                                                    onChange={e => setFormData({ ...formData, lastName: e.target.value })}
                                                />
                                            </div>
                                        </div>

                                        <div>
                                            <label className="text-label">Email Address</label>
                                            <input
                                                required type="email" placeholder="john@example.com"
                                                className="input-field"
                                                value={formData.email}
                                                onChange={e => setFormData({ ...formData, email: e.target.value })}
                                            />
                                        </div>

                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                            <div>
                                                <label className="text-label">Date of Birth</label>
                                                <input
                                                    type="date"
                                                    className="input-field text-slate-200"
                                                    value={formData.dob}
                                                    onChange={e => setFormData({ ...formData, dob: e.target.value })}
                                                />
                                            </div>
                                            <div>
                                                <label className="text-label">ID Number (Optional)</label>
                                                <input
                                                    type="text"
                                                    className="input-field"
                                                    value={formData.idNumber}
                                                    onChange={e => setFormData({ ...formData, idNumber: e.target.value })}
                                                />
                                            </div>
                                        </div>

                                        <div className="flex items-center justify-between pt-6 border-t border-white/5">
                                            <div className="flex items-center text-slate-500 text-xs">
                                                <Lock size={12} className="mr-1" />
                                                256-bit Encrypted
                                            </div>
                                            <button className="btn-primary flex items-center gap-2">
                                                Continue <ArrowRight size={18} />
                                            </button>
                                        </div>
                                    </form>
                                </motion.div>
                            )}

                            {currentStep === 2 && (
                                <motion.div
                                    key="step2"
                                    initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                                    className="flex flex-col items-center"
                                >
                                    <div className="mb-8 text-center">
                                        <h2 className="text-2xl font-display font-semibold text-white">Scan ID</h2>
                                        <p className="text-slate-400 mt-1 max-w-sm mx-auto">
                                            Ensure all corners of the ID are visible and text is readable.
                                        </p>
                                    </div>

                                    <CameraCapture onCapture={handleIDCapture} instruction="Capture ID Document" allowUpload={true} />
                                </motion.div>
                            )}

                            {currentStep === 3 && (
                                <motion.div
                                    key="step3"
                                    initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                                    className="flex flex-col items-center"
                                >
                                    <div className="mb-8 text-center">
                                        <h2 className="text-2xl font-display font-semibold text-white">Liveness Check</h2>
                                    </div>

                                    {!status ? (
                                        <>
                                            <div className="bg-brand-900/20 border border-brand-500/20 rounded-lg p-4 mb-8 max-w-md text-center">
                                                <p className="text-brand-100 text-sm">
                                                    Please record a 5-second video. Move your head slightly to verify liveness.
                                                </p>
                                            </div>
                                            <CameraCapture
                                                mode="video"
                                                onCapture={handleVideoVerify}
                                                instruction="Start Recording"
                                                mimeType="video/webm;codecs=vp8"
                                            />
                                        </>
                                    ) : (
                                        <div className="text-center py-10">
                                            {status === 'approved' ? (
                                                <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }}>
                                                    <div className="w-20 h-20 bg-green-500/20 text-green-500 rounded-full flex items-center justify-center mx-auto mb-4">
                                                        <ShieldCheck size={40} />
                                                    </div>
                                                    <h3 className="text-2xl font-bold text-white mb-2">Verification Complete</h3>
                                                    <p className="text-slate-400">Proceeding to vehicle inspection...</p>
                                                </motion.div>
                                            ) : (
                                                <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }}>
                                                    <div className="w-20 h-20 bg-red-500/20 text-red-500 rounded-full flex items-center justify-center mx-auto mb-4">
                                                        <User size={40} />
                                                    </div>
                                                    <h3 className="text-2xl font-bold text-white mb-2">Verification Failed</h3>
                                                    <p className="text-slate-400 mb-6">{rejectReason || "We couldn't confirm the match."}</p>
                                                    <button onClick={() => setCurrentStep(2)} className="btn-secondary">Using a different ID?</button>
                                                </motion.div>
                                            )}
                                        </div>
                                    )}
                                </motion.div>
                            )}

                            {currentStep === 4 && (
                                <motion.div
                                    key="step4"
                                    initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                                    className="flex flex-col items-center"
                                >
                                    <div className="mb-6 text-center">
                                        <h2 className="text-2xl font-display font-semibold text-white">Vehicle Damage Analysis</h2>
                                        <p className="text-slate-400 mt-1 max-w-sm mx-auto">
                                            Upload multiple images of the vehicle damage for a comprehensive AI assessment.
                                        </p>
                                    </div>

                                    {!damageResult ? (
                                        <div className="w-full max-w-md">
                                            <input
                                                type="file"
                                                multiple
                                                accept="image/*"
                                                onChange={(e) => handleDamageUpload(e.target.files)}
                                                className="block w-full text-sm text-slate-400
                                                    file:mr-4 file:py-2 file:px-4
                                                    file:rounded-full file:border-0
                                                    file:text-sm file:font-semibold
                                                    file:bg-brand-600 file:text-white
                                                    hover:file:bg-brand-700
                                                    cursor-pointer bg-slate-900/50 rounded-lg border border-slate-700 p-2"
                                            />
                                            <p className="text-xs text-slate-500 mt-2 text-center">Select multiple images if needed.</p>
                                        </div>
                                    ) : (
                                        <motion.div
                                            initial={{ opacity: 0, y: 10 }}
                                            animate={{ opacity: 1, y: 0 }}
                                            className="w-full max-w-lg"
                                        >
                                            <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-6 mb-6">
                                                <div className="flex items-center gap-2 mb-4 text-brand-400">
                                                    <Car size={20} />
                                                    <span className="font-semibold">AI Assessment Result</span>
                                                </div>
                                                <p className="text-slate-300 text-sm leading-relaxed whitespace-pre-wrap">
                                                    {damageResult}
                                                </p>
                                            </div>

                                            <button
                                                onClick={() => setCurrentStep(5)}
                                                className="btn-primary w-full flex items-center justify-center gap-2"
                                            >
                                                Continue directly to Report Upload <ArrowRight size={18} />
                                            </button>
                                        </motion.div>
                                    )}
                                </motion.div>
                            )}

                            {currentStep === 5 && (
                                <motion.div
                                    key="step5"
                                    initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                                    className="flex flex-col items-center"
                                >
                                    <div className="mb-6 text-center">
                                        <h2 className="text-2xl font-display font-semibold text-white">Accident Report (Constat)</h2>
                                        <p className="text-slate-400 mt-1 max-w-sm mx-auto">
                                            Upload the accident report (PDF or Image) to extract details.
                                        </p>
                                    </div>

                                    <div className="w-full max-w-md">
                                        <input
                                            type="file"
                                            accept=".pdf,image/*"
                                            onChange={async (e) => {
                                                if (e.target.files?.[0]) {
                                                    setLoading(true);
                                                    try {
                                                        const res = await api.uploadConstat(sessionId, e.target.files[0]);
                                                        if (res.success) {
                                                            // Proceed to evaluation
                                                            setLoading(false);
                                                            handleClaimEvaluation(res.text);
                                                        } else {
                                                            showError("Extraction Failed", res.error);
                                                            setLoading(false);
                                                        }
                                                    } catch (err) {
                                                        showError("Upload Failed", err.message);
                                                        setLoading(false);
                                                    }
                                                }
                                            }}
                                            className="block w-full text-sm text-slate-400
                                                file:mr-4 file:py-2 file:px-4
                                                file:rounded-full file:border-0
                                                file:text-sm file:font-semibold
                                                file:bg-brand-600 file:text-white
                                                hover:file:bg-brand-700
                                                cursor-pointer bg-slate-900/50 rounded-lg border border-slate-700 p-2"
                                        />
                                    </div>
                                    <button
                                        onClick={() => navigate('/dashboard')}
                                        className="mt-6 text-slate-500 hover:text-white text-sm"
                                    >
                                        Skip this step
                                    </button>
                                </motion.div>
                            )}

                            {currentStep === 6 && (
                                <motion.div
                                    key="step6"
                                    initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                                    className="flex flex-col items-center text-center"
                                >
                                    <div className="mb-6">
                                        <h2 className="text-2xl font-display font-semibold text-white">Claim Evaluation</h2>
                                        <p className="text-slate-400 mt-1 max-w-sm mx-auto">
                                            AI-powered cross-verification of damage analysis and accident report.
                                        </p>
                                    </div>

                                    {status === 'evaluating' ? (
                                        <div className="flex flex-col items-center">
                                            <div className="w-16 h-16 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mb-4" />
                                            <p className="text-brand-300 animate-pulse">Analyzing Consistency...</p>
                                        </div>
                                    ) : (
                                        <motion.div
                                            initial={{ scale: 0.9, opacity: 0 }}
                                            animate={{ scale: 1, opacity: 1 }}
                                            className={`p-6 rounded-2xl border ${rejectReason === 'approved'
                                                ? 'bg-green-500/10 border-green-500/30'
                                                : 'bg-yellow-500/10 border-yellow-500/30'
                                                } max-w-lg w-full`}
                                        >
                                            <div className={`w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-4 ${rejectReason === 'approved' ? 'bg-green-500/20 text-green-500' : 'bg-yellow-500/20 text-yellow-500'
                                                }`}>
                                                {rejectReason === 'approved' ? <ShieldCheck size={32} /> : <User size={32} />}
                                            </div>

                                            <h3 className={`text-xl font-bold mb-2 ${rejectReason === 'approved' ? 'text-green-400' : 'text-yellow-400'
                                                }`}>
                                                {rejectReason === 'approved' ? 'Claim Validated' : 'Human Review Required'}
                                            </h3>

                                            <p className="text-slate-300 text-sm mb-6 leading-relaxed">
                                                {damageResult}
                                            </p>

                                            <button
                                                onClick={() => navigate('/dashboard')}
                                                className={`w-full py-3 rounded-lg font-semibold transition-colors flex items-center justify-center gap-2 ${rejectReason === 'approved'
                                                    ? 'bg-green-600 hover:bg-green-700 text-white'
                                                    : 'bg-yellow-600 hover:bg-yellow-700 text-black'
                                                    }`}
                                            >
                                                {rejectReason === 'approved' ? 'Go to Dashboard' : 'Proceed to Agent Review'} <ArrowRight size={18} />
                                            </button>
                                        </motion.div>
                                    )}
                                </motion.div>
                            )}
                        </>
                    )}
                </AnimatePresence>
            </motion.div>
        </div>
    );
};

export default RegistrationWizard;
