'use client';

import React from 'react';
import { CheckCircle, Loader2, AlertCircle, ChevronRight } from 'lucide-react';
















const STEP_CONFIG = [
{ key: 'input', label: 'Person Input', icon: '🧍' },
{ key: 'pose_detection', label: 'Pose Detection', icon: '🦾' },
{ key: 'clothing_mask', label: 'Clothing Mask', icon: '🎭' },
{ key: 'skin_inpainting', label: 'Skin Inpainting', icon: '✨' },
{ key: 'garment_alignment', label: 'Garment Applied', icon: '👕' }];


export function PipelineVisualizer({ steps, currentStep, isProcessing }) {
  const [activeIdx, setActiveIdx] = React.useState(null);

  // Auto-show the latest completed step
  React.useEffect(() => {
    const lastDone = steps.reduce((acc, s, i) => s.image ? i : acc, -1);
    if (lastDone >= 0) setActiveIdx(lastDone);
  }, [steps]);

  return (
    <div className="w-full space-y-3">
      {/* Step progress bar */}
      <div className="flex items-center gap-1">
        {steps.map((step, i) =>
        <React.Fragment key={step.key || i}>
            <button
            onClick={() => step.image && setActiveIdx(i)}
            className={`flex flex-col items-center group transition-all ${step.image ? 'cursor-pointer' : 'cursor-default'}`}>
            
              <div
              className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold border-2 transition-all ${
              step.status === 'done' ?
              'bg-emerald-500 border-emerald-400 text-white shadow-[0_0_12px_rgba(16,185,129,0.5)]' :
              step.status === 'active' || isProcessing && currentStep === i ?
              'bg-orange-500 border-orange-400 text-white shadow-[0_0_12px_rgba(249,115,22,0.5)] animate-pulse' :
              step.status === 'warning' ?
              'bg-yellow-500 border-yellow-400 text-white' :
              step.status === 'error' ?
              'bg-red-500 border-red-400 text-white' :
              'bg-zinc-800 border-zinc-700 text-zinc-500'} ${
              activeIdx === i ? 'scale-110 ring-2 ring-white/30' : ''}`}>
              
                {step.status === 'done' ?
              <CheckCircle className="w-4 h-4" /> :
              step.status === 'active' || isProcessing && currentStep === i ?
              <Loader2 className="w-4 h-4 animate-spin" /> :
              step.status === 'warning' ?
              <AlertCircle className="w-4 h-4" /> :

              <span className="text-xs">{i + 1}</span>
              }
              </div>
              <span
              className={`mt-1 font-mono text-[8px] uppercase tracking-wider text-center leading-tight w-14 ${
              step.status === 'done' ?
              'text-emerald-400' :
              step.status === 'active' ?
              'text-orange-400' :
              'text-zinc-600'}`
              }>
              
                {step.label}
              </span>
            </button>
            {i < steps.length - 1 &&
          <div
            className={`flex-1 h-[2px] mt-[-16px] rounded transition-all ${
            step.status === 'done' ? 'bg-emerald-500/60' : 'bg-zinc-700'}`
            } />

          }
          </React.Fragment>
        )}
      </div>

      {/* Step image carousel */}
      {activeIdx !== null && steps[activeIdx]?.image &&
      <div className="relative rounded-xl overflow-hidden border border-white/10 bg-zinc-900/60">
          {/* Tab bar */}
          <div className="flex overflow-x-auto no-scrollbar border-b border-white/10">
            {steps.map((s, i) =>
          s.image ?
          <button
            key={i}
            onClick={() => setActiveIdx(i)}
            className={`px-3 py-2 font-mono text-[9px] uppercase tracking-widest whitespace-nowrap transition-colors flex items-center gap-1.5 ${
            activeIdx === i ?
            'border-b-2 border-orange-500 text-orange-400 bg-orange-500/5' :
            'text-zinc-500 hover:text-white hover:bg-white/5'}`
            }>
            
                  {STEP_CONFIG[i]?.icon} {s.label}
                </button> :
          null
          )}
          </div>

          {/* Main image */}
          <div className="relative aspect-[3/4] max-h-80 bg-zinc-950">
            <img
            src={steps[activeIdx].image}
            alt={steps[activeIdx].label}
            className="w-full h-full object-contain" />
          
            {/* Step info overlay */}
            <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent px-3 py-2">
              <p className="font-mono text-[8px] uppercase tracking-widest text-zinc-400">
                Step {activeIdx + 1}: {steps[activeIdx].label}
              </p>
              {steps[activeIdx].detail &&
            <p className="font-mono text-[9px] text-zinc-300 mt-0.5">{steps[activeIdx].detail}</p>
            }
            </div>
          </div>

          {/* Navigation arrows */}
          <div className="absolute top-1/2 -translate-y-1/2 w-full flex justify-between px-2 pointer-events-none">
            {activeIdx > 0 && steps[activeIdx - 1]?.image &&
          <button
            onClick={() => setActiveIdx(activeIdx - 1)}
            className="pointer-events-auto w-7 h-7 rounded-full bg-black/60 flex items-center justify-center text-white hover:bg-black/80 transition-all rotate-180">
            
                <ChevronRight className="w-4 h-4" />
              </button>
          }
            <div className="flex-1" />
            {activeIdx < steps.length - 1 && steps[activeIdx + 1]?.image &&
          <button
            onClick={() => setActiveIdx(activeIdx + 1)}
            className="pointer-events-auto w-7 h-7 rounded-full bg-black/60 flex items-center justify-center text-white hover:bg-black/80 transition-all">
            
                <ChevronRight className="w-4 h-4" />
              </button>
          }
          </div>
        </div>
      }

      {/* Processing state when no image yet */}
      {isProcessing && activeIdx === null &&
      <div className="flex items-center justify-center gap-3 p-4 rounded-xl bg-zinc-900/60 border border-white/5">
          <Loader2 className="w-4 h-4 text-orange-400 animate-spin" />
          <span className="font-mono text-[9px] uppercase tracking-widest text-zinc-400">
            Pipeline Processing...
          </span>
        </div>
      }
    </div>);

}