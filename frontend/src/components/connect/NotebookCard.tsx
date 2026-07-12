'use client';

import React from 'react';

interface NotebookCardProps {
  id: string;
  name: string;
  sectionCount: number;
  lastModified?: string;
  isSelected: boolean;
  onClick: (id: string) => void;
}

const NotebookCard: React.FC<NotebookCardProps> = ({
  id,
  name,
  sectionCount,
  lastModified,
  isSelected,
  onClick,
}) => {
  return (
    <button
      onClick={() => onClick(id)}
      aria-label={`Select notebook: ${name}`}
      aria-pressed={isSelected}
      className="w-full text-left group transition-all"
      style={{
        transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
        transitionDuration: '300ms',
      }}
    >
      <div
        className="rounded-[12px] p-4 transition-all"
        style={{
          background: isSelected ? 'rgba(61, 125, 255, 0.08)' : 'rgba(255,255,255,0.035)',
          border: isSelected
            ? '1px solid rgba(61, 125, 255, 0.4)'
            : '1px solid rgba(255,255,255,0.07)',
          transform: isSelected ? 'scale(1)' : undefined,
          transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
          transitionDuration: '300ms',
        }}
      >
        <div className="flex items-start gap-3">
          {/* OneNote purple icon */}
          <div
            className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
            style={{ background: 'rgba(128, 79, 189, 0.15)' }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M4 4h16a2 2 0 012 2v12a2 2 0 01-2 2H4a2 2 0 01-2-2V6a2 2 0 012-2z"
                fill="#804FBD"
                fillOpacity="0.8"
              />
              <text
                x="12"
                y="15"
                textAnchor="middle"
                fill="white"
                fontSize="9"
                fontWeight="bold"
                fontFamily="Inter, sans-serif"
              >
                N
              </text>
            </svg>
          </div>

          <div className="flex-1 min-w-0">
            <p className="font-body text-sm font-medium text-white/90 truncate">{name}</p>
            <p className="font-body text-xs text-white/45 mt-0.5">
              {sectionCount} {sectionCount === 1 ? 'section' : 'sections'}
            </p>
            {lastModified && (
              <p className="font-body text-[11px] text-white/30 mt-1">{lastModified}</p>
            )}
          </div>
        </div>
      </div>
    </button>
  );
};

export default NotebookCard;
