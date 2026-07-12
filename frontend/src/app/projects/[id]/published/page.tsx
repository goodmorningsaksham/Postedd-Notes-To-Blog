'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { useRouter, useParams } from 'next/navigation';
import MarkdownRenderer from '@/components/ui/MarkdownRenderer';
import MermaidDiagram from '@/components/ui/MermaidDiagram';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import { SkeletonArticle } from '@/components/ui/Skeleton';
import api, { PipelineResult } from '@/lib/api';

export default function PublishedPage() {
  const router = useRouter();
  const params = useParams();
  const projectId = params.id as string;

  const [result, setResult] = useState<PipelineResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportCopied, setExportCopied] = useState(false);

  useEffect(() => {
    async function loadResult() {
      setLoading(true);
      const resp = await api.getPipelineResult(projectId);
      if (resp.ok && resp.data) {
        setResult(resp.data);
      } else {
        setError(resp.error?.message || 'Failed to load article.');
      }
      setLoading(false);
    }

    loadResult();
  }, [projectId]);

  const handleExportMarkdown = useCallback(() => {
    if (!result) return;

    const markdown = `# ${result.title}\n\n${result.content}`;
    const blob = new Blob([markdown], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${result.title?.replace(/[^a-zA-Z0-9]/g, '-').toLowerCase() || 'article'}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    setExportCopied(true);
    setTimeout(() => setExportCopied(false), 2000);
  }, [result]);

  if (loading) {
    return (
      <div className="min-h-screen bg-editorial-bg">
        <div className="sticky top-0 z-20 bg-white/80 backdrop-blur-md border-b border-gray-200/60">
          <div className="max-w-[720px] mx-auto px-4 sm:px-6 py-3">
            <div className="h-5 w-32 rounded bg-gray-200 animate-pulse" />
          </div>
        </div>
        <div className="max-w-[720px] mx-auto px-4 sm:px-6 pt-16 pb-24">
          <SkeletonArticle className="[&_*]:bg-gray-200/60" />
        </div>
      </div>
    );
  }

  if (error || !result) {
    return (
      <div className="min-h-screen bg-editorial-bg flex flex-col items-center justify-center px-4">
        <p className="text-red-600 mb-4 text-center">{error || 'Article not found.'}</p>
        <button
          onClick={() => router.back()}
          className="px-6 py-2 rounded-full text-sm font-medium bg-gray-100 text-gray-700 hover:bg-gray-200 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          aria-label="Go back"
        >
          Go back
        </button>
      </div>
    );
  }

  const formattedDate = result.metadata?.created_at
    ? new Date(result.metadata.created_at).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      })
    : new Date().toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      });

  return (
    <div className="min-h-screen bg-editorial-bg">
      <ErrorBoundary>
        {/* Top action bar */}
        <div className="sticky top-0 z-20 bg-white/80 backdrop-blur-md border-b border-gray-200/60">
          <div className="max-w-[720px] mx-auto px-4 sm:px-6 py-3 flex items-center justify-between">
            <button
              onClick={() => router.push('/')}
              className="flex items-center gap-2 text-sm text-editorial-meta hover:text-editorial-headline transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
              aria-label="Back to dashboard"
            >
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <path d="M10 12L6 8L10 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="hidden sm:inline">Back to dashboard</span>
            </button>
            <button
              onClick={handleExportMarkdown}
              className="flex items-center gap-2 px-3 sm:px-4 py-2 rounded-full text-xs font-medium bg-gray-100 text-editorial-body hover:bg-gray-200 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              aria-label="Export as Markdown"
            >
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
                <path d="M7 2V10M7 10L4 7M7 10L10 7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                <path d="M2 11V12H12V11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="hidden sm:inline">{exportCopied ? 'Downloaded!' : 'Export as Markdown'}</span>
              <span className="sm:hidden">{exportCopied ? 'Done!' : 'Export'}</span>
            </button>
          </div>
        </div>

        {/* Article content */}
        <article className="max-w-[720px] mx-auto px-4 sm:px-6 pt-10 sm:pt-16 pb-24">
          {/* Tags */}
          {result.tags && result.tags.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-6">
              {result.tags.map((tag) => (
                <span
                  key={tag}
                  className="px-3 py-1 text-xs font-medium rounded-full"
                  style={{
                    background: '#EEF3FF',
                    color: '#2957C7',
                  }}
                >
                  {tag}
                </span>
              ))}
            </div>
          )}

          {/* Title */}
          <h1
            className="font-editorial text-[28px] sm:text-[32px] md:text-[40px] leading-[1.2] font-semibold mb-4"
            style={{ color: '#1A1A1C' }}
          >
            {result.title}
          </h1>

          {/* Meta line */}
          <div className="flex flex-wrap items-center gap-2 sm:gap-3 mb-10 sm:mb-12 pb-6 sm:pb-8 border-b border-gray-200/80">
            <span className="text-sm" style={{ color: '#6E6E73', fontFamily: "'Inter', sans-serif" }}>
              {result.metadata?.author || 'Postedd'}
            </span>
            <span className="text-gray-300" aria-hidden="true">|</span>
            <time className="text-sm" style={{ color: '#6E6E73', fontFamily: "'Inter', sans-serif" }} dateTime={result.metadata?.created_at}>
              {formattedDate}
            </time>
            {result.metadata?.reading_time_minutes && (
              <>
                <span className="text-gray-300" aria-hidden="true">|</span>
                <span className="text-sm" style={{ color: '#6E6E73', fontFamily: "'Inter', sans-serif" }}>
                  {result.metadata.reading_time_minutes} min read
                </span>
              </>
            )}
          </div>

          {/* Summary / abstract */}
          {result.summary && (
            <div className="mb-8 sm:mb-10 p-4 sm:p-5 rounded-xl bg-blue-50/50 border border-blue-100">
              <p className="text-sm font-medium text-editorial-body italic leading-relaxed">
                {result.summary}
              </p>
            </div>
          )}

          {/* Main content */}
          <MarkdownRenderer content={result.content} variant="editorial" />

          {/* Mermaid diagrams */}
          {result.mermaid_diagrams && result.mermaid_diagrams.length > 0 && (
            <section className="mt-12">
              {result.mermaid_diagrams.map((diagram) => (
                <MermaidDiagram
                  key={diagram.id}
                  code={diagram.code}
                  caption={diagram.caption}
                  variant="editorial"
                />
              ))}
            </section>
          )}

          {/* Footer */}
          <footer className="mt-12 sm:mt-16 pt-6 sm:pt-8 border-t border-gray-200/80">
            <div className="flex items-center justify-between">
              <p className="text-xs" style={{ color: '#6E6E73' }}>
                Generated by Postedd
              </p>
              <button
                onClick={() => router.push(`/projects/${projectId}/review`)}
                className="text-xs text-accent-darker hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
                aria-label="Return to review page"
              >
                Back to Review
              </button>
            </div>
          </footer>
        </article>
      </ErrorBoundary>
    </div>
  );
}
