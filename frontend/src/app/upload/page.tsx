'use client';

import React, { useState, useRef, useCallback, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import api, { ProjectSummary } from '@/lib/api';

const ACCEPTED_TYPES: Record<string, { ext: string; label: string; icon: string }> = {
  'application/pdf': { ext: 'PDF', label: 'PDF Document', icon: '📄' },
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': { ext: 'DOCX', label: 'Word Document', icon: '📝' },
  'text/plain': { ext: 'TXT', label: 'Text File', icon: '📋' },
  'text/markdown': { ext: 'MD', label: 'Markdown', icon: '📋' },
  'image/png': { ext: 'PNG', label: 'Image', icon: '🖼' },
  'image/jpeg': { ext: 'JPG', label: 'Image', icon: '🖼' },
};

const ACCEPTED_EXTENSIONS = '.pdf,.docx,.txt,.md,.png,.jpg,.jpeg';

const MAX_FILE_SIZE_MB = 50;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;

// File type display info with SVG icons
const FILE_TYPE_CARDS = [
  { ext: 'PDF', color: 'text-red-400', bgColor: 'bg-red-400/10', borderColor: 'border-red-400/20' },
  { ext: 'DOCX', color: 'text-blue-400', bgColor: 'bg-blue-400/10', borderColor: 'border-blue-400/20' },
  { ext: 'TXT', color: 'text-green-400', bgColor: 'bg-green-400/10', borderColor: 'border-green-400/20' },
  { ext: 'MD', color: 'text-purple-400', bgColor: 'bg-purple-400/10', borderColor: 'border-purple-400/20' },
  { ext: 'PNG', color: 'text-amber-400', bgColor: 'bg-amber-400/10', borderColor: 'border-amber-400/20' },
  { ext: 'JPG', color: 'text-amber-400', bgColor: 'bg-amber-400/10', borderColor: 'border-amber-400/20' },
];

export default function UploadPage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [dragOver, setDragOver] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [uploadComplete, setUploadComplete] = useState(false);
  const [uploadedProjectId, setUploadedProjectId] = useState<string | null>(null);
  const [uploadedFilename, setUploadedFilename] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recentProjects, setRecentProjects] = useState<ProjectSummary[]>([]);

  // Load recent projects on mount
  useEffect(() => {
    let cancelled = false;
    async function loadRecent() {
      try {
        const resp = await api.listProjects();
        if (!cancelled && resp.ok && resp.data) {
          // Show the 5 most recent projects
          setRecentProjects(resp.data.projects.slice(0, 5));
        }
      } catch {
        // Silently fail
      }
    }
    loadRecent();
    return () => { cancelled = true; };
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragOver(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragOver(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragOver(false);
    setError(null);

    const droppedFile = e.dataTransfer.files[0];
    if (!droppedFile) return;

    if (!Object.keys(ACCEPTED_TYPES).includes(droppedFile.type) && !droppedFile.name.endsWith('.md')) {
      setError('Unsupported file type. Please upload a PDF, DOCX, TXT, MD, or image file.');
      return;
    }

    if (droppedFile.size > MAX_FILE_SIZE_BYTES) {
      setError(`File too large. Maximum size is ${MAX_FILE_SIZE_MB} MB.`);
      return;
    }

    setFile(droppedFile);
    setUploadComplete(false);
    setUploadedProjectId(null);
  }, []);

  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const selected = e.target.files?.[0];
    if (selected) {
      if (selected.size > MAX_FILE_SIZE_BYTES) {
        setError(`File too large. Maximum size is ${MAX_FILE_SIZE_MB} MB.`);
        return;
      }
      setFile(selected);
      setUploadComplete(false);
      setUploadedProjectId(null);
    }
  }, []);

  const handleUpload = useCallback(async () => {
    if (!file) return;

    setUploading(true);
    setError(null);
    setUploadProgress(0);

    const resp = await api.uploadFile(file, (pct) => {
      setUploadProgress(pct);
    });

    if (resp.ok && resp.data) {
      setUploadProgress(100);
      setUploadComplete(true);
      setUploadedProjectId(resp.data.project_id);
      setUploadedFilename(file.name);
      setUploading(false);
    } else {
      setError(resp.error?.message || 'Upload failed. Please try again.');
      setUploading(false);
      setUploadProgress(0);
    }
  }, [file]);

  const handleContinue = useCallback(() => {
    if (uploadedProjectId) {
      router.push(`/projects/${uploadedProjectId}/questionnaire`);
    }
  }, [uploadedProjectId, router]);

  const getFileTypeInfo = (f: File) => {
    const info = ACCEPTED_TYPES[f.type];
    if (info) return info;
    if (f.name.endsWith('.md')) return { ext: 'MD', label: 'Markdown', icon: '📋' };
    return { ext: f.name.split('.').pop()?.toUpperCase() || '?', label: 'File', icon: '📄' };
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10">
        <Navbar />

        <main className="max-w-2xl mx-auto px-4 sm:px-6 pt-20 sm:pt-24 pb-16">
          <ErrorBoundary>
            {/* Heading */}
            <div className="text-center mb-8 sm:mb-12">
              <h1 className="font-heading text-2xl sm:text-3xl md:text-4xl text-white mb-3">
                Upload your source material
              </h1>
              <p className="text-white/60 text-sm sm:text-base max-w-md mx-auto">
                Drop in your notes, documents, or images. We will transform them into a polished blog post.
              </p>
            </div>

            {/* Supported file types with icons */}
            <div className="flex flex-wrap justify-center gap-2 mb-6">
              {FILE_TYPE_CARDS.map((ft) => (
                <span
                  key={ft.ext}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium ${ft.bgColor} ${ft.color} border ${ft.borderColor}`}
                >
                  {ft.ext}
                </span>
              ))}
            </div>

            {/* Max file size notice */}
            <p className="text-center text-white/30 text-xs mb-6">
              Maximum file size: {MAX_FILE_SIZE_MB} MB
            </p>

            {/* Upload complete state */}
            {uploadComplete && uploadedProjectId && (
              <div
                className="rounded-[18px] p-8 sm:p-12 text-center mb-6"
                style={{
                  background: 'rgba(40,200,64,0.04)',
                  border: '2px solid rgba(40,200,64,0.3)',
                }}
              >
                <div className="mb-4">
                  <svg width="48" height="48" viewBox="0 0 48 48" fill="none" className="mx-auto" aria-hidden="true">
                    <circle cx="24" cy="24" r="20" stroke="rgb(40,200,64)" strokeWidth="2" fill="rgba(40,200,64,0.1)" />
                    <path d="M16 24l6 6 10-12" stroke="rgb(40,200,64)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </div>
                <h2 className="text-white font-medium text-lg mb-1">Upload Successful</h2>
                <p className="text-white/60 text-sm mb-6">
                  <span className="text-white/80 font-medium">{uploadedFilename}</span> is ready for processing.
                </p>
                <button
                  onClick={handleContinue}
                  className="
                    inline-block font-body font-semibold text-white
                    bg-gradient-to-br from-accent-light to-accent-dark
                    px-6 sm:px-8 py-3.5 sm:py-4 rounded-full text-sm sm:text-base
                    shadow-[0_10px_26px_rgba(61,125,255,0.38),inset_0_1px_0_rgba(255,255,255,0.25)]
                    border border-white/15
                    transition-all duration-300 ease-out
                    hover:translate-y-[-1px]
                    hover:shadow-[0_14px_32px_rgba(61,125,255,0.5),inset_0_1px_0_rgba(255,255,255,0.3)]
                    focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
                  "
                  aria-label="Continue to questionnaire"
                >
                  Continue to Questionnaire
                </button>
              </div>
            )}

            {/* Drop zone - show when not in upload-complete state */}
            {!uploadComplete && (
              <>
                <div
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  onDrop={handleDrop}
                  onClick={() => fileInputRef.current?.click()}
                  className={`
                    relative cursor-pointer rounded-[18px] p-8 sm:p-12 text-center
                    transition-all duration-300
                    ${dragOver
                      ? 'border-accent bg-accent/5 scale-[1.01]'
                      : file
                      ? 'border-traffic-green/40 bg-traffic-green/5'
                      : 'border-white/15 hover:border-white/25 hover:bg-white/[0.02]'
                    }
                  `}
                  style={{
                    background: file ? undefined : 'rgba(255,255,255,0.02)',
                    border: dragOver
                      ? '2px dashed #3D7DFF'
                      : file
                      ? '2px solid rgba(40,200,64,0.4)'
                      : '2px dashed rgba(255,255,255,0.15)',
                    transitionTimingFunction: 'cubic-bezier(0.32,0.72,0,1)',
                  }}
                  role="button"
                  aria-label="Drop zone for file upload. Click or drag a file here."
                  tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click(); }}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept={ACCEPTED_EXTENSIONS}
                    onChange={handleFileSelect}
                    className="hidden"
                    aria-label="File input"
                  />

                  {!file ? (
                    <>
                      {/* Upload icon */}
                      <div className="mb-4 sm:mb-6">
                        <svg width="48" height="48" viewBox="0 0 48 48" fill="none" className="mx-auto opacity-50" aria-hidden="true">
                          <path d="M24 32V16M24 16L18 22M24 16L30 22" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                          <path d="M8 32V36C8 38.2091 9.79086 40 12 40H36C38.2091 40 40 38.2091 40 36V32" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      </div>

                      <p className="text-white/80 text-sm sm:text-base font-medium mb-2">
                        {dragOver ? 'Drop file here' : 'Drag and drop your file here'}
                      </p>
                      <p className="text-white/40 text-xs sm:text-sm mb-4 sm:mb-6">
                        or click to browse
                      </p>

                      {/* File type pills */}
                      <div className="flex flex-wrap justify-center gap-2">
                        {Object.entries(ACCEPTED_TYPES).slice(0, 5).map(([, info]) => (
                          <span
                            key={info.ext}
                            className="px-2.5 sm:px-3 py-1 rounded-full text-xs font-medium bg-white/5 text-white/50 border border-white/10"
                          >
                            {info.ext}
                          </span>
                        ))}
                      </div>
                    </>
                  ) : (
                    <div className="flex flex-col items-center">
                      <div className="text-4xl mb-3">{getFileTypeInfo(file).icon}</div>
                      <p className="text-white font-medium text-sm sm:text-base mb-1 break-all px-2">{file.name}</p>
                      <p className="text-white/50 text-xs sm:text-sm">
                        {getFileTypeInfo(file).label} — {formatFileSize(file.size)}
                      </p>
                      {!uploading && (
                        <button
                          onClick={(e) => { e.stopPropagation(); setFile(null); }}
                          className="mt-3 text-xs text-white/40 hover:text-white/70 underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
                          aria-label="Remove selected file"
                        >
                          Remove and choose another
                        </button>
                      )}
                    </div>
                  )}
                </div>

                {/* Progress bar */}
                {uploading && (
                  <div className="mt-6" role="progressbar" aria-valuenow={uploadProgress} aria-valuemin={0} aria-valuemax={100} aria-label="Upload progress">
                    <div className="h-2 rounded-full bg-white/10 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-accent to-accent-light transition-all duration-300"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                    <p className="text-center text-sm text-white/50 mt-2">
                      Uploading... {uploadProgress}%
                    </p>
                  </div>
                )}

                {/* Error */}
                {error && (
                  <div className="mt-4 p-3 rounded-xl bg-traffic-red/10 border border-traffic-red/20" role="alert">
                    <p className="text-sm text-traffic-red">{error}</p>
                  </div>
                )}

                {/* Upload button */}
                {file && !uploading && (
                  <div className="mt-6 sm:mt-8 text-center">
                    <button
                      onClick={handleUpload}
                      className="
                        inline-block font-body font-semibold text-white
                        bg-gradient-to-br from-accent-light to-accent-dark
                        px-6 sm:px-8 py-3.5 sm:py-4 rounded-full text-sm sm:text-base
                        shadow-[0_10px_26px_rgba(61,125,255,0.38),inset_0_1px_0_rgba(255,255,255,0.25)]
                        border border-white/15
                        transition-all duration-300 ease-out
                        hover:translate-y-[-1px]
                        hover:shadow-[0_14px_32px_rgba(61,125,255,0.5),inset_0_1px_0_rgba(255,255,255,0.3)]
                        focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
                      "
                      aria-label="Upload file and continue"
                    >
                      Upload and Continue
                    </button>
                  </div>
                )}
              </>
            )}

            {/* OneNote connect alternative */}
            <div className="mt-10 sm:mt-12 pt-6 sm:pt-8" style={{ borderTop: '1px solid rgba(255,255,255,0.07)' }}>
              <div className="text-center">
                <p className="font-body text-sm text-white/40 mb-3">
                  Or import directly from your notes
                </p>
                <Link
                  href="/connect"
                  aria-label="Connect your OneNote account"
                  className="inline-flex items-center gap-2.5 px-5 py-2.5 rounded-full font-body text-sm font-medium text-white/80 hover:text-white transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  style={{
                    background: 'rgba(255,255,255,0.04)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
                    transitionDuration: '300ms',
                  }}
                >
                  {/* OneNote/Link icon */}
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path d="M9 15l6-6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
                    <path d="M11 6l1.5-1.5a4 4 0 015.6 5.6L16.5 11.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" fill="none" />
                    <path d="M13 18l-1.5 1.5a4 4 0 01-5.6-5.6L7.5 12.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" fill="none" />
                  </svg>
                  Connect your OneNote
                </Link>
              </div>
            </div>

            {/* Recent projects */}
            {recentProjects.length > 0 && (
              <div className="mt-10 sm:mt-12 pt-6 sm:pt-8" style={{ borderTop: '1px solid rgba(255,255,255,0.07)' }}>
                <div className="flex items-center justify-between mb-4">
                  <h2 className="font-body text-sm font-medium text-white/50">Recent Projects</h2>
                  <Link
                    href="/dashboard"
                    className="text-xs text-accent/70 hover:text-accent transition-colors"
                    aria-label="View all projects"
                  >
                    View all
                  </Link>
                </div>
                <div className="space-y-2">
                  {recentProjects.map((project) => (
                    <Link
                      key={project.project_id}
                      href={
                        project.status === 'created'
                          ? `/projects/${project.project_id}/questionnaire`
                          : project.status === 'processing'
                          ? `/projects/${project.project_id}/processing`
                          : project.status === 'completed'
                          ? `/projects/${project.project_id}/review`
                          : project.status === 'published'
                          ? `/projects/${project.project_id}/published`
                          : `/projects/${project.project_id}/processing`
                      }
                      className="flex items-center justify-between p-3 rounded-xl transition-all hover:bg-white/[0.03]"
                      style={{ border: '1px solid rgba(255,255,255,0.06)' }}
                      aria-label={`Open project: ${project.name}`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="w-8 h-8 rounded-lg bg-white/5 flex items-center justify-center flex-shrink-0">
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" className="text-white/30" aria-hidden="true">
                            <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
                          </svg>
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm text-white/80 font-medium truncate">{project.name}</p>
                          <p className="text-xs text-white/30">
                            {project.source_type === 'onenote' ? 'OneNote' : 'Upload'}
                            {project.created_at && ` - ${new Date(project.created_at).toLocaleDateString()}`}
                          </p>
                        </div>
                      </div>
                      <span className={`text-xs font-medium px-2 py-0.5 rounded-full flex-shrink-0 ${
                        project.status === 'completed' ? 'bg-emerald-400/10 text-emerald-400' :
                        project.status === 'processing' ? 'bg-amber-400/10 text-amber-300' :
                        project.status === 'published' ? 'bg-blue-400/10 text-blue-400' :
                        project.status === 'failed' ? 'bg-red-400/10 text-red-400' :
                        'bg-white/10 text-white/50'
                      }`}>
                        {project.status}
                      </span>
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
