'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useRouter, useParams } from 'next/navigation';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import StageTimeline, { TimelineStage } from '@/components/ui/StageTimeline';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import api, { PipelineStage } from '@/lib/api';

const PIPELINE_STAGES: TimelineStage[] = [
  { id: 'ingest', name: 'Document Ingestion', status: 'pending', description: 'Parsing and extracting content from your source material' },
  { id: 'structure', name: 'Structure Analysis', status: 'pending', description: 'Identifying key sections, headings, and logical flow' },
  { id: 'concepts', name: 'Concept Extraction', status: 'pending', description: 'Building a concept graph from your content' },
  { id: 'outline', name: 'Outline Generation', status: 'pending', description: 'Creating a structured outline for the blog post' },
  { id: 'draft', name: 'Draft Writing', status: 'pending', description: 'Generating the full draft based on your brief' },
  { id: 'diagrams', name: 'Diagram Generation', status: 'pending', description: 'Creating visual diagrams from technical concepts' },
  { id: 'review', name: 'Quality Review', status: 'pending', description: 'Checking for accuracy, flow, and completeness' },
  { id: 'gaps', name: 'Gap Detection', status: 'pending', description: 'Identifying missing information or weak arguments' },
  { id: 'polish', name: 'Final Polish', status: 'pending', description: 'Refining tone, transitions, and formatting' },
];

const POLL_INTERVAL_MS = 3000;
const REDIRECT_DELAY_MS = 2000;

