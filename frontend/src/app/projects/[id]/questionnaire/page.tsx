'use client';

import React, { useState, useCallback } from 'react';
import { useRouter, useParams } from 'next/navigation';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import SegmentedControl from '@/components/ui/SegmentedControl';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import api, { QuestionnaireBrief } from '@/lib/api';

const TONE_OPTIONS = [
  { value: 'technical', label: 'Technical / Formal' },
  { value: 'conversational', label: 'Conversational' },
  { value: 'tutorial', label: 'Tutorial-style' },
  { value: 'custom', label: 'Custom' },
];

const LENGTH_OPTIONS = [
  { value: 'short', label: 'Short (~1000w)' },
  { value: 'medium', label: 'Medium (~2000w)' },
  { value: 'long', label: 'Long (~3500w)' },
];

export default function QuestionnairePage() {
  const router = useRouter();
  const params = useParams();
  const projectId = params.id as string;

  const [tone, setTone] = useState<QuestionnaireBrief['tone']>('conversational');
  const [customTone, setCustomTone] = useState('');
  const [audience, setAudience] = useState('');
  const [exclusions, setExclusions] = useState('');
  const [thesis, setThesis] = useState('');
  const [targetLength, setTargetLength] = useState<QuestionnaireBrief['target_length']>('medium');
  const [titlePreference, setTitlePreference] = useState('');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    // When tone is 'custom', send the user's custom description as the tone value
    const effectiveTone = (tone === 'custom' && customTone) ? customTone : tone;

    const brief: QuestionnaireBrief = {
      tone: effectiveTone as QuestionnaireBrief['tone'],
      audience,
      exclusions,
      thesis,
      target_length: targetLength,
      ...(titlePreference ? { title_preference: titlePreference } : {}),
    };

    const resp = await api.submitQuestionnaire(projectId, brief);

    if (resp.ok) {
      // Start the pipeline, then redirect to processing
      const pipelineResp = await api.startPipeline(projectId);
      if (pipelineResp.ok) {
        router.push(`/projects/${projectId}/processing`);
      } else {
        setError(pipelineResp.error?.message || 'Failed to start processing pipeline.');
        setSubmitting(false);
      }
    } else {
      setError(resp.error?.message || 'Failed to submit questionnaire.');
      setSubmitting(false);
    }
  }, [tone, customTone, audience, exclusions, thesis, targetLength, titlePreference, projectId, router]);

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10">
        <Navbar />

        <main className="max-w-2xl mx-auto px-4 sm:px-6 pt-16 sm:pt-20 pb-16">
          <ErrorBoundary>
            {/* Heading */}
            <div className="text-center mb-8 sm:mb-10">
              <h1 className="font-heading text-2xl sm:text-3xl md:text-4xl text-white mb-3">
                Tell us about your post
              </h1>
              <p className="text-white/60 text-sm sm:text-base max-w-md mx-auto">
                Shape the output by telling us your audience, tone, and focus areas.
              </p>
            </div>

            {/* Form */}
            <form onSubmit={handleSubmit} className="space-y-6 sm:space-y-8">
              {/* Card container */}
              <div
                className="rounded-[18px] p-5 sm:p-8 space-y-6 sm:space-y-7"
                style={{
                  background: 'rgba(255,255,255,0.035)',
                  border: '1px solid rgba(255,255,255,0.07)',
                }}
              >
                {/* Tone */}
                <SegmentedControl
                  label="Tone"
                  options={TONE_OPTIONS}
                  value={tone}
                  onChange={(v) => setTone(v as QuestionnaireBrief['tone'])}
                />

                {/* Custom tone input (conditional) */}
                {tone === 'custom' && (
                  <div>
                    <label htmlFor="custom-tone" className="block text-sm font-medium text-white/70 mb-2">
                      Describe your tone
                    </label>
                    <input
                      id="custom-tone"
                      type="text"
                      value={customTone}
                      onChange={(e) => setCustomTone(e.target.value)}
                      placeholder="e.g., Witty and irreverent, like a dev blog"
                      className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-white placeholder:text-white/30 text-sm focus:outline-none focus:border-accent/50 focus:ring-1 focus:ring-accent/30 focus-visible:ring-2 focus-visible:ring-accent transition-all"
                      aria-label="Custom tone description"
                    />
                  </div>
                )}

                {/* Audience */}
                <div>
                  <label htmlFor="audience" className="block text-sm font-medium text-white/70 mb-2">
                    Target Audience
                  </label>
                  <input
                    id="audience"
                    type="text"
                    value={audience}
                    onChange={(e) => setAudience(e.target.value)}
                    placeholder="e.g., Senior backend engineers"
                    className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-white placeholder:text-white/30 text-sm focus:outline-none focus:border-accent/50 focus:ring-1 focus:ring-accent/30 focus-visible:ring-2 focus-visible:ring-accent transition-all"
                    aria-label="Target audience"
                  />
                </div>

                {/* Exclusions */}
                <div>
                  <label htmlFor="exclusions" className="block text-sm font-medium text-white/70 mb-2">
                    Exclusions
                  </label>
                  <textarea
                    id="exclusions"
                    value={exclusions}
                    onChange={(e) => setExclusions(e.target.value)}
                    placeholder="Topics or sections to exclude"
                    rows={3}
                    className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-white placeholder:text-white/30 text-sm focus:outline-none focus:border-accent/50 focus:ring-1 focus:ring-accent/30 focus-visible:ring-2 focus-visible:ring-accent transition-all resize-none"
                    aria-label="Topics or sections to exclude"
                  />
                </div>

                {/* Thesis */}
                <div>
                  <label htmlFor="thesis" className="block text-sm font-medium text-white/70 mb-2">
                    Main Thesis or Angle
                  </label>
                  <textarea
                    id="thesis"
                    value={thesis}
                    onChange={(e) => setThesis(e.target.value)}
                    placeholder="Main angle or thesis to emphasize"
                    rows={3}
                    className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-white placeholder:text-white/30 text-sm focus:outline-none focus:border-accent/50 focus:ring-1 focus:ring-accent/30 focus-visible:ring-2 focus-visible:ring-accent transition-all resize-none"
                    aria-label="Main thesis or angle to emphasize"
                  />
                </div>

                {/* Target Length */}
                <SegmentedControl
                  label="Target Length"
                  options={LENGTH_OPTIONS}
                  value={targetLength}
                  onChange={(v) => setTargetLength(v as QuestionnaireBrief['target_length'])}
                />

                {/* Title Preference */}
                <div>
                  <label htmlFor="title-preference" className="block text-sm font-medium text-white/70 mb-2">
                    Title Preference <span className="text-white/40">(optional)</span>
                  </label>
                  <input
                    id="title-preference"
                    type="text"
                    value={titlePreference}
                    onChange={(e) => setTitlePreference(e.target.value)}
                    placeholder="Suggest a title, or leave blank for AI-generated"
                    className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-white placeholder:text-white/30 text-sm focus:outline-none focus:border-accent/50 focus:ring-1 focus:ring-accent/30 focus-visible:ring-2 focus-visible:ring-accent transition-all"
                    aria-label="Title preference"
                  />
                </div>
              </div>

              {/* Error */}
              {error && (
                <div className="p-3 rounded-xl bg-traffic-red/10 border border-traffic-red/20" role="alert">
                  <p className="text-sm text-traffic-red">{error}</p>
                </div>
              )}

              {/* Submit button */}
              <div className="text-center">
                <button
                  type="submit"
                  disabled={submitting}
                  className={`
                    inline-flex items-center gap-2
                    font-body font-semibold text-white
                    bg-gradient-to-br from-accent-light to-accent-dark
                    px-6 sm:px-8 py-3.5 sm:py-4 rounded-full text-sm sm:text-base
                    shadow-[0_10px_26px_rgba(61,125,255,0.38),inset_0_1px_0_rgba(255,255,255,0.25)]
                    border border-white/15
                    transition-all duration-300 ease-out
                    hover:translate-y-[-1px]
                    hover:shadow-[0_14px_32px_rgba(61,125,255,0.5),inset_0_1px_0_rgba(255,255,255,0.3)]
                    disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0
                    focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
                  `}
                  aria-label="Start processing your document"
                >
                  {submitting && (
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  )}
                  {submitting ? 'Starting...' : 'Start Processing'}
                </button>
              </div>
            </form>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
