'use client';

import React from 'react';

interface SectionItemProps {
  id: string;
  name: string;
  pageCount: number;
  isActive: boolean;
  onClick: (id: string) => void;
}

const SectionItem: React.FC<SectionItemProps> = ({
  id,
  name,
  pageCount,
  isActive,
  onClick,
}) => {
  return (
    <button
      onClick={() => onClick(id)}
      aria-label={`Select section: ${name}`}
      aria-pressed={isActive}
      className="w-full text-left transition-all"
      style={{
        transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
        transitionDuration: '200ms',
      }}
    >
      <div
        className="flex items-center justify-between px-4 py-3 rounded-lg transition-all"
        style={{
          background: isActive ? 'rgba(61, 125, 255, 0.06)' : 'transparent',
          borderLeft: isActive ? '3px solid #3D7DFF' : '3px solid transparent',
          transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
          transitionDuration: '200ms',
        }}
      >
        <span
          className="font-body text-sm truncate"
          style={{ color: isActive ? 'rgba(255,255,255,0.92)' : 'rgba(255,255,255,0.7)' }}
        >
          {name}
        </span>
        <span
          className="shrink-0 ml-2 px-2 py-0.5 rounded-full font-body text-[11px] font-medium"
          style={{
            background: 'rgba(255,255,255,0.06)',
            color: 'rgba(255,255,255,0.5)',
          }}
        >
          {pageCount}
        </span>
      </div>
    </button>
  );
};

export default SectionItem;
