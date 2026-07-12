'use client';

import React, { useState } from 'react';

interface PageItemProps {
  id: string;
  title: string;
  date: string;
  preview: string;
  onImport: (id: string) => Promise<void>;
}

function formatRelativeDate(dateStr: string): string {
  try {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffDays < 30) return `${Math.floor(diffDays / 7)}w ago`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  } catch {
    return dateStr;
  }
}

const PageItem: React.FC<PageItemProps> = ({ id, title, date, preview, onImport }) => {
  const [importing, setImporting] = useState(false);

  const handleImport = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setImporting(true);
    try {
      await onImport(id);
    } catch {
      setImporting(false);
    }
  };

  return (
    <div
      className="rounded-[12px] p-4 transition-all"
      style={{
        background: 'rgba(255,255,255,0.035)',
        border: '1px solid rgba(255,255,255,0.07)',
        transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
        transitionDuration: '300ms',
      }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <p className="font-body text-sm font-medium text-white/90 truncate">{title}</p>
          <p className="font-body text-[11px] text-white/40 mt-1">{formatRelativeDate(date)}</p>
          <p className="font-body text-xs text-white/50 mt-2 line-clamp-2 leading-relaxed">
            {preview}
          </p>
        </div>

        <button
          onClick={handleImport}
          disabled={importing}
          aria-label={`Import page: ${title}`}
          className="shrink-0 px-3 py-1.5 rounded-full font-body text-xs font-semibold text-white transition-all disabled:opacity-50"
          style={{
            background: importing
              ? 'rgba(61, 125, 255, 0.3)'
              : 'linear-gradient(135deg, #5B93FF, #3D7DFF)',
            boxShadow: importing ? 'none' : '0 4px 12px rgba(61,125,255,0.3)',
            transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
            transitionDuration: '200ms',
          }}
        >
          {importing ? (
            <span className="flex items-center gap-1.5">
              <svg className="animate-spin w-3 h-3" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" strokeDasharray="40 60" />
              </svg>
              Importing
            </span>
          ) : (
            'Import'
          )}
        </button>
      </div>
    </div>
  );
};

export default PageItem;
