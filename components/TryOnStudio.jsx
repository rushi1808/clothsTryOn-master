'use client';

import React, { useState, useRef, useCallback } from 'react';
import {
  Upload, X, Download, Zap, CheckCircle, Loader2,
  AlertTriangle, RefreshCw, ChevronDown, ChevronUp, Info, Sparkles } from
'lucide-react';
import { PipelineVisualizer } from './PipelineVisualizer';

// ─── Sample Data ──────────────────────────────────────────────────────────────

const SAMPLE_MODELS = [
  {
    id: 'model-1',
    label: 'Man – Casual',
    thumb: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=200&h=280&fit=crop&crop=face',
    full: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=768&h=1024&fit=crop',
  },
  {
    id: 'model-2',
    label: 'Woman – Studio',
    thumb: 'https://images.unsplash.com/photo-1529626455594-4ff0802cfb7e?w=200&h=280&fit=crop&crop=face',
    full: 'https://images.unsplash.com/photo-1529626455594-4ff0802cfb7e?w=768&h=1024&fit=crop',
  },
  {
    id: 'model-3',
    label: 'Man – Street',
    thumb: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=200&h=280&fit=crop&crop=face',
    full: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=768&h=1024&fit=crop',
  },
  {
    id: 'model-4',
    label: 'Woman – Fashion',
    thumb: 'https://images.unsplash.com/photo-1496747611176-843222e1e57c?w=200&h=280&fit=crop&crop=top',
    full: 'https://images.unsplash.com/photo-1496747611176-843222e1e57c?w=768&h=1024&fit=crop',
  },
  {
    id: 'model-5',
    label: 'Man – Smart',
    thumb: 'https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=200&h=280&fit=crop&crop=face',
    full: 'https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=768&h=1024&fit=crop',
  },
  {
    id: 'model-6',
    label: 'Woman – Natural',
    thumb: 'https://images.unsplash.com/photo-1531746020798-e6953c6e8e04?w=200&h=280&fit=crop&crop=face',
    full: 'https://images.unsplash.com/photo-1531746020798-e6953c6e8e04?w=768&h=1024&fit=crop',
  },
];

const SAMPLE_GARMENTS = [
  {
    id: 'garment-1',
    label: 'White Oxford Shirt',
    category: 'top',
    thumb: 'https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-2',
    label: 'Black Hoodie',
    category: 'top',
    thumb: 'https://images.unsplash.com/photo-1556821840-3a63f15732ce?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1556821840-3a63f15732ce?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-3',
    label: 'Denim Jeans',
    category: 'bottom',
    thumb: 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-4',
    label: 'Floral Dress',
    category: 'one-piece',
    thumb: 'https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-5',
    label: 'Leather Jacket',
    category: 'outerwear',
    thumb: 'https://images.unsplash.com/photo-1548883354-94bcfe321cbb?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1548883354-94bcfe321cbb?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-6',
    label: 'Graphic Tee',
    category: 'top',
    thumb: 'https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-7',
    label: 'Cargo Pants',
    category: 'bottom',
    thumb: 'https://images.unsplash.com/photo-1565084888279-aca607bb7f82?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1565084888279-aca607bb7f82?w=768&h=1024&fit=crop',
  },
  {
    id: 'garment-8',
    label: 'Knit Sweater',
    category: 'top',
    thumb: 'https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=200&h=270&fit=crop',
    full: 'https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=768&h=1024&fit=crop',
  },
];

// ─── Helpers ─────────────────────────────────────────────────────────────────

async function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

