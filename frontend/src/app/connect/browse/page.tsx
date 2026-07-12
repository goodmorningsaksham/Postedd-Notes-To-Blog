'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import NotebookCard from '@/components/connect/NotebookCard';
import SectionItem from '@/components/connect/SectionItem';
import PageItem from '@/components/connect/PageItem';
import ErrorBoundary from '@/components/ui/ErrorBoundary';
import api, { NotebookInfo, SectionInfo, PageInfo } from '@/lib/api';

function SkeletonCard() {
  return (
    <div className="rounded-[12px] p-4 skeleton-shimmer" style={{ background: 'rgba(255,255,255,0.035)', border: '1px solid rgba(255,255,255,0.05)' }}>
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-lg bg-white/5" />
        <div className="flex-1">
          <div className="h-4 w-3/4 rounded bg-white/5 mb-2" />
          <div className="h-3 w-1/2 rounded bg-white/5" />
        </div>
      </div>
    </div>
  );
}

function SkeletonLine() {
  return (
    <div className="px-4 py-3 skeleton-shimmer">
      <div className="h-4 w-2/3 rounded bg-white/5" />
    </div>
  );
}

export default function BrowsePage() {
  const router = useRouter();

  // Data state
  const [notebooks, setNotebooks] = useState<NotebookInfo[]>([]);
  const [sections, setSections] = useState<SectionInfo[]>([]);
  const [pages, setPages] = useState<PageInfo[]>([]);

  // Selection state
  const [selectedNotebook, setSelectedNotebook] = useState<string | null>(null);
  const [selectedSection, setSelectedSection] = useState<string | null>(null);

  // Loading state
  const [loadingNotebooks, setLoadingNotebooks] = useState(true);
  const [loadingSections, setLoadingSections] = useState(false);
  const [loadingPages, setLoadingPages] = useState(false);

  // Error state
  const [error, setError] = useState<string | null>(null);

  // Mobile panel navigation
  const [mobilePanel, setMobilePanel] = useState<'notebooks' | 'sections' | 'pages'>('notebooks');

  // Load notebooks on mount
  useEffect(() => {
    const fetchNotebooks = async () => {
      setLoadingNotebooks(true);
      setError(null);
      const resp = await api.listNotebooks();
      if (resp.ok && resp.data) {
        const nbs = (resp.data.notebooks || []).map((nb) => ({
          ...nb,
          sectionCount: nb.section_count ?? nb.sectionCount ?? 0,
          lastModified: nb.created_date ?? nb.lastModified,
        }));
        setNotebooks(nbs);
      } else {
        setError(resp.error?.message || 'Failed to load notebooks');
      }
      setLoadingNotebooks(false);
    };
    fetchNotebooks();
  }, []);

  // Load sections when notebook selected
  const handleSelectNotebook = useCallback(async (notebookId: string) => {
    setSelectedNotebook(notebookId);
    setSelectedSection(null);
    setSections([]);
    setPages([]);
    setLoadingSections(true);
    setError(null);
    setMobilePanel('sections');

    const resp = await api.listSections(notebookId);
    if (resp.ok && resp.data) {
      const secs = (resp.data.sections || []).map((sec) => ({
        ...sec,
        pageCount: sec.page_count ?? sec.pageCount ?? 0,
      }));
      setSections(secs);
    } else {
      setError(resp.error?.message || 'Failed to load sections');
    }
    setLoadingSections(false);
  }, []);

  // Load pages when section selected
  const handleSelectSection = useCallback(async (sectionId: string) => {
    setSelectedSection(sectionId);
    setPages([]);
    setLoadingPages(true);
    setError(null);
    setMobilePanel('pages');

    const resp = await api.listPages(sectionId);
    if (resp.ok && resp.data) {
      const pgs = (resp.data.pages || []).map((pg) => ({
        ...pg,
        lastModified: pg.last_modified ?? pg.lastModified ?? '',
        preview: pg.preview_text ?? pg.preview ?? '',
      }));
      setPages(pgs);
    } else {
      setError(resp.error?.message || 'Failed to load pages');
    }
    setLoadingPages(false);
  }, []);

  // Import a page
  const handleImportPage = useCallback(async (pageId: string) => {
    const resp = await api.importPage(pageId);
    if (resp.ok && resp.data) {
      router.push(`/projects/${resp.data.project_id}/questionnaire`);
    } else {
      setError(resp.error?.message || 'Import failed');
      throw new Error(resp.error?.message || 'Import failed');
    }
  }, [router]);

  // Get currently selected names for breadcrumb
  const selectedNotebookName = notebooks.find((n) => n.id === selectedNotebook)?.name || '';
  const selectedSectionName = sections.find((s) => s.id === selectedSection)?.name || '';

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10 flex flex-col h-screen">
        <Navbar />

        <ErrorBoundary>
          {/* Breadcrumb */}
          <div className="px-4 sm:px-6 pt-20 pb-4">
            <nav aria-label="Notebook navigation breadcrumb" className="flex items-center gap-2 font-body text-sm">
              <span className={selectedNotebook ? 'text-white/50 cursor-pointer hover:text-white/70 transition-colors' : 'text-white/90 font-medium'}>
                <button
                  onClick={() => { setSelectedNotebook(null); setSelectedSection(null); setSections([]); setPages([]); setMobilePanel('notebooks'); }}
                  aria-label="Navigate to notebooks list"
                  className="hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
                >
                  Notebooks
                </button>
              </span>
              {selectedNotebookName && (
                <>
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true" className="text-white/30">
                    <path d="M4.5 2.5L7.5 6L4.5 9.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <span className={selectedSection ? 'text-white/50 cursor-pointer hover:text-white/70 transition-colors' : 'text-white/90 font-medium'}>
                    <button
                      onClick={() => { setSelectedSection(null); setPages([]); setMobilePanel('sections'); }}
                      aria-label={`Navigate to sections in ${selectedNotebookName}`}
                      className="hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
                    >
                      {selectedNotebookName}
                    </button>
                  </span>
                </>
              )}
              {selectedSectionName && (
                <>
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true" className="text-white/30">
                    <path d="M4.5 2.5L7.5 6L4.5 9.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <span className="text-white/90 font-medium">{selectedSectionName}</span>
                </>
              )}
            </nav>
          </div>

          {/* Error banner */}
          {error && (
            <div className="mx-4 sm:mx-6 mb-4 p-3 rounded-xl bg-traffic-red/10 border border-traffic-red/20" role="alert">
              <p className="text-sm text-traffic-red font-body">{error}</p>
            </div>
          )}

          {/* Three-panel browser - stacks on mobile, side-by-side on desktop */}
          {/* Desktop: 3-column grid */}
          <div className="flex-1 hidden md:grid grid-cols-3 gap-4 px-6 pb-6 min-h-0">
            {/* Left panel - Notebooks */}
            <div
              className="rounded-[18px] p-4 overflow-y-auto"
              style={{
                background: 'rgba(255,255,255,0.02)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              <h2 className="font-body text-xs font-semibold text-white/50 uppercase tracking-wider mb-3 px-1">
                Notebooks
              </h2>
              {loadingNotebooks ? (
                <div className="space-y-3">
                  <SkeletonCard />
                  <SkeletonCard />
                  <SkeletonCard />
                </div>
              ) : notebooks.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-40 text-center">
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" className="mb-3 opacity-30" aria-hidden="true">
                    <path d="M4 4h16a2 2 0 012 2v12a2 2 0 01-2 2H4a2 2 0 01-2-2V6a2 2 0 012-2z" stroke="white" strokeWidth="1.5" />
                  </svg>
                  <p className="font-body text-sm text-white/40">No notebooks found</p>
                  <p className="font-body text-xs text-white/25 mt-1">Make sure you have notebooks in OneNote</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {notebooks.map((notebook) => (
                    <NotebookCard
                      key={notebook.id}
                      id={notebook.id}
                      name={notebook.name}
                      sectionCount={notebook.sectionCount ?? notebook.section_count ?? 0}
                      lastModified={notebook.lastModified ?? notebook.created_date ?? ''}
                      isSelected={selectedNotebook === notebook.id}
                      onClick={handleSelectNotebook}
                    />
                  ))}
                </div>
              )}
            </div>

            {/* Middle panel - Sections */}
            <div
              className="rounded-[18px] p-4 overflow-y-auto"
              style={{
                background: 'rgba(255,255,255,0.02)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              <h2 className="font-body text-xs font-semibold text-white/50 uppercase tracking-wider mb-3 px-1">
                Sections
              </h2>
              {!selectedNotebook ? (
                <div className="flex flex-col items-center justify-center h-40 text-center">
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" className="mb-3 opacity-30" aria-hidden="true">
                    <path d="M9 5l7 7-7 7" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <p className="font-body text-sm text-white/40">Select a notebook</p>
                  <p className="font-body text-xs text-white/25 mt-1">Choose from the left panel</p>
                </div>
              ) : loadingSections ? (
                <div className="space-y-2">
                  <SkeletonLine />
                  <SkeletonLine />
                  <SkeletonLine />
                  <SkeletonLine />
                </div>
              ) : sections.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-40 text-center">
                  <p className="font-body text-sm text-white/40">No sections found</p>
                  <p className="font-body text-xs text-white/25 mt-1">This notebook appears to be empty</p>
                </div>
              ) : (
                <div className="space-y-1">
                  {sections.map((section) => (
                    <SectionItem
                      key={section.id}
                      id={section.id}
                      name={section.name}
                      pageCount={section.pageCount ?? section.page_count ?? 0}
                      isActive={selectedSection === section.id}
                      onClick={handleSelectSection}
                    />
                  ))}
                </div>
              )}
            </div>

            {/* Right panel - Pages */}
            <div
              className="rounded-[18px] p-4 overflow-y-auto"
              style={{
                background: 'rgba(255,255,255,0.02)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              <h2 className="font-body text-xs font-semibold text-white/50 uppercase tracking-wider mb-3 px-1">
                Pages
              </h2>
              {!selectedSection ? (
                <div className="flex flex-col items-center justify-center h-40 text-center">
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" className="mb-3 opacity-30" aria-hidden="true">
                    <path d="M9 5l7 7-7 7" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <p className="font-body text-sm text-white/40">Select a section</p>
                  <p className="font-body text-xs text-white/25 mt-1">Choose from the middle panel</p>
                </div>
              ) : loadingPages ? (
                <div className="space-y-3">
                  <SkeletonCard />
                  <SkeletonCard />
                  <SkeletonCard />
                </div>
              ) : pages.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-40 text-center">
                  <p className="font-body text-sm text-white/40">No pages found</p>
                  <p className="font-body text-xs text-white/25 mt-1">This section has no pages</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {pages.map((page) => (
                    <PageItem
                      key={page.id}
                      id={page.id}
                      title={page.title}
                      date={page.lastModified ?? page.last_modified ?? ''}
                      preview={page.preview ?? page.preview_text ?? ''}
                      onImport={handleImportPage}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Mobile: single panel with navigation */}
          <div className="flex-1 md:hidden px-4 pb-6 min-h-0">
            <div
              className="rounded-[18px] p-4 overflow-y-auto h-full"
              style={{
                background: 'rgba(255,255,255,0.02)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              {/* Mobile: Notebooks panel */}
              {mobilePanel === 'notebooks' && (
                <>
                  <h2 className="font-body text-xs font-semibold text-white/50 uppercase tracking-wider mb-3 px-1">
                    Notebooks
                  </h2>
                  {loadingNotebooks ? (
                    <div className="space-y-3">
                      <SkeletonCard />
                      <SkeletonCard />
                      <SkeletonCard />
                    </div>
                  ) : notebooks.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-40 text-center">
                      <p className="font-body text-sm text-white/40">No notebooks found</p>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {notebooks.map((notebook) => (
                        <NotebookCard
                          key={notebook.id}
                          id={notebook.id}
                          name={notebook.name}
                          sectionCount={notebook.sectionCount ?? notebook.section_count ?? 0}
                          lastModified={notebook.lastModified ?? notebook.created_date ?? ''}
                          isSelected={selectedNotebook === notebook.id}
                          onClick={handleSelectNotebook}
                        />
                      ))}
                    </div>
                  )}
                </>
              )}

              {/* Mobile: Sections panel */}
              {mobilePanel === 'sections' && (
                <>
                  <div className="flex items-center gap-2 mb-3">
                    <button
                      onClick={() => setMobilePanel('notebooks')}
                      className="p-1 rounded text-white/50 hover:text-white/80 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      aria-label="Back to notebooks"
                    >
                      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                        <path d="M10 12L6 8L10 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    </button>
                    <h2 className="font-body text-xs font-semibold text-white/50 uppercase tracking-wider">
                      Sections
                    </h2>
                  </div>
                  {loadingSections ? (
                    <div className="space-y-2">
                      <SkeletonLine />
                      <SkeletonLine />
                      <SkeletonLine />
                    </div>
                  ) : sections.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-40 text-center">
                      <p className="font-body text-sm text-white/40">No sections found</p>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      {sections.map((section) => (
                        <SectionItem
                          key={section.id}
                          id={section.id}
                          name={section.name}
                          pageCount={section.pageCount ?? section.page_count ?? 0}
                          isActive={selectedSection === section.id}
                          onClick={handleSelectSection}
                        />
                      ))}
                    </div>
                  )}
                </>
              )}

              {/* Mobile: Pages panel */}
              {mobilePanel === 'pages' && (
                <>
                  <div className="flex items-center gap-2 mb-3">
                    <button
                      onClick={() => setMobilePanel('sections')}
                      className="p-1 rounded text-white/50 hover:text-white/80 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      aria-label="Back to sections"
                    >
                      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                        <path d="M10 12L6 8L10 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    </button>
                    <h2 className="font-body text-xs font-semibold text-white/50 uppercase tracking-wider">
                      Pages
                    </h2>
                  </div>
                  {loadingPages ? (
                    <div className="space-y-3">
                      <SkeletonCard />
                      <SkeletonCard />
                    </div>
                  ) : pages.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-40 text-center">
                      <p className="font-body text-sm text-white/40">No pages found</p>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {pages.map((page) => (
                        <PageItem
                          key={page.id}
                          id={page.id}
                          title={page.title}
                          date={page.lastModified ?? page.last_modified ?? ''}
                          preview={page.preview ?? page.preview_text ?? ''}
                          onImport={handleImportPage}
                        />
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </ErrorBoundary>
      </div>
    </div>
  );
}