export default function ProcessingPage() {
  const router = useRouter();
  const params = useParams();
  const projectId = params.id as string;

  const [stages, setStages] = useState<TimelineStage[]>(PIPELINE_STAGES);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [pipelineStatus, setPipelineStatus] = useState<'running' | 'complete' | 'failed'>('running');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const pollingRef = useRef(false);
  const eventSourceRef = useRef<EventSource | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Merge server stage data into our local stages
  const mergeStages = useCallback((serverStages: PipelineStage[]) => {
    setStages((prev) =>
      prev.map((local) => {
        const server = serverStages.find((s) => s.id === local.id);
        if (server) {
          return {
            ...local,
            status: server.status,
            description: server.description || local.description,
          };
        }
        return local;
      })
    );
  }, []);

  // Fallback polling
  const startPolling = useCallback(() => {
    if (pollingRef.current) return;
    pollingRef.current = true;

    const poll = async () => {
      if (!pollingRef.current) return;

      const resp = await api.getPipelineStatus(projectId);
      if (resp.ok && resp.data) {
        const data = resp.data;

        if (data.stages) {
          mergeStages(data.stages);
        }

        if (data.elapsed_seconds !== undefined) {
          setElapsedSeconds(data.elapsed_seconds);
        }

        if (data.status === 'complete') {
          setPipelineStatus('complete');
          pollingRef.current = false;
          return;
        }

        if (data.status === 'failed') {
          setPipelineStatus('failed');
          setErrorMessage('Pipeline failed. Please try again.');
          pollingRef.current = false;
          return;
        }
      }

      if (pollingRef.current) {
        setTimeout(poll, POLL_INTERVAL_MS);
      }
    };

    poll();
  }, [projectId, mergeStages]);

  // Try SSE first, fall back to polling
  useEffect(() => {
    let sseConnected = false;

    try {
      const es = api.subscribeToPipelineEvents(projectId, {
        onStageUpdate: (stage) => {
          sseConnected = true;
          setStages((prev) =>
            prev.map((s) =>
              s.id === stage.id
                ? { ...s, status: stage.status, description: stage.description || s.description }
                : s
            )
          );
        },
        onComplete: () => {
          setPipelineStatus('complete');
        },
        onError: (errMsg) => {
          if (!sseConnected) {
            // SSE never connected; fall back to polling
            es.close();
            startPolling();
          } else {
            setErrorMessage(errMsg);
            setPipelineStatus('failed');
          }
        },
        onElapsedTime: (seconds) => {
          setElapsedSeconds(seconds);
        },
      });

      eventSourceRef.current = es;

      // Timeout: if no SSE data in 5s, fall back to polling
      const sseTimeout = setTimeout(() => {
        if (!sseConnected) {
          es.close();
          startPolling();
        }
      }, 5000);

      return () => {
        clearTimeout(sseTimeout);
        es.close();
        pollingRef.current = false;
      };
    } catch {
      // SSE not supported; use polling
      startPolling();
      return () => {
        pollingRef.current = false;
      };
    }
  }, [projectId, startPolling]);

  // Local elapsed timer
  useEffect(() => {
    if (pipelineStatus === 'running') {
      timerRef.current = setInterval(() => {
        setElapsedSeconds((prev) => prev + 1);
      }, 1000);
    }

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, [pipelineStatus]);

  // Auto-redirect on complete
  useEffect(() => {
    if (pipelineStatus === 'complete') {
      const timeout = setTimeout(() => {
        router.push(`/projects/${projectId}/review`);
      }, REDIRECT_DELAY_MS);
      return () => clearTimeout(timeout);
    }
  }, [pipelineStatus, projectId, router]);

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const completedCount = stages.filter((s) => s.status === 'complete').length;
  const progressPercent = Math.round((completedCount / stages.length) * 100);

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10">
        <Navbar />

        <main className="max-w-lg mx-auto px-4 sm:px-6 pt-16 sm:pt-20 pb-16">
          <ErrorBoundary>
            {/* Heading */}
            <div className="text-center mb-8 sm:mb-10">
              <h1 className="font-heading text-2xl sm:text-3xl text-white mb-2">
                {pipelineStatus === 'complete'
                  ? 'Processing Complete'
                  : pipelineStatus === 'failed'
                  ? 'Processing Failed'
                  : 'Processing your content'}
              </h1>
              <p className="text-white/50 text-sm">
                {pipelineStatus === 'complete'
                  ? 'Redirecting to review...'
                  : pipelineStatus === 'failed'
                  ? errorMessage || 'An error occurred during processing.'
                  : `Elapsed: ${formatTime(elapsedSeconds)}`}
              </p>
            </div>

            {/* Progress bar */}
            <div className="mb-6 sm:mb-8" role="progressbar" aria-valuenow={progressPercent} aria-valuemin={0} aria-valuemax={100} aria-label="Pipeline progress">
              <div className="flex items-center justify-between text-xs text-white/40 mb-2">
                <span>{completedCount} of {stages.length} stages</span>
                <span>{progressPercent}%</span>
              </div>
              <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    pipelineStatus === 'failed'
                      ? 'bg-traffic-red'
                      : pipelineStatus === 'complete'
                      ? 'bg-traffic-green'
                      : 'bg-gradient-to-r from-accent to-accent-light'
                  }`}
                  style={{
                    width: `${progressPercent}%`,
                    transitionTimingFunction: 'cubic-bezier(0.32,0.72,0,1)',
                  }}
                />
              </div>
            </div>

            {/* Stage timeline card - narrower padding on mobile */}
            <div
              className="rounded-[18px] p-4 sm:p-6"
              style={{
                background: 'rgba(255,255,255,0.035)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              <StageTimeline stages={stages} />
            </div>

            {/* Error retry */}
            {pipelineStatus === 'failed' && (
              <div className="text-center mt-6">
                <button
                  onClick={() => router.push(`/projects/${projectId}/questionnaire`)}
                  className="px-6 py-3 rounded-full text-sm font-medium bg-white/5 border border-white/10 text-white/70 hover:bg-white/10 hover:text-white transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  aria-label="Go back to questionnaire to retry"
                >
                  Go back and retry
                </button>
              </div>
            )}

            {/* Complete check */}
            {pipelineStatus === 'complete' && (
              <div className="text-center mt-6">
                <div className="inline-flex items-center gap-2 text-traffic-green text-sm">
                  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                    <circle cx="8" cy="8" r="8" fill="#28C840" />
                    <path d="M5 8.5L7 10.5L11 6.5" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  All stages complete
                </div>
              </div>
            )}
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
