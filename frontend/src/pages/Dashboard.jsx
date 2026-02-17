import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, MessageSquare, Send, User, Shield, AlertTriangle, CheckCircle, Clock, Search, X } from 'lucide-react';
import { api } from '../services/api';

const Dashboard = () => {
    const [claims, setClaims] = useState([]);
    const [loading, setLoading] = useState(true);
    const [chatOpen, setChatOpen] = useState(false);
    const [messages, setMessages] = useState([
        { role: 'system', content: 'Hello! I am your GenID Insurance Assistant. I can help you with your claims and policy details. How can I assist you today?' }
    ]);
    const [input, setInput] = useState("");
    const [chatLoading, setChatLoading] = useState(false);

    const messagesEndRef = useRef(null);
    const userId = localStorage.getItem('user_id'); // Use user_id
    const sessionId = localStorage.getItem('session_id'); // Keep session_id for chat if needed, but api expects user_id for chat too?
    // Routes says: @router.post("/chat") ... session_id = data.get("session_id") # This is user_id in the new flow
    // So for chat we send user_id as session_id param.

    useEffect(() => {
        fetchClaims();
    }, []);

    const fetchClaims = async () => {
        if (!userId) {
            // Demo mode if no user_id
            setClaims([
                { id: "CLM-DEMO-01", date: "2024-02-14", type: "Vehicle Accident", status: "Approved", amount: "$1,200 (Est.)", damage_description: "Front bumper damage." },
                { id: "CLM-DEMO-02", date: "2023-11-10", type: "Windshield Repair", status: "Paid", amount: "$350.00", damage_description: "Crack in windshield." }
            ]);
            setLoading(false);
            return;
        }

        try {
            const res = await api.getClaims(userId); // Fetch by user_id
            setClaims(res.claims || []);
        } catch (err) {
            console.error("Failed to fetch claims", err);
        }
        setLoading(false);
    };

    const handleSend = async (e) => {
        e.preventDefault();
        if (!input.trim()) return;

        const userMsg = input;
        setMessages(prev => [...prev, { role: 'user', content: userMsg }]);
        setInput("");
        setChatLoading(true);

        try {
            // Pass userId as session_id to chat bot, as backend expects user_id for context
            const res = await api.chatWithBot(userId, userMsg);
            setMessages(prev => [...prev, { role: 'system', content: res.reply }]);
        } catch (err) {
            setMessages(prev => [...prev, { role: 'system', content: "Sorry, I'm having trouble connecting right now." }]);
        }
        setChatLoading(false);
    };

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages, chatOpen]);

    return (
        <div className="min-h-screen text-slate-50 relative z-10 font-sans">
            {/* Top Navigation */}
            <header className="border-b border-white/5 bg-slate-950/50 backdrop-blur-xl sticky top-0 z-50">
                <div className="max-w-7xl mx-auto px-6 h-16 flex justify-between items-center">
                    <div className="flex items-center gap-2">
                        <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
                            <Shield className="w-5 h-5 text-white" />
                        </div>
                        <span className="font-display font-bold text-lg tracking-tight">GenID Insurance</span>
                    </div>

                    <div className="flex items-center gap-4">
                        <div className="hidden md:block text-right">
                            <p className="text-sm font-semibold text-white">Yassine KADER</p>
                            <p className="text-xs text-brand-400">Policy #98210045</p>
                        </div>
                        <div className="w-9 h-9 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-400">
                            <User size={18} />
                        </div>
                    </div>
                </div>
            </header>

            <main className="max-w-7xl mx-auto px-6 py-8">
                {/* Stats Row */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
                    <div className="glass-panel p-6 rounded-xl border-l-4 border-brand-500">
                        <p className="text-slate-400 text-sm">Active Claims</p>
                        <p className="text-3xl font-bold text-white mt-1">{claims.filter(c => c.status !== 'Paid').length}</p>
                    </div>
                    <div className="glass-panel p-6 rounded-xl border-l-4 border-emerald-500">
                        <p className="text-slate-400 text-sm">Total Payouts (YTD)</p>
                        <p className="text-3xl font-bold text-white mt-1">$470.00</p>
                    </div>
                    <div className="glass-panel p-6 rounded-xl border-l-4 border-blue-500">
                        <p className="text-slate-400 text-sm">Next Premium</p>
                        <p className="text-3xl font-bold text-white mt-1">$120.50</p>
                        <p className="text-xs text-slate-500 mt-1">Due Mar 01, 2026</p>
                    </div>
                </div>

                {/* Claims List */}
                <div className="glass-panel rounded-2xl overflow-hidden min-h-[500px]">
                    <div className="p-6 border-b border-white/5 flex justify-between items-center">
                        <h2 className="text-xl font-display font-semibold text-white">Recent Claims</h2>
                        <button className="btn-secondary text-sm flex items-center gap-2">
                            <Search size={16} /> Filter
                        </button>
                    </div>

                    {loading ? (
                        <div className="p-12 text-center text-slate-500">Loading claims...</div>
                    ) : (
                        <div className="overflow-x-auto">
                            <table className="w-full text-left border-collapse">
                                <thead>
                                    <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-white/5 bg-slate-900/50">
                                        <th className="p-4 font-medium">Claim ID</th>
                                        <th className="p-4 font-medium">Date</th>
                                        <th className="p-4 font-medium">Type</th>
                                        <th className="p-4 font-medium">Description</th>
                                        <th className="p-4 font-medium">Est. Amount</th>
                                        <th className="p-4 font-medium">Status</th>
                                    </tr>
                                </thead>
                                <tbody className="text-sm divide-y divide-white/5">
                                    {claims.map((claim, idx) => (
                                        <tr key={idx} className="hover:bg-white/5 transition-colors">
                                            <td className="p-4 text-brand-300 font-mono">{claim.id}</td>
                                            <td className="p-4 text-slate-300">{claim.date}</td>
                                            <td className="p-4 text-white font-medium">{claim.type}</td>
                                            <td className="p-4 text-slate-400 max-w-xs truncate">{claim.damage_description}</td>
                                            <td className="p-4 text-white">{claim.amount}</td>
                                            <td className="p-4">
                                                <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${claim.status === 'Approved' || claim.status === 'Paid'
                                                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                                                    : claim.status === 'Under Review'
                                                        ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20'
                                                        : 'bg-red-500/10 text-red-400 border-red-500/20'
                                                    }`}>
                                                    {claim.status === 'Approved' || claim.status === 'Paid' ? <CheckCircle size={12} /> :
                                                        claim.status === 'Under Review' ? <Clock size={12} /> : <AlertTriangle size={12} />}
                                                    {claim.status}
                                                </span>
                                            </td>
                                        </tr>
                                    ))}
                                    {claims.length === 0 && (
                                        <tr>
                                            <td colSpan="6" className="p-8 text-center text-slate-500">
                                                No claims found.
                                            </td>
                                        </tr>
                                    )}
                                </tbody>
                            </table>
                        </div>
                    )}
                </div>
            </main>

            {/* Chatbot Widget */}
            <AnimatePresence>
                {chatOpen && (
                    <motion.div
                        initial={{ opacity: 0, y: 20, scale: 0.95 }}
                        animate={{ opacity: 1, y: 0, scale: 1 }}
                        exit={{ opacity: 0, y: 20, scale: 0.95 }}
                        className="fixed bottom-24 right-6 w-96 h-[500px] bg-slate-900 border border-slate-700 rounded-2xl shadow-2xl flex flex-col z-50 overflow-hidden"
                    >
                        {/* Header */}
                        <div className="p-4 bg-brand-700 flex justify-between items-center text-white">
                            <div className="flex items-center gap-2">
                                <MessageSquare size={18} />
                                <span className="font-semibold">Support Assistant</span>
                            </div>
                            <button onClick={() => setChatOpen(false)} className="hover:bg-brand-600 p-1 rounded">
                                <X size={18} />
                            </button>
                        </div>

                        {/* Messages */}
                        <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-950/50">
                            {messages.map((msg, i) => (
                                <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                                    <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm ${msg.role === 'user'
                                        ? 'bg-brand-600 text-white rounded-br-none'
                                        : 'bg-slate-800 text-slate-200 border border-slate-700 rounded-bl-none'
                                        }`}>
                                        {msg.content}
                                    </div>
                                </div>
                            ))}
                            {chatLoading && (
                                <div className="flex justify-start">
                                    <div className="bg-slate-800 rounded-2xl rounded-bl-none px-4 py-3 border border-slate-700">
                                        <div className="flex gap-1">
                                            <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                                            <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                                            <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                                        </div>
                                    </div>
                                </div>
                            )}
                            <div ref={messagesEndRef} />
                        </div>

                        {/* Input */}
                        <form onSubmit={handleSend} className="p-4 border-t border-slate-700 bg-slate-900">
                            <div className="relative">
                                <input
                                    type="text"
                                    placeholder="Ask about your claims..."
                                    className="w-full bg-slate-950 border border-slate-700 rounded-full pl-4 pr-12 py-3 text-sm text-white focus:outline-none focus:border-brand-500 transition-colors"
                                    value={input}
                                    onChange={e => setInput(e.target.value)}
                                />
                                <button
                                    type="submit"
                                    disabled={!input.trim() || chatLoading}
                                    className="absolute right-2 top-1/2 -translate-y-1/2 p-2 bg-brand-600 hover:bg-brand-500 rounded-full text-white transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                    <Send size={16} />
                                </button>
                            </div>
                        </form>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Chat Trigger Button */}
            <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setChatOpen(!chatOpen)}
                className="fixed bottom-6 right-6 w-14 h-14 bg-brand-600 hover:bg-brand-500 text-white rounded-full shadow-lg shadow-brand-900/50 flex items-center justify-center z-50 transition-colors"
            >
                {chatOpen ? <X size={24} /> : <MessageSquare size={24} />}
            </motion.button>
        </div>
    );
};

export default Dashboard;
