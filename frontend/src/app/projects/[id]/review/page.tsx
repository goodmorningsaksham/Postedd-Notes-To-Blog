'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { useRouter, useParams } from 'next/navigation';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import MarkdownRenderer from '@/components/ui/MarkdownRenderer';
import ReviewFlagComponent, { ReviewFlagData } from '@/components/ui/ReviewFlag';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import { SkeletonArticle, SkeletonSidebar } from '@/components/ui/Skeleton';
import api, { PipelineResult } from '@/lib/api';

function RegenerateModal({
  open,
  onClose,
  onSubmit,
  submitting,
}: {
  open: boolean;
  onClose: () => void;
  onSubmit: (instructions: string, fromStage: string) => void;
  submitting: boolean;
}) {
  const [instructions, setInstructions] = useState('');
  const [fromStage, setFromStage] = useState<'drafting' | 'intake'>('drafting');

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      role="dialog"
      aria-modal="true"
      aria-label="Regenerate draft"
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Modal */}
      <div
        className="relative w-full max-w-lg mx-4 rounded-2xl p-6 sm:p-8"
        style={{
          background: 'rgba(18,19,22,0.97)',
          border: '1px solid rgba(255,255,255,0.1)',
        }}
      >
        <h2 className="text-lg font-heading text-white mb-4">Regenerate Draft</h2>

        {/* Instructions */}
        <label className="block mb-4">
          <span className="text-sm text-white/60 mb-1.5 block">
            Refinement instructions (optional)
          </span>
          <textarea
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder="e.g. Make the tone more formal, expand the introduction, add more technical detail..."
            rows={4}
            className="w-full rounded-xl px-4 py-3 text-sm text-white/90 bg-white/5 border border-white/10 placeholder:text-white/30 focus:outline-none focus:ring-2 focus:ring-accent/50 resize-none"
            aria-label="Refinement instructions"
          />
        </label>

        {/* From stage choice */}
        <fieldset className="mb-6">
          <legend className="text-sm text-white/60 mb-2">What to regenerate</legend>
          <div className="space-y-2">
            <label className="flex items-center gap-3 cursor-pointer group">
              <input
                type="radio"
                name="from_stage"
                value="drafting"
                checked={fromStage === 'drafting'}
                onChange={() => setFromStage('drafting')}
                className="w-4 h-4 accent-accent"
                aria-label="Just the draft"
              />
              <div>
                <span className="text-sm text-white/80 group-hover:text-white transition-colors">
                  Just the draft
                </span>
                <p className="text-xs text-white/40">
                  Re-draft using existing analysis (faster)
                </p>
              </div>
            </label>
            <label className="flex items-center gap-3 cursor-pointer group">
              <input
                type="radio"
                name="from_stage"
                value="intake"
                checked={fromStage === 'intake'}
                onChange={() => setFromStage('intake')}
                className="w-4 h-4 accent-accent"
                aria-label="Everything from scratch"
              />
              <div>
                <span className="text-sm text-white/80 group-hover:text-white transition-colors">
                  Everything from scratch
                </span>
                <p className="text-xs text-white/40">
                  Re-analyze source and regenerate all stages
                </p>
              </div>
            </label>
          </div>
        </fieldset>

        {/* Actions */}
        <div className="flex items-center justify-end gap-3">
          <button
            onClick={onClose}
            disabled={submitting}
            className="px-4 py-2 rounded-full text-xs font-medium bg-white/5 border border-white/10 text-white/60 hover:bg-white/10 hover:text-white/80 transition-all disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            aria-label="Cancel regeneration"
          >
            Cancel
          </button>
          <button
            onClick={() => onSubmit(instructions, fromStage)}
            disabled={submitting}
            className="
              inline-flex items-center gap-2
              font-body font-semibold text-white text-xs
              bg-gradient-to-br from-accent-light to-accent-dark
              px-5 py-2 rounded-full
              shadow-[0_6px_16px_rgba(61,125,255,0.3),inset_0_1px_0_rgba(255,255,255,0.2)]
              border border-white/15
              transition-all duration-300 ease-out
              hover:translate-y-[-1px]
              disabled:opacity-50 disabled:cursor-not-allowed
              focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
            "
            aria-label="Start regeneration"
          >
            {submitting && (
              <div className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            )}
            {submitting ? 'Starting...' : 'Regenerate'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ReviewPage() {
  const router = useRouter();
  const params = useParams();
  const projectId = params.id as string;

  const [result, setResult] = useState<PipelineResult | null>(null);
  const [flags, setFlags] = useState<ReviewFlagData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [publishing, setPublishing] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [showRegenerateModal, setShowRegenerateModal] = useState(false);

  useEffect(() => {
    async function loadResult() {
      setLoading(true);
      const resp = await api.getPipelineResult(projectId);
      if (resp.ok && resp.data) {
        setResult(resp.data);
        setFlags(
          (resp.data.review_flags || []).map((f) => ({
            ...f,
            status: f.status || 'pending',
          }))
        );
      } else {
        setError(resp.error?.message || 'Failed to load results.');
      }
      setLoading(false);
    }

    loadResult();
  }, [projectId]);

  const handleFlagAction = useCallback(async (flagId: string, action: 'accepted' | 'dismissed' | 'flagged') => {
    setFlags((prev) =>
      prev.map((f) => (f.id === flagId ? { ...f, status: action } : f))
    );
    await api.updateReviewFlag(projectId, flagId, action);
  }, [projectId]);

  const handlePublish = useCallback(async () => {
    setPublishing(true);
    const resp = await api.publishProject(projectId);
    if (resp.ok) {
      router.push(`/projects/${projectId}/published`);
    } else {
      setError(resp.error?.message || 'Publish failed.');
      setPublishing(false);
    }
  }, [projectId, router]);

  const handleRegenerate = useCallback(() => {
    setShowRegenerateModal(true);
  }, []);

  const handleRegenerateSubmit = useCallback(async (instructions: string, fromStage: string) => {
    setRegenerating(true);
    const resp = await api.regenerateDraft(projectId, instructions || undefined, fromStage);
    if (resp.ok) {
      setShowRegenerateModal(false);
      router.push(`/projects/${projectId}/processing`);
    } else {
      setError(resp.error?.message || 'Regeneration failed.');
      setRegenerating(false);
    }
  }, [projectId, router]);

  if (loading) {
    return (
      <div className="min-h-screen bg-base-950 relative">
        <AuroraBackground />
        <div className="relative z-10">
          <Navbar />
          <div className="max-w-7xl mx-auto px-4 sm:px-8 pt-24 pb-16 flex flex-col lg:flex-row gap-6">
            <div className="flex-1 min-w-0">
              <SkeletonArticle />
            </div>
            <aside className="w-full lg:w-72 shrink-0">
              <SkeletonSidebar />
            </aside>
          </div>
        </div>
      </div>
    );
  }

  if (error && !result) {
    return (
      <div className="min-h-screen bg-base-950 relative">
        <AuroraBackground />
        <div className="relative z-10">
          <Navbar />
          <div className="max-w-lg mx-auto px-4 sm:px-6 pt-32 text-center">
            <p className="text-traffic-red mb-4">{error}</p>
            <button
              onClick={() => router.back()}
              className="px-6 py-3 rounded-full text-sm font-medium bg-white/5 border border-white/10 text-white/70 hover:bg-white/10 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              aria-label="Go back"
            >
              Go back
            </button>
          </div>
        </div>
      </div>
    );
  }

  const pendingFlags = flags.filter((f) => f.status === 'pending');

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10">
        <Navbar />

        {/* Top action bar - responsive */}
        <div
          className="sticky top-[88px] z-10 mx-4 sm:mx-8 mt-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 px-4 sm:px-6 py-3 rounded-2xl"
          style={{
            background: 'rgba(18,19,22,0.85)',
            backdropFilter: 'blur(12px)',
            border: '1px solid rgba(255,255,255,0.07)',
          }}
        >
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-medium text-white/80">Review Draft</h2>
            {pendingFlags.length > 0 && (
              <span className="px-2 py-0.5 text-xs rounded-full bg-traffic-yellow/20 text-traffic-yellow">
                {pendingFlags.length} flag{pendingFlags.length !== 1 ? 's' : ''}
              </span>
            )}
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={handleRegenerate}
              disabled={regenerating}
              className="px-4 py-2 rounded-full text-xs font-medium bg-white/5 border border-white/10 text-white/60 hover:bg-white/10 hover:text-white/80 transition-all disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              aria-label="Regenerate draft"
            >
              {regenerating ? 'Regenerating...' : 'Re-generate'}
            </button>
            <button
              onClick={handlePublish}
              disabled={publishing}
              className="
                inline-flex items-center gap-2
                font-body font-semibold text-white text-xs
                bg-gradient-to-br from-accent-light to-accent-dark
                px-5 py-2 rounded-full
                shadow-[0_6px_16px_rgba(61,125,255,0.3),inset_0_1px_0_rgba(255,255,255,0.2)]
                border border-white/15
                transition-all duration-300 ease-out
                hover:translate-y-[-1px]
                disabled:opacity-50 disabled:cursor-not-allowed
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
              "
              aria-label="Publish article"
            >
              {publishing && (
                <div className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              )}
              {publishing ? 'Publishing...' : 'Publish'}
            </button>
          </div>
        </div>

        {/* Main layout - sidebar below content on mobile */}
        <div className="max-w-7xl mx-auto px-4 sm:px-8 pt-6 pb-16 flex flex-col lg:flex-row gap-6">
          {/* Content area */}
          <div className="flex-1 min-w-0">
            <ErrorBoundary>
              {/* Review flags */}
              {pendingFlags.length > 0 && (
                <div className="mb-6 sm:mb-8">
                  <h3 className="text-sm font-medium text-white/60 mb-3">Review Flags</h3>
                  {pendingFlags.map((flag) => (
                    <ReviewFlagComponent
                      key={flag.id}
                      flag={flag}
                      onAccept={(id) => handleFlagAction(id, 'accepted')}
                      onDismiss={(id) => handleFlagAction(id, 'dismissed')}
                      onFlagForLater={(id) => handleFlagAction(id, 'flagged')}
                    />
                  ))}
                </div>
              )}

              {/* Draft content */}
              <div
                className="rounded-[18px] p-5 sm:p-8"
                style={{
                  background: 'rgba(255,255,255,0.035)',
                  border: '1px solid rgba(255,255,255,0.07)',
                }}
              >
                {result?.title && (
                  <h1 className="font-heading text-xl sm:text-2xl md:text-3xl text-white mb-6">
                    {result.title}
                  </h1>
                )}
                <MarkdownRenderer content={result?.content || ''} variant="dark" />
              </div>
            </ErrorBoundary>
          </div>

          {/* Sidebar - stacks below content on mobile, side column on desktop */}
          <aside className="w-full lg:w-72 shrink-0">
            <div
              className="lg:sticky lg:top-[160px] rounded-[18px] p-5 space-y-6"
              style={{
                background: 'rgba(255,255,255,0.035)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              {/* Metadata */}
              {result?.metadata && (
                <div>
                  <h4 className="text-xs font-medium text-white/50 uppercase tracking-wider mb-3">Metadata</h4>
                  <div className="space-y-2 text-sm">
                    {result.metadata.word_count && (
                      <div className="flex justify-between">
                        <span className="text-white/50">Words</span>
                        <span className="text-white/80">{result.metadata.word_count.toLocaleString()}</span>
                      </div>
                    )}
                    {result.metadata.reading_time_minutes && (
                      <div className="flex justify-between">
                        <span className="text-white/50">Reading time</span>
                        <span className="text-white/80">{result.metadata.reading_time_minutes} min</span>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Concept Graph */}
              {result?.concept_graph && result.concept_graph.nodes.length > 0 && (
                <div>
                  <h4 className="text-xs font-medium text-white/50 uppercase tracking-wider mb-3">Key Concepts</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {result.concept_graph.nodes.map((node) => (
                      <span
                        key={node}
                        className="px-2 py-0.5 text-xs rounded-full bg-accent/10 text-accent-soft border border-accent/20"
                      >
                        {node}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Gap Detection */}
              {result?.gaps && result.gaps.length > 0 && (
                <div>
                  <h4 className="text-xs font-medium text-white/50 uppercase tracking-wider mb-3">Detected Gaps</h4>
                  <ul className="space-y-1.5">
                    {result.gaps.map((gap, i) => (
                      <li key={i} className="text-xs text-white/60 flex items-start gap-2">
                        <span className="text-traffic-yellow mt-0.5" aria-hidden="true">!</span>
                        {gap}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Tags */}
              {result?.tags && result.tags.length > 0 && (
                <div>
                  <h4 className="text-xs font-medium text-white/50 uppercase tracking-wider mb-3">Tags</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {result.tags.map((tag) => (
                      <span
                        key={tag}
                        className="px-2 py-0.5 text-xs rounded-full bg-white/5 text-white/50 border border-white/10"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Review verdicts summary */}
              <div>
                <h4 className="text-xs font-medium text-white/50 uppercase tracking-wider mb-3">Review Summary</h4>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-white/50">Total flags</span>
                    <span className="text-white/80">{flags.length}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-white/50">Resolved</span>
                    <span className="text-traffic-green">{flags.filter((f) => f.status !== 'pending').length}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-white/50">Pending</span>
                    <span className="text-traffic-yellow">{pendingFlags.length}</span>
                  </div>
                </div>
              </div>
            </div>
          </aside>
        </div>

        {/* Error toast */}
        {error && (
          <div className="fixed bottom-6 right-4 sm:right-6 p-4 rounded-xl bg-traffic-red/10 border border-traffic-red/20 max-w-sm z-50" role="alert">
            <p className="text-sm text-traffic-red">{error}</p>
            <button
              onClick={() => setError(null)}
              className="text-xs text-white/40 mt-1 hover:text-white/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
              aria-label="Dismiss error"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Regenerate modal */}
        <RegenerateModal
          open={showRegenerateModal}
          onClose={() => setShowRegenerateModal(false)}
          onSubmit={handleRegenerateSubmit}
          submitting={regenerating}
        />
      </div>
    </div>
  );
}
