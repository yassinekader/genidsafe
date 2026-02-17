import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Shield, CheckCircle, XCircle, MessageSquare, Send, User } from 'lucide-react';
import ReactMarkdown from 'react-markdown';

const AdminDashboard = () => {
    const [claims, setClaims] = useState([]);
    const [loading, setLoading] = useState(true);
    const [chatOpen, setChatOpen] = useState(false);
    const [messages, setMessages] = useState([
        { role: 'system', content: 'Admin Assistant ready. Ask me about claim statistics or risk analysis.' }
    ]);
    const [input, setInput] = useState("");

    const [selectedClaim, setSelectedClaim] = useState(null);

    useEffect(() => {
        fetchClaims();
    }, []);

    const fetchClaims = async () => {
        try {
            const res = await api.adminGetClaims();
            setClaims(res.claims || []);
        } catch (err) {
            console.error("Failed to fetch admin claims", err);
        }
        setLoading(false);
    };

    const handleVerify = async (id, status) => {
        try {
            await api.verifyClaim(id, status);
            // update local state
            setClaims(prev => prev.map(c => c.id === id ? { ...c, status } : c));
        } catch (err) {
            alert("Action failed");
        }
    };

    const handleChat = async (e) => {
        e.preventDefault();
        if (!input.trim()) return;
        const msg = input;
        setMessages(prev => [...prev, { role: 'user', content: msg }]);
        setInput("");

        try {
            const res = await api.adminChat(msg);
            setMessages(prev => [...prev, { role: 'system', content: res.reply }]);
        } catch (err) {
            setMessages(prev => [...prev, { role: 'system', content: "Error connecting to Admin RAG." }]);
        }
    };

    const API_URL = 'http://localhost:8000/api';
    // Helper to get filename from path
    const getFileName = (path) => path ? path.split('/').pop() : null;
    const getFileUrl = (filename) => `${API_URL}/files/${filename}`;

    return (
        <div className="min-h-screen bg-slate-950 text-slate-50 p-6 font-sans">
            <header className="flex justify-between items-center mb-8 border-b border-white/10 pb-6">
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-red-600 rounded-lg flex items-center justify-center">
                        <Shield className="text-white" size={20} />
                    </div>
                    <div>
                        <h1 className="text-xl font-bold font-display">Admin Console</h1>
                        <p className="text-xs text-slate-400">GenID Safe Internal</p>
                    </div>
                </div>
                <div className="flex items-center gap-4">
                    <button onClick={() => setChatOpen(!chatOpen)} className="btn-secondary flex items-center gap-2">
                        <MessageSquare size={16} /> AI Insight
                    </button>
                    <div className="w-8 h-8 rounded-full bg-slate-800 flex items-center justify-center text-xs font-mono">AD</div>
                </div>
            </header>

            <main className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2">
                    <div className="glass-panel rounded-xl p-6">
                        <h2 className="text-lg font-semibold mb-4">Pending Claims Review</h2>
                        {loading ? <p>Loading...</p> : (
                            <div className="overflow-x-auto">
                                <table className="w-full text-left text-sm">
                                    <thead className="text-slate-500 border-b border-white/5">
                                        <tr>
                                            <th className="p-3">User</th>
                                            <th className="p-3">Claim ID</th>
                                            <th className="p-3">Score</th>
                                            <th className="p-3">Status</th>
                                            <th className="p-3 text-right">Actions</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-white/5">
                                        {claims.map(claim => (
                                            <tr key={claim.id} className="group hover:bg-white/5 cursor-pointer" onClick={() => setSelectedClaim(claim)}>
                                                <td className="p-3 font-medium">{claim.user_name}</td>
                                                <td className="p-3 font-mono text-slate-400">{claim.id}</td>
                                                <td className="p-3">
                                                    <span className={`px-2 py-1 rounded text-xs font-bold ${claim.score >= 80 ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'
                                                        }`}>
                                                        {claim.score}
                                                    </span>
                                                </td>
                                                <td className="p-3">
                                                    <span className={`text-xs px-2 py-1 rounded-full border ${claim.status === 'Approved' ? 'border-green-500/30 text-green-400' :
                                                        claim.status === 'Rejected' ? 'border-red-500/30 text-red-400' :
                                                            'border-yellow-500/30 text-yellow-400'
                                                        }`}>{claim.status}</span>
                                                </td>
                                                <td className="p-3 text-right">
                                                    {claim.status === 'Under Review' && (
                                                        <div className="flex gap-2 justify-end" onClick={e => e.stopPropagation()}>
                                                            <button onClick={() => handleVerify(claim.id, 'Approved')} className="p-1 hover:text-green-400"><CheckCircle size={18} /></button>
                                                            <button onClick={() => handleVerify(claim.id, 'Rejected')} className="p-1 hover:text-red-400"><XCircle size={18} /></button>
                                                        </div>
                                                    )}
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}
                    </div>
                </div>

                {/* AI Sidebar */}
                <div className={`fixed inset-y-0 right-0 w-96 bg-slate-900 border-l border-white/10 p-4 transform transition-transform duration-300 z-50 ${chatOpen ? 'translate-x-0' : 'translate-x-full'} lg:relative lg:transform-none lg:w-auto lg:block lg:translate-x-0`}>
                    <div className="h-full flex flex-col">
                        <div className="mb-4">
                            <h3 className="font-semibold text-brand-400 flex items-center gap-2"><MessageSquare size={16} /> Global Claim Intelligence</h3>
                            <p className="text-xs text-slate-500">Query across all user claims.</p>
                        </div>
                        <div className="flex-1 overflow-y-auto space-y-4 mb-4 pr-2">
                            {messages.map((m, i) => (
                                <div key={i} className={`p-3 rounded-lg text-sm ${m.role === 'user' ? 'bg-brand-900/50 text-white ml-8' : 'bg-slate-800 text-slate-300 mr-8'
                                    }`}>
                                    {m.content}
                                </div>
                            ))}
                        </div>
                        <form onSubmit={handleChat} className="mt-auto flex gap-2">
                            <input
                                className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
                                placeholder="Ask about risk trends..."
                                value={input}
                                onChange={e => setInput(e.target.value)}
                            />
                            <button type="submit" className="p-2 bg-brand-600 rounded-lg text-white hover:bg-brand-500"><Send size={16} /></button>
                        </form>
                    </div>
                </div>
            </main>

            {/* Claim Detail Modal */}
            {selectedClaim && (
                <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-6">
                    <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-5xl max-h-[90vh] overflow-y-auto p-6 relative">
                        <button
                            onClick={() => setSelectedClaim(null)}
                            className="absolute top-4 right-4 px-4 py-2 bg-slate-800 rounded-xl hover:bg-slate-700 transition flex items-center gap-2 text-sm text-slate-300 hover:text-white"
                        >
                            ← Back to Claims
                        </button>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                            <div>
                                <h2 className="text-2xl font-bold font-display text-white mb-2">Claim Analysis</h2>
                                <span className={`inline-block px-3 py-1 rounded text-xs font-bold mb-6 ${selectedClaim.score >= 80 ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'
                                    }`}>
                                    Confidence Score: {selectedClaim.score}
                                </span>

                                <div className="space-y-4">
                                    <div className="bg-slate-800/50 p-4 rounded-xl border border-white/5">
                                        <h3 className="text-sm font-semibold text-brand-400 mb-2">AI Reasoning</h3>
                                        <div className="text-slate-300 text-sm leading-relaxed prose prose-invert prose-sm max-w-none">
                                            <ReactMarkdown>{selectedClaim.reasoning || ''}</ReactMarkdown>
                                        </div>
                                    </div>
                                    <div className="bg-slate-800/50 p-4 rounded-xl border border-white/5">
                                        <h3 className="text-sm font-semibold text-brand-400 mb-2">Damage Description</h3>
                                        <div className="text-slate-300 text-sm leading-relaxed prose prose-invert prose-sm max-w-none">
                                            <ReactMarkdown>{selectedClaim.damage || ''}</ReactMarkdown>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <div>
                                <h3 className="text-lg font-semibold mb-4 text-white">Evidence Files</h3>
                                <div className="space-y-4">
                                    {selectedClaim.video_file && (
                                        <div className="bg-black/50 rounded-lg overflow-hidden border border-white/10">
                                            <p className="text-xs text-slate-400 p-2 bg-slate-800">Liveness Video</p>
                                            <video controls className="w-full h-auto max-h-48">
                                                <source src={getFileUrl(selectedClaim.video_file)} type="video/webm" />
                                            </video>
                                        </div>
                                    )}

                                    <div className="grid grid-cols-2 gap-2">
                                        {selectedClaim.id_file && (
                                            <div className="bg-slate-800 rounded-lg p-1">
                                                <p className="text-xs text-slate-400 mb-1 text-center">ID Card</p>
                                                <img src={getFileUrl(selectedClaim.id_file)} className="w-full h-32 object-contain rounded" />
                                            </div>
                                        )}
                                        {selectedClaim.constat_file && (
                                            <div className="bg-slate-800 rounded-lg p-1 col-span-2">
                                                <p className="text-xs text-slate-400 mb-1 text-center">Constat</p>
                                                {selectedClaim.constat_file.endsWith('.pdf') ? (
                                                    <iframe
                                                        src={getFileUrl(selectedClaim.constat_file)}
                                                        className="w-full h-64 rounded border border-white/10"
                                                        title="Constat PDF"
                                                    />
                                                ) : (
                                                    <img src={getFileUrl(selectedClaim.constat_file)} className="w-full h-32 object-contain rounded" />
                                                )}
                                            </div>
                                        )}
                                    </div>

                                    <div>
                                        <p className="text-xs text-slate-400 mb-2">Damage Images</p>
                                        <div className="flex gap-2 overflow-x-auto pb-2">
                                            {selectedClaim.damage_files && selectedClaim.damage_files.map((f, i) => (
                                                <img key={i} src={getFileUrl(f)} className="h-24 w-auto rounded border border-white/10" />
                                            ))}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default AdminDashboard;
