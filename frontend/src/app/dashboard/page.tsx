'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import api, { ProjectSummary } from '@/lib/api';

type StatusFilter = 'all' | 'processing' | 'completed' | 'failed' | 'published' | 'created';

const STATUS_CONFIG: Record<string, { label: string; color: string; bgColor: string }> = {
  created: { label: 'Draft', color: 'text-white/70', bgColor: 'bg-white/10' },
  processing: { label: 'Processing', color: 'text-amber-300', bgColor: 'bg-amber-400/10' },
  completed: { label: 'Completed', color: 'text-emerald-400', bgColor: 'bg-emerald-400/10' },
  failed: { label: 'Failed', color: 'text-red-400', bgColor: 'bg-red-400/10' },
  published: { label: 'Published', color: 'text-blue-400', bgColor: 'bg-blue-400/10' },
  cancelled: { label: 'Cancelled', color: 'text-white/50', bgColor: 'bg-white/5' },
};

const SOURCE_ICONS: Record<string, string> = {
  upload: 'M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12',
  onenote: 'M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253',
};

function getStatusRoute(status: string, projectId: string): string {
  switch (status) {
    case 'created':
      return `/projects/${projectId}/questionnaire`;
    case 'processing':
      return `/projects/${projectId}/processing`;
    case 'completed':
      return `/projects/${projectId}/review`;
    case 'published':
      return `/projects/${projectId}/published`;
    case 'failed':
      return `/projects/${projectId}/processing`;
    default:
      return `/projects/${projectId}/questionnaire`;
  }
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return '';
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffHours < 1) return 'Just now';
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

