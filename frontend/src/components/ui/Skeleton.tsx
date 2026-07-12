'use client';

import React from 'react';

/**
 * Skeleton loading components for the Postedd design system.
 * Dark-theme compatible with animated shimmer effect.
 */

interface SkeletonLineProps {
  width?: string;
  height?: string;
  className?: string;
}

export const SkeletonLine: React.FC<SkeletonLineProps> = ({
  width = '100%',
  height = '16px',
  className = '',
}) => {
  return (
    <div
      className={`skeleton-shimmer rounded-md ${className}`}
      style={{ width, height }}
      aria-hidden="true"
    />
  );
};

interface SkeletonCardProps {
  className?: string;
}

export const SkeletonCard: React.FC<SkeletonCardProps> = ({ className = '' }) => {
  return (
    <div
      className={`rounded-[18px] p-6 ${className}`}
      style={{
        background: 'rgba(255,255,255,0.035)',
        border: '1px solid rgba(255,255,255,0.07)',
      }}
      aria-hidden="true"
    >
      <div className="space-y-4">
        <SkeletonLine width="60%" height="20px" />
        <SkeletonLine width="90%" height="14px" />
        <SkeletonLine width="75%" height="14px" />
      </div>
    </div>
  );
};

interface SkeletonParagraphProps {
  lines?: number;
  className?: string;
}

export const SkeletonParagraph: React.FC<SkeletonParagraphProps> = ({
  lines = 4,
  className = '',
}) => {
  return (
    <div className={`space-y-3 ${className}`} aria-hidden="true">
      {Array.from({ length: lines }).map((_, i) => (
        <SkeletonLine
          key={i}
          width={i === lines - 1 ? '60%' : `${85 + Math.random() * 15}%`}
          height="14px"
        />
      ))}
    </div>
  );
};

interface SkeletonArticleProps {
  className?: string;
}

export const SkeletonArticle: React.FC<SkeletonArticleProps> = ({ className = '' }) => {
  return (
    <div className={`space-y-6 ${className}`} aria-label="Loading content" role="status">
      <SkeletonLine width="70%" height="32px" />
      <div className="flex gap-3">
        <SkeletonLine width="80px" height="12px" />
        <SkeletonLine width="60px" height="12px" />
        <SkeletonLine width="50px" height="12px" />
      </div>
      <div className="space-y-8 mt-8">
        <SkeletonParagraph lines={4} />
        <SkeletonParagraph lines={3} />
        <SkeletonParagraph lines={5} />
      </div>
    </div>
  );
};

interface SkeletonSidebarProps {
  className?: string;
}

export const SkeletonSidebar: React.FC<SkeletonSidebarProps> = ({ className = '' }) => {
  return (
    <div
      className={`rounded-[18px] p-5 space-y-6 ${className}`}
      style={{
        background: 'rgba(255,255,255,0.035)',
        border: '1px solid rgba(255,255,255,0.07)',
      }}
      aria-hidden="true"
    >
      <div className="space-y-3">
        <SkeletonLine width="40%" height="10px" />
        <SkeletonLine width="100%" height="14px" />
        <SkeletonLine width="100%" height="14px" />
      </div>
      <div className="space-y-3">
        <SkeletonLine width="50%" height="10px" />
        <div className="flex flex-wrap gap-2">
          <SkeletonLine width="60px" height="22px" className="rounded-full" />
          <SkeletonLine width="75px" height="22px" className="rounded-full" />
          <SkeletonLine width="50px" height="22px" className="rounded-full" />
        </div>
      </div>
    </div>
  );
};