async function urlToBase64(url) {
  const res = await fetch(url);
  const blob = await res.blob();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

function downloadImage(dataUri, filename) {
  const a = document.createElement('a');
  a.href = dataUri;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

// ─── Sample Picker ────────────────────────────────────────────────────────────

function SamplePicker({ title, items, onSelect, selectedId }) {
  return (
    <div>
      <p className="font-mono text-[9px] uppercase tracking-widest text-zinc-500 mb-2 flex items-center gap-1.5">
        <Sparkles className="w-3 h-3 text-orange-400" />
        {title}
      </p>
      <div className="flex gap-2 overflow-x-auto no-scrollbar pb-1">
        {items.map((item) => (
          <button
            key={item.id}
            onClick={() => onSelect(item)}
            title={item.label}
            className={`relative flex-shrink-0 w-16 rounded-xl overflow-hidden border-2 transition-all hover:scale-105 ${
              selectedId === item.id
                ? 'border-orange-500 shadow-[0_0_12px_rgba(249,115,22,0.5)]'
                : 'border-white/10 hover:border-orange-400/50'
            }`}
          >
            <img
              src={item.thumb}
              alt={item.label}
              className="w-full aspect-[3/4] object-cover"
              loading="lazy"
            />
            {selectedId === item.id && (
              <div className="absolute inset-0 bg-orange-500/20 flex items-center justify-center">
                <CheckCircle className="w-5 h-5 text-orange-400" />
              </div>
            )}
            <div className="absolute bottom-0 left-0 right-0 bg-black/70 px-1 py-0.5">
              <p className="font-mono text-[6px] text-white truncate text-center">{item.label}</p>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}

// ─── Upload Zone ─────────────────────────────────────────────────────────────

function UploadZone({ label, sublabel, icon, value, onChange, id, onClear }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handle = useCallback(async (file) => {
    if (!file.type.startsWith('image/')) return;
    const b64 = await fileToBase64(file);
    onChange(b64);
  }, [onChange]);

  const onDrop = (e) => {
    e.preventDefault(); setDragging(false);
    if (e.dataTransfer.files[0]) handle(e.dataTransfer.files[0]);
  };

  return (
    <div className="relative flex-1">
      {value ? (
        <div className="relative rounded-2xl overflow-hidden border border-white/10 bg-zinc-900 aspect-[3/4]">
          <img src={value} alt={label} className="w-full h-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent" />
          <div className="absolute bottom-3 left-3">
            <span className="font-mono text-[9px] uppercase tracking-widest text-zinc-300 bg-black/50 px-2 py-1 rounded-full">
              {label}
            </span>
          </div>
          <button
            onClick={onClear}
            className="absolute top-2 right-2 w-7 h-7 bg-black/60 hover:bg-red-500 text-white rounded-full flex items-center justify-center transition-all"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      ) : (
        <button
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`w-full aspect-[3/4] rounded-2xl border-2 border-dashed flex flex-col items-center justify-center gap-3 transition-all ${
            dragging
              ? 'border-orange-500 bg-orange-500/10'
              : 'border-zinc-700 bg-zinc-900/60 hover:border-zinc-500 hover:bg-zinc-900'
          }`}
        >
          <div className="text-4xl">{icon}</div>
          <div className="text-center">
            <p className="text-white font-medium text-sm">{label}</p>
            <p className="text-zinc-500 text-xs mt-1">{sublabel}</p>
          </div>
          <div className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-white/5 border border-white/10 text-zinc-400 text-xs">
            <Upload className="w-3 h-3" />
            <span>Upload Image</span>
          </div>
        </button>
      )}
      <input
        ref={inputRef} id={id} type="file" accept="image/*"
        className="hidden"
        onChange={async (e) => { if (e.target.files?.[0]) await handle(e.target.files[0]); }}
      />
    </div>
  );
}

// ─── Metric Badge ─────────────────────────────────────────────────────────────

function MetricBadge({ label, value, unit = '', higherBetter = true, tooltip }) {
  if (value === null || value === undefined) return null;
  const pct = higherBetter ? value : 1 - Math.min(value, 1);
  const color = pct > 0.7 ? '#10b981' : pct > 0.4 ? '#f59e0b' : '#ef4444';

  return (
    <div className="flex flex-col items-center p-2 rounded-xl bg-white/5 border border-white/10 min-w-[72px]" title={tooltip}>
      <span className="font-mono text-[7px] uppercase tracking-widest text-zinc-500 mb-1">{label}</span>
      <span className="font-mono text-base font-bold" style={{ color }}>
        {typeof value === 'number' ? value.toFixed(3) : value}{unit}
      </span>
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

export function TryOnStudio() {
  const [personImage, setPersonImage] = useState(null);
  const [garmentImage, setGarmentImage] = useState(null);
  const [result, setResult] = useState(null);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState(null);
  const [currentStep, setCurrentStep] = useState(-1);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [useSd, setUseSd] = useState(true);
  const [sdSteps, setSdSteps] = useState(25);
  const [backendStatus, setBackendStatus] = useState('unknown');
  const [selectedModelId, setSelectedModelId] = useState(null);
  const [selectedGarmentId, setSelectedGarmentId] = useState(null);
  const [loadingSample, setLoadingSample] = useState(null); // 'model' | 'garment' | null

  const buildPipelineSteps = (res, isProcessing, step) => {
    const defs = [
      { key: 'input', label: 'Person Input', imageKey: 'person_image' },
      { key: 'pose_detection', label: 'Pose Detection', imageKey: 'pose_image' },
      { key: 'clothing_mask', label: 'Clothing Mask', imageKey: 'mask_image' },
      { key: 'skin_inpainting', label: 'Skin Inpainting', imageKey: 'inpainted_image' },
      { key: 'garment_alignment', label: 'Final Result', imageKey: 'final_image' },
    ];

    return defs.map((d, i) => {
      let status = 'pending';
      let image;
      if (res) {
        if (d.imageKey && res[d.imageKey]) { image = res[d.imageKey]; status = 'done'; }
      } else if (isProcessing) {
        if (i < step) status = 'done';
        else if (i === step) status = 'active';
      }
      if (d.key === 'input' && personImage) {
        image = personImage;
        if (!isProcessing && !res) status = 'done';
      }
      return { ...d, status, image };
    });
  };

  React.useEffect(() => {
    fetch('/api/tryon').then(r => r.json()).then(d => {
      setBackendStatus(d.status === 'backend_offline' ? 'offline' : 'online');
    }).catch(() => setBackendStatus('offline'));
  }, []);

  React.useEffect(() => {
    if (!processing) { setCurrentStep(-1); return; }
    let step = 0;
    setCurrentStep(0);
    const interval = setInterval(() => {
      step = Math.min(step + 1, 4);
      setCurrentStep(step);
    }, useSd ? 12000 : 4000);
    return () => clearInterval(interval);
  }, [processing, useSd]);

  // Load sample model
  const handleSelectModel = async (model) => {
    setSelectedModelId(model.id);
    setLoadingSample('model');
    try {
      const b64 = await urlToBase64(model.full);
      setPersonImage(b64);
    } catch (e) {
      console.error('Failed to load sample model:', e);
    } finally {
      setLoadingSample(null);
    }
  };

  // Load sample garment
  const handleSelectGarment = async (garment) => {
    setSelectedGarmentId(garment.id);
    setLoadingSample('garment');
    try {
      const b64 = await urlToBase64(garment.full);
      setGarmentImage(b64);
    } catch (e) {
      console.error('Failed to load sample garment:', e);
    } finally {
      setLoadingSample(null);
    }
  };

  const handleGenerate = async () => {
    if (!personImage || !garmentImage) return;
    setProcessing(true);
    setError(null);
    setResult(null);

    try {
      const res = await fetch('/api/tryon', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          person_image: personImage,
          garment_image: garmentImage,
          use_sd: useSd ? 'true' : 'false',
          sd_steps: String(sdSteps)
        })
      });

      const data = await res.json();
      if (!res.ok || data.error) throw new Error(data.error || data.detail || 'Pipeline failed');
      setResult(data);
    } catch (e) {
      setError(e.message || 'Unknown error');
    } finally {
      setProcessing(false);
    }
  };

  const pipelineSteps = buildPipelineSteps(result, processing, currentStep);
  const hasResult = !!result?.final_image;

  return (
    <div className="min-h-screen bg-black text-white py-8 px-4">
      {/* Header */}
      <div className="max-w-6xl mx-auto mb-6">
        <div className="flex items-center gap-4 mb-2">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-500 to-pink-600 flex items-center justify-center text-lg">
            👗
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">Try-On Studio</h1>
            <p className="text-zinc-500 text-sm">Diffusion-based virtual try-on pipeline</p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${
              backendStatus === 'online' ? 'bg-emerald-500 shadow-[0_0_6px_rgba(16,185,129,0.8)]' :
              backendStatus === 'offline' ? 'bg-red-500' : 'bg-zinc-500'}`}
            />
            <span className="font-mono text-[9px] uppercase tracking-widest text-zinc-500">
              {backendStatus === 'online' ? 'Backend Online' :
               backendStatus === 'offline' ? 'Backend Offline' : 'Checking...'}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2 overflow-x-auto no-scrollbar py-2">
          {['📸 Person Input', '🦾 Pose Detection', '🎭 Clothing Mask', '✨ Skin Inpainting', '👕 Garment Alignment'].map((s, i, arr) => (
            <React.Fragment key={s}>
              <span className="font-mono text-[9px] text-zinc-500 whitespace-nowrap">{s}</span>
              {i < arr.length - 1 && <span className="text-zinc-700">→</span>}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* Main layout */}
      <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-[1fr_1fr_1.3fr] gap-6">

        {/* ── Left: Inputs ── */}
        <div className="space-y-4">
          <h2 className="font-mono text-[10px] uppercase tracking-widest text-zinc-500">Inputs</h2>

          {/* Upload zones */}
          <div className="flex gap-3">
            <div className="relative flex-1">
              {loadingSample === 'model' && !personImage && (
                <div className="aspect-[3/4] rounded-2xl border-2 border-dashed border-orange-500/50 bg-orange-500/5 flex flex-col items-center justify-center gap-2">
                  <Loader2 className="w-8 h-8 text-orange-400 animate-spin" />
                  <p className="font-mono text-[9px] text-orange-400 uppercase">Loading...</p>
                </div>
              )}
              {!(loadingSample === 'model' && !personImage) && (
                <UploadZone
                  id="person-upload" label="Person" sublabel="Full body photo"
                  icon="🧍" value={personImage}
                  onChange={setPersonImage} onClear={() => { setPersonImage(null); setResult(null); setSelectedModelId(null); }}
                />
              )}
            </div>
            <div className="relative flex-1">
              {loadingSample === 'garment' && !garmentImage && (
                <div className="aspect-[3/4] rounded-2xl border-2 border-dashed border-orange-500/50 bg-orange-500/5 flex flex-col items-center justify-center gap-2">
                  <Loader2 className="w-8 h-8 text-orange-400 animate-spin" />
                  <p className="font-mono text-[9px] text-orange-400 uppercase">Loading...</p>
                </div>
              )}
              {!(loadingSample === 'garment' && !garmentImage) && (
                <UploadZone
                  id="garment-upload" label="Garment" sublabel="Flat-lay clothing"
                  icon="👕" value={garmentImage}
                  onChange={setGarmentImage} onClear={() => { setGarmentImage(null); setResult(null); setSelectedGarmentId(null); }}
                />
              )}
            </div>
          </div>

          {/* ── Sample Models Picker ── */}
          <div className="rounded-xl border border-white/10 bg-zinc-900/60 p-3 space-y-3">
            <SamplePicker
              title="Sample Models — click to use"
              items={SAMPLE_MODELS}
              onSelect={handleSelectModel}
              selectedId={selectedModelId}
            />
            <div className="border-t border-white/5" />
            <SamplePicker
              title="Sample Garments — click to use"
              items={SAMPLE_GARMENTS}
              onSelect={handleSelectGarment}
              selectedId={selectedGarmentId}
            />
          </div>

          {/* Advanced settings */}
          <div className="rounded-xl border border-white/10 bg-zinc-900/60 overflow-hidden">
            <button
              onClick={() => setShowAdvanced(v => !v)}
              className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-white/5 transition-colors"
            >
              <span className="font-mono text-[9px] uppercase tracking-widest text-zinc-400">Advanced Settings</span>
              {showAdvanced ? <ChevronUp className="w-4 h-4 text-zinc-500" /> : <ChevronDown className="w-4 h-4 text-zinc-500" />}
            </button>
            {showAdvanced && (
              <div className="px-4 pb-4 space-y-4 border-t border-white/5 pt-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-white text-xs font-medium">Stable Diffusion Inpainting</p>
                    <p className="text-zinc-500 text-[10px] mt-0.5">Requires GPU + model download (~4GB). Faster CPU fallback uses OpenCV.</p>
                  </div>
                  <button
                    onClick={() => setUseSd(v => !v)}
                    className={`w-10 h-6 rounded-full transition-all relative ${useSd ? 'bg-orange-500' : 'bg-zinc-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 rounded-full bg-white transition-all ${useSd ? 'left-5' : 'left-1'}`} />
                  </button>
                </div>
                {useSd && (
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <p className="text-zinc-400 text-xs">Denoising Steps</p>
                      <span className="font-mono text-xs text-orange-400">{sdSteps}</span>
                    </div>
                    <input
                      type="range" min="10" max="50" step="5" value={sdSteps}
                      onChange={e => setSdSteps(Number(e.target.value))}
                      className="w-full accent-orange-500"
                    />
                    <div className="flex justify-between text-[9px] text-zinc-600 mt-0.5">
                      <span>10 (fast)</span><span>50 (quality)</span>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Generate button */}
          <button
            id="generate-tryon-btn"
            onClick={handleGenerate}
            disabled={!personImage || !garmentImage || processing}
            className={`w-full py-4 rounded-xl font-bold text-sm flex items-center justify-center gap-2 transition-all ${
              personImage && garmentImage && !processing
                ? 'bg-gradient-to-r from-orange-500 to-pink-600 text-white hover:opacity-90 active:scale-[0.98] shadow-[0_0_24px_rgba(249,115,22,0.4)]'
                : 'bg-zinc-800 text-zinc-500 cursor-not-allowed'
            }`}
          >
            {processing ? <><Loader2 className="w-4 h-4 animate-spin" /> Generating Try-On...</> :
             hasResult ? <><RefreshCw className="w-4 h-4" /> Regenerate</> :
             <><Zap className="w-4 h-4" /> Generate Try-On</>}
          </button>

          {backendStatus === 'offline' && (
            <div className="flex items-start gap-2 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30">
              <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-amber-400 text-xs font-medium">Flask backend offline</p>
                <p className="text-amber-400/70 text-[10px] mt-0.5">Run: <code className="bg-amber-500/20 px-1 rounded">cd backend && python app.py</code></p>
              </div>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 p-3 rounded-xl bg-red-500/10 border border-red-500/30">
              <AlertTriangle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
              <p className="text-red-400 text-xs">{error}</p>
            </div>
          )}
        </div>

        {/* ── Middle: Pipeline Visualizer ── */}
        <div className="space-y-4">
          <h2 className="font-mono text-[10px] uppercase tracking-widest text-zinc-500">Pipeline Steps</h2>
          <PipelineVisualizer steps={pipelineSteps} currentStep={currentStep} isProcessing={processing} />
        </div>

        {/* ── Right: Result ── */}
        <div className="space-y-4">
          <h2 className="font-mono text-[10px] uppercase tracking-widest text-zinc-500">Result</h2>

          {hasResult ? (
            <div className="space-y-4">
              <div className="relative rounded-2xl overflow-hidden border border-white/10 bg-zinc-900 aspect-[3/4]">
                <img src={result.final_image} alt="Virtual Try-On Result" className="w-full h-full object-contain" />
                <div className="absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-transparent pointer-events-none" />
                <div className="absolute top-3 right-3 bg-emerald-500 text-white text-[9px] font-mono uppercase tracking-widest px-2 py-1 rounded-full flex items-center gap-1">
                  <CheckCircle className="w-2.5 h-2.5" /> Done
                </div>
              </div>

              <button
                onClick={() => downloadImage(result.final_image, 'tryon_result.jpg')}
                className="w-full py-3 rounded-xl border border-white/20 bg-white/5 text-white text-sm flex items-center justify-center gap-2 hover:bg-white/10 transition-all"
              >
                <Download className="w-4 h-4" /> Download Result
              </button>

              {result?.metrics && (
                <div className="rounded-xl bg-zinc-900/60 border border-white/10 p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Info className="w-3.5 h-3.5 text-zinc-500" />
                    <span className="font-mono text-[9px] uppercase tracking-widest text-zinc-500">Evaluation Metrics</span>
                  </div>
                  <div className="flex gap-2 flex-wrap">
                    <MetricBadge label="SSIM" value={result.metrics.ssim} higherBetter tooltip="Structural Similarity Index (1=identical)" />
                    <MetricBadge label="LPIPS" value={result.metrics.lpips} higherBetter={false} tooltip="Learned Perceptual Similarity (0=identical)" />
                    <MetricBadge label="FID~" value={result.metrics.fid_approx} higherBetter={false} tooltip="Approximate Fréchet Distance (lower=better)" />
                    <MetricBadge label="Quality" value={result.metrics.quality_score} unit="/100" higherBetter tooltip="Composite quality score" />
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="aspect-[3/4] rounded-2xl border-2 border-dashed border-zinc-800 bg-zinc-900/30 flex flex-col items-center justify-center gap-3 text-center px-6">
              {processing ? (
                <>
                  <div className="w-16 h-16 rounded-2xl bg-orange-500/10 border border-orange-500/20 flex items-center justify-center">
                    <Loader2 className="w-7 h-7 text-orange-400 animate-spin" />
                  </div>
                  <div>
                    <p className="text-white text-sm font-medium">Generating your look...</p>
                    <p className="text-zinc-500 text-xs mt-1">
                      {useSd ? 'Using Stable Diffusion (~30-120s)' : 'Using OpenCV inpainting (~5-15s)'}
                    </p>
                  </div>
                </>
              ) : (
                <>
                  <div className="text-5xl">✨</div>
                  <div>
                    <p className="text-zinc-400 text-sm">Result will appear here</p>
                    <p className="text-zinc-600 text-xs mt-1">
                      {!personImage && !garmentImage ? 'Pick a model + garment below' :
                       !personImage ? 'Select a model' :
                       !garmentImage ? 'Select a garment' :
                       'Hit Generate Try-On'}
                    </p>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}