export default function DashboardPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<StatusFilter>('all');
  const [deleting, setDeleting] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError(null);
    const resp = await api.listProjects();
    if (resp.ok && resp.data) {
      setProjects(resp.data.projects);
    } else {
      setError(resp.error?.message || 'Failed to load projects');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  const handleDelete = async (e: React.MouseEvent, projectId: string) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this project? This cannot be undone.')) return;

    setDeleting(projectId);
    const resp = await api.deleteProject(projectId);
    if (resp.ok || resp.status === 204) {
      setProjects((prev) => prev.filter((p) => p.project_id !== projectId));
    } else {
      setError(resp.error?.message || 'Failed to delete project');
    }
    setDeleting(null);
  };

  const filteredProjects = filter === 'all'
    ? projects
    : projects.filter((p) => p.status === filter);

  const statusCounts = projects.reduce<Record<string, number>>((acc, p) => {
    acc[p.status] = (acc[p.status] || 0) + 1;
    return acc;
  }, {});

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10">
        <Navbar />

        <main className="max-w-5xl mx-auto px-4 sm:px-6 pt-20 sm:pt-24 pb-16">
          <ErrorBoundary>
            {/* Header */}
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between mb-8 gap-4">
              <div>
                <h1 className="font-heading text-2xl sm:text-3xl text-white mb-1">
                  Your Projects
                </h1>
                <p className="text-white/50 text-sm">
                  {projects.length} project{projects.length !== 1 ? 's' : ''}
                </p>
              </div>
              <Link
                href="/upload"
                className="inline-flex items-center gap-2 font-body text-sm font-semibold text-white bg-gradient-to-br from-accent-light to-accent-dark px-5 py-2.5 rounded-full border border-white/15 transition-all duration-300 ease-out hover:translate-y-[-1px]"
                style={{
                  boxShadow: '0 6px 18px rgba(61,125,255,0.35), inset 0 1px 0 rgba(255,255,255,0.25)',
                }}
                aria-label="Create new project"
              >
                <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                  <path d="M8 3v10M3 8h10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                </svg>
                New Project
              </Link>
            </div>

            {/* Filters */}
            <div className="flex flex-wrap gap-2 mb-6">
              {(['all', 'processing', 'completed', 'published', 'failed', 'created'] as StatusFilter[]).map((f) => {
                const count = f === 'all' ? projects.length : (statusCounts[f] || 0);
                if (f !== 'all' && count === 0) return null;
                return (
                  <button
                    key={f}
                    onClick={() => setFilter(f)}
                    className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all ${
                      filter === f
                        ? 'bg-accent/20 text-accent border border-accent/30'
                        : 'bg-white/5 text-white/50 border border-white/10 hover:text-white/70 hover:bg-white/8'
                    }`}
                    aria-label={`Filter by ${f}`}
                    aria-pressed={filter === f}
                  >
                    {f === 'all' ? 'All' : STATUS_CONFIG[f]?.label || f} ({count})
                  </button>
                );
              })}
            </div>

            {/* Loading */}
            {loading && (
              <div className="flex items-center justify-center py-20">
                <div className="w-8 h-8 border-2 border-accent/30 border-t-accent rounded-full animate-spin" />
              </div>
            )}

            {/* Error */}
            {error && (
              <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 mb-6" role="alert">
                <p className="text-sm text-red-400">{error}</p>
                <button
                  onClick={loadProjects}
                  className="mt-2 text-xs text-red-300 underline hover:text-red-200"
                  aria-label="Retry loading projects"
                >
                  Try again
                </button>
              </div>
            )}

            {/* Empty state */}
            {!loading && !error && projects.length === 0 && (
              <div className="text-center py-20">
                <div className="mb-6">
                  <svg width="64" height="64" viewBox="0 0 64 64" fill="none" className="mx-auto opacity-30" aria-hidden="true">
                    <rect x="8" y="8" width="48" height="48" rx="8" stroke="white" strokeWidth="2" />
                    <path d="M24 32h16M32 24v16" stroke="white" strokeWidth="2" strokeLinecap="round" />
                  </svg>
                </div>
                <h2 className="font-heading text-xl text-white/80 mb-2">No projects yet</h2>
                <p className="text-white/40 text-sm mb-6 max-w-sm mx-auto">
                  Upload your notes, documents, or images and we will transform them into polished blog posts.
                </p>
                <Link
                  href="/upload"
                  className="inline-flex items-center gap-2 font-body text-sm font-semibold text-white bg-gradient-to-br from-accent-light to-accent-dark px-6 py-3 rounded-full border border-white/15"
                  style={{
                    boxShadow: '0 6px 18px rgba(61,125,255,0.35), inset 0 1px 0 rgba(255,255,255,0.25)',
                  }}
                  aria-label="Upload your first file"
                >
                  Upload your first file
                </Link>
              </div>
            )}

            {/* Project grid */}
            {!loading && filteredProjects.length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {filteredProjects.map((project) => {
                  const statusCfg = STATUS_CONFIG[project.status] || STATUS_CONFIG.created;
                  const route = getStatusRoute(project.status, project.project_id);
                  const sourceIcon = SOURCE_ICONS[project.source_type] || SOURCE_ICONS.upload;

                  return (
                    <Link
                      key={project.project_id}
                      href={route}
                      className="group block rounded-2xl p-5 transition-all duration-300 hover:translate-y-[-2px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      style={{
                        background: 'rgba(255,255,255,0.03)',
                        border: '1px solid rgba(255,255,255,0.08)',
                        boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
                      }}
                      aria-label={`Open project: ${project.name}`}
                    >
                      {/* Header row */}
                      <div className="flex items-start justify-between mb-3">
                        <div className="flex items-center gap-2">
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" className="text-white/30 flex-shrink-0" aria-hidden="true">
                            <path d={sourceIcon} stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                          </svg>
                          <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${statusCfg.bgColor} ${statusCfg.color}`}>
                            {statusCfg.label}
                          </span>
                        </div>
                        <button
                          onClick={(e) => handleDelete(e, project.project_id)}
                          disabled={deleting === project.project_id}
                          className="opacity-0 group-hover:opacity-100 text-white/30 hover:text-red-400 transition-all p-1 rounded"
                          aria-label={`Delete project ${project.name}`}
                        >
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                            <path d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                          </svg>
                        </button>
                      </div>

                      {/* Title */}
                      <h3 className="text-white font-medium text-sm mb-2 line-clamp-2 group-hover:text-white/95 transition-colors">
                        {project.name}
                      </h3>

                      {/* Progress bar for processing projects */}
                      {project.status === 'processing' && project.pipeline_progress && (
                        <div className="mb-3">
                          <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                            <div
                              className="h-full rounded-full bg-gradient-to-r from-accent to-accent-light transition-all duration-500"
                              style={{ width: `${project.pipeline_progress.progress_percent}%` }}
                            />
                          </div>
                          <p className="text-xs text-white/40 mt-1">
                            {project.pipeline_progress.current_stage} - {project.pipeline_progress.progress_percent}%
                          </p>
                        </div>
                      )}

                      {/* Footer */}
                      <div className="flex items-center justify-between mt-auto pt-2">
                        <span className="text-xs text-white/30">
                          {formatDate(project.created_at)}
                        </span>
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" className="text-white/20 group-hover:text-accent transition-colors" aria-hidden="true">
                          <path d="M5 3l4 4-4 4" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}

            {/* No results for filter */}
            {!loading && filteredProjects.length === 0 && projects.length > 0 && (
              <div className="text-center py-12">
                <p className="text-white/40 text-sm">No projects matching this filter.</p>
              </div>
            )}
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
