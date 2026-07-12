'use client';

import React from 'react';

export interface TimelineStage {
  id: string;
  name: string;
  status: 'pending' | 'active' | 'complete' | 'failed';
  description?: string;
}

interface StageTimelineProps {
  stages: TimelineStage[];
  className?: string;
}

const StageIcon: React.FC<{ status: TimelineStage['status'] }> = ({ status }) => {
  if (status === 'complete') {
    return (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="10" cy="10" r="10" fill="#28C840" />
        <path d="M6 10.5L8.5 13L14 7.5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (status === 'active') {
    return (
      <div className="relative w-5 h-5" aria-hidden="true">
        <div className="absolute inset-0 rounded-full bg-accent/20" />
        <div className="absolute inset-[3px] rounded-full border-2 border-accent border-t-transparent animate-spin" />
      </div>
    );
  }
  if (status === 'failed') {
    return (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="10" cy="10" r="10" fill="#FF5F57" />
        <path d="M7 7L13 13M13 7L7 13" stroke="white" strokeWidth="2" strokeLinecap="round" />
      </svg>
    );
  }
  return (
    <div className="w-5 h-5 rounded-full border-2 border-white/20" aria-hidden="true" />
  );
};

const StageTimeline: React.FC<StageTimelineProps> = ({ stages, className = '' }) => {
  return (
    <div className={`flex flex-col ${className}`} role="list" aria-label="Pipeline stages">
      {stages.map((stage, index) => {
        const isLast = index === stages.length - 1;
        return (
          <div key={stage.id} className="flex gap-4" role="listitem">
            {/* Icon + connector line */}
            <div className="flex flex-col items-center">
              <StageIcon status={stage.status} />
              {!isLast && (
                <div
                  className={`w-[2px] flex-1 min-h-[32px] mt-1 ${
                    stage.status === 'complete' ? 'bg-traffic-green/40' : 'bg-white/10'
                  }`}
                />
              )}
            </div>

            {/* Content */}
            <div className={`pb-6 ${isLast ? 'pb-0' : ''}`}>
              <p
                className={`text-sm font-medium ${
                  stage.status === 'active'
                    ? 'text-white'
                    : stage.status === 'complete'
                    ? 'text-white/70'
                    : stage.status === 'failed'
                    ? 'text-traffic-red'
                    : 'text-white/40'
                }`}
              >
                {stage.name}
              </p>
              {stage.description && stage.status === 'active' && (
                <p className="text-xs text-white/50 mt-0.5">{stage.description}</p>
              )}
              {stage.status === 'failed' && (
                <p className="text-xs text-traffic-red/80 mt-0.5">Stage failed</p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default StageTimeline;
