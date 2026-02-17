import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertCircle, X } from 'lucide-react';

const ErrorPopup = ({ isOpen, onClose, title, message, details }) => {
    return (
        <AnimatePresence>
            {isOpen && (
                <div className="fixed inset-0 z-50 flex items-center justify-center px-4">
                    {/* Backdrop */}
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        onClick={onClose}
                        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
                    />

                    {/* Modal */}
                    <motion.div
                        initial={{ opacity: 0, scale: 0.9, y: 20 }}
                        animate={{ opacity: 1, scale: 1, y: 0 }}
                        exit={{ opacity: 0, scale: 0.9, y: 20 }}
                        className="relative bg-slate-900 border border-red-500/20 rounded-2xl p-6 w-full max-w-md shadow-2xl shadow-red-500/10"
                    >
                        {/* Close Button */}
                        <button
                            onClick={onClose}
                            className="absolute top-4 right-4 text-slate-400 hover:text-white transition-colors"
                        >
                            <X size={20} />
                        </button>

                        <div className="flex flex-col items-center text-center">
                            <div className="w-12 h-12 rounded-full bg-red-500/10 flex items-center justify-center text-red-500 mb-4">
                                <AlertCircle size={24} />
                            </div>

                            <h3 className="text-xl font-bold text-white mb-2">{title || "Error"}</h3>
                            <p className="text-slate-300 mb-4">{message}</p>

                            {details && details.length > 0 && (
                                <div className="w-full bg-red-500/5 border border-red-500/10 rounded-lg p-3 mb-6 text-left">
                                    <p className="text-xs text-red-400 font-semibold mb-2 uppercase tracking-wide">Issues found:</p>
                                    <ul className="list-disc list-inside space-y-1">
                                        {details.map((detail, idx) => (
                                            <li key={idx} className="text-sm text-slate-300">{detail}</li>
                                        ))}
                                    </ul>
                                </div>
                            )}

                            <button
                                onClick={onClose}
                                className="btn-primary w-full bg-red-600 hover:bg-red-500 border-none"
                            >
                                Dismiss
                            </button>
                        </div>
                    </motion.div>
                </div>
            )}
        </AnimatePresence>
    );
};

export default ErrorPopup;
