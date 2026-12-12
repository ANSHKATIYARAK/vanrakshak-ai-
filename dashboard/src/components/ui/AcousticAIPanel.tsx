'use client';

import React, { useEffect, useRef, useState } from 'react';
import { Play, Loader2 } from 'lucide-react';

export interface AcousticResult {
  probability: number;
  is_logging: boolean;
  label: string;
  threshold: number;
  source: string;
  ground_truth?: string;
  alert_id?: number | null;
  duration_s?: number;
}

interface Clip {
  file: string;
  category: string;
  is_logging: boolean;
}

interface Props {
  backendUrl: (path: string) => string;
  micActive: boolean;
  liveResult: AcousticResult | null;
}

const pretty = (s: string) => s.replace(/_/g, ' ');

function ResultBar({ r }: { r: AcousticResult }) {
  const pct = Math.round(r.probability * 100);
  const thr = Math.round(r.threshold * 100);
  return (
    <div className="space-y-2">
      <div className="flex justify-between items-baseline">
        <span className={`text-sm font-black uppercase tracking-wide ${r.is_logging ? 'text-red-400' : 'text-emerald-400'}`}>
          {r.label}
        </span>
        <span className="font-mono text-white text-lg font-bold">{pct}%</span>
      </div>
      <div className="relative w-full h-2 bg-white/5 rounded-full">
        <div
          className={`h-full rounded-full transition-all duration-300 ${r.is_logging ? 'bg-red-500' : 'bg-emerald-500'}`}
          style={{ width: `${pct}%` }}
        />
        <div className="absolute -top-1 -bottom-1 border-l-2 border-dashed border-white/50" style={{ left: `${thr}%` }} />
      </div>
      <div className="flex justify-between text-[10px] text-white/40 uppercase tracking-wider">
        <span>Model probability of chainsaw / saw</span>
        <span>alert threshold {thr}%</span>
      </div>
      {r.ground_truth && (
        <div className="text-[11px] text-white/60">
          Recording is actually: <span className="font-bold text-white">{pretty(r.ground_truth)}</span>
          {' · '}
          {(['chainsaw', 'hand_saw'].includes(r.ground_truth)) === r.is_logging
            ? <span className="text-emerald-400 font-bold">correct</span>
            : <span className="text-amber-400 font-bold">model error</span>}
        </div>
      )}
      {r.alert_id ? <div className="text-[11px] text-red-300">Alert #{r.alert_id} raised for VR-X-001</div> : null}
    </div>
  );
}

export default function AcousticAIPanel({ backendUrl, micActive, liveResult }: Props) {
  const [card, setCard] = useState<any>(null);
  const [clips, setClips] = useState<Clip[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [clipResult, setClipResult] = useState<AcousticResult | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    fetch(backendUrl('/acoustic/model-card')).then(r => r.json()).then(setCard).catch(() => setCard(null));
    fetch(backendUrl('/acoustic/demo-clips')).then(r => r.json()).then(setClips).catch(() => setClips([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runClip = async (clip: Clip) => {
    setBusy(clip.file);
    setClipResult(null);
    try {
      audioRef.current?.pause();
      const audio = new Audio(backendUrl(`/acoustic/demo-clips/${clip.file}`));
      audioRef.current = audio;
      audio.play().catch(() => {});
      const res = await fetch(backendUrl(`/acoustic/demo-clips/${clip.file}/classify`), { method: 'POST' });
      setClipResult(await res.json());
    } finally {
      setBusy(null);
    }
  };

  const m = card?.metrics;

  return (
    <div className="flex flex-col gap-6">
      {/* Live microphone result */}
      <div className="bg-[#0A0E12] border border-white/10 rounded-lg p-5 flex flex-col gap-4 shadow-xl">
        <h2 className="text-sm font-bold uppercase tracking-widest text-cyan-400 border-b border-white/5 pb-2">
          AI Logging-Sound Detector · Live mic
        </h2>
        {!micActive && <p className="text-[11px] text-white/40">Enable the laptop microphone. Every 2.5 s the last 5 s of audio is sent to the trained model.</p>}
        {micActive && !liveResult && (
          <p className="text-[11px] text-white/50 flex items-center gap-2"><Loader2 size={12} className="animate-spin" /> Listening… first result after 5 s</p>
        )}
        {micActive && liveResult && <ResultBar r={liveResult} />}
      </div>

      {/* Held-out recordings */}
      <div className="bg-[#0A0E12] border border-white/10 rounded-lg p-5 flex flex-col gap-3 shadow-xl">
        <h2 className="text-sm font-bold uppercase tracking-widest text-cyan-400 border-b border-white/5 pb-2">
          Test with real recordings
        </h2>
        <p className="text-[10px] text-white/40 leading-relaxed">
          Real field recordings from ESC-50 (fold 5) that the deployed model was not trained on. Click to play and classify.
        </p>
        <div className="grid grid-cols-2 gap-2 text-[10px]">
          {clips.map(c => (
            <button
              key={c.file}
              disabled={!!busy}
              onClick={() => runClip(c)}
              className={`flex items-center gap-1.5 border font-bold p-2 rounded cursor-pointer disabled:opacity-40 uppercase text-left ${
                c.is_logging ? 'border-red-500/30 text-red-300 hover:bg-red-500/10' : 'border-white/10 text-white/80 hover:bg-white/5'
              }`}
            >
              {busy === c.file ? <Loader2 size={11} className="animate-spin shrink-0" /> : <Play size={11} className="shrink-0" />}
              {pretty(c.category)} <span className="text-white/30 font-mono normal-case">#{c.file.split('-')[1]}</span>
            </button>
          ))}
        </div>
        {clipResult && <div className="pt-2 border-t border-white/5"><ResultBar r={clipResult} /></div>}
      </div>

      {/* Model card */}
      {m && (
        <div className="bg-[#0A0E12] border border-white/10 rounded-lg p-5 flex flex-col gap-3 shadow-xl">
          <h2 className="text-sm font-bold uppercase tracking-widest text-cyan-400 border-b border-white/5 pb-2">
            Model validation
          </h2>
          <div className="grid grid-cols-3 gap-2 text-center">
            {[
              ['F1', m.f1.toFixed(2)],
              ['Precision', `${Math.round(m.precision * 100)}%`],
              ['Recall', `${Math.round(m.recall * 100)}%`],
              ['False alarms', `${(m.false_positive_rate * 100).toFixed(1)}%`],
              ['Recall +rain/wind 10 dB', `${Math.round(m.recall_with_forest_noise['10dB'] * 100)}%`],
              ['Recall +rain/wind 0 dB', `${Math.round(m.recall_with_forest_noise['0dB'] * 100)}%`],
            ].map(([k, v]) => (
              <div key={k} className="bg-[#11161C] rounded p-2">
                <div className="text-white font-mono font-bold text-sm">{v}</div>
                <div className="text-[9px] text-white/40 uppercase tracking-wider mt-0.5">{k}</div>
              </div>
            ))}
          </div>
          <p className="text-[10px] text-white/40 leading-relaxed">
            {card.dataset.name}: {m.n_positive} chainsaw/saw clips vs {m.n_negative} clips of 48 other sounds
            (rain, wind, birds, insects, engines, helicopters…). Official 5-fold cross-validation.
            Most frequent false alarm: {Object.keys(m.false_positives_by_class)[0] ? pretty(Object.keys(m.false_positives_by_class)[0]) : 'none'}.
            Generated by ml/train_esc50.py.
          </p>
        </div>
      )}
    </div>
  );
}
