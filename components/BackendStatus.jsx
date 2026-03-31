import React, { useState, useEffect } from 'react';
import { CheckCircle2, XCircle, Loader2 } from 'lucide-react';







const StatusItem = ({ label, status, port }) => {
  return (
    <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-black/40 border border-white/5">
      <div className="flex items-center gap-1.5">
        {status === 'checking' && <Loader2 className="w-3 h-3 text-blue-400 animate-spin" />}
        {status === 'online' && <CheckCircle2 className="w-3 h-3 text-emerald-400" />}
        {status === 'offline' && <XCircle className="w-3 h-3 text-rose-400" />}
        <span className="text-[9px] font-mono uppercase tracking-widest text-gray-400">{label}</span>
      </div>
      <div className={`w-1 h-1 rounded-full ${
      status === 'online' ? 'bg-emerald-400 animate-pulse' :
      status === 'offline' ? 'bg-rose-400' :
      'bg-blue-400'}`
      } />
    </div>);

};

export const BackendStatus = () => {
  const [fastApiStatus, setFastApiStatus] = useState('checking');
  const [flaskStatus, setFlaskStatus] = useState('checking');

  const checkStatuses = async () => {
    // Check FastAPI (AI Service) - Port 8000
    try {
      const res = await fetch('/api/gemini/health', { method: 'GET' });
      if (res.ok) setFastApiStatus('online');else
      setFastApiStatus('offline');
    } catch {
      setFastApiStatus('offline');
    }

    // Check Flask (Pipeline) - Port 5001
    try {
      const res = await fetch('/api/tryon', { method: 'GET' });
      if (res.ok) {
        const data = await res.json();
        if (data.status === 'backend_offline') setFlaskStatus('offline');else
        setFlaskStatus('online');
      } else {
        setFlaskStatus('offline');
      }
    } catch {
      setFlaskStatus('offline');
    }
  };

  useEffect(() => {
    checkStatuses();
    const interval = setInterval(checkStatuses, 30000); // Check every 30s
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex items-center gap-2">
      <StatusItem label="AI-Srv" status={fastApiStatus} port={8000} />
      <StatusItem label="Pipeline" status={flaskStatus} port={5001} />
    </div>);

};