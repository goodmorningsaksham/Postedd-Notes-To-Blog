'use client';

import React from 'react';

export interface ReviewFlagData {
  id: string;
  location: string;
  description: string;
  severity: 'info' | 'warning' | 'error';
  suggested_action: string;
  status: 'pending' | 'accepted' | 'dismissed' | 'flagged';
}

interface ReviewFlagProps {
  flag: ReviewFlagData;
  onAccept: (id: string) => void;
  onDismiss: (id: string) => void;
  onFlagForLater: (id: string) => void;
}

const severityStyles = {
  info: {
    border: 'border-l-accent',
    bg: 'bg-accent/5',
    badge: 'bg-accent/20 text-accent-light',
    label: 'Info',
  },
  warning: {
    border: 'border-l-traffic-yellow',
    bg: 'bg-traffic-yellow/5',
    badge: 'bg-traffic-yellow/20 text-traffic-yellow',
    label: 'Needs attention',
  },
  error: {
    border: 'border-l-traffic-red',
    bg: 'bg-traffic-red/5',
    badge: 'bg-traffic-red/20 text-traffic-red',
    label: 'Critical',
  },
};

const ReviewFlag: React.FC<ReviewFlagProps> = ({ flag, onAccept, onDismiss, onFlagForLater }) => {
  const style = severityStyles[flag.severity];

  if (flag.status !== 'pending') {
    return null;
  }

  return (
    <div
      className={`border-l-4 ${style.border} ${style.bg} rounded-r-xl p-4 mb-3`}
      role="alert"
      aria-label={`Review flag: ${flag.description}`}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${style.badge}`}>
            {style.label}
          </span>
          <span className="text-xs text-white/50">{flag.location}</span>
        </div>
      </div>

      {/* Body */}
      <p className="text-sm text-white/80 mb-1">{flag.description}</p>
      <p className="text-xs text-white/50 mb-3">
        <span className="text-white/60 font-medium">Suggestion:</span> {flag.suggested_action}
      </p>

      {/* Actions */}
      <div className="flex gap-2">
        <button
          onClick={() => onAccept(flag.id)}
          className="px-3 py-1.5 text-xs font-medium rounded-lg bg-traffic-green/15 text-traffic-green hover:bg-traffic-green/25 transition-colors"
          aria-label={`Accept and dismiss flag: ${flag.description}`}
        >
          Accept
        </button>
        <button
          onClick={() => onDismiss(flag.id)}
          className="px-3 py-1.5 text-xs font-medium rounded-lg bg-white/5 text-white/60 hover:bg-white/10 hover:text-white/80 transition-colors"
          aria-label={`Dismiss flag: ${flag.description}`}
        >
          Dismiss
        </button>
        <button
          onClick={() => onFlagForLater(flag.id)}
          className="px-3 py-1.5 text-xs font-medium rounded-lg bg-traffic-yellow/10 text-traffic-yellow hover:bg-traffic-yellow/20 transition-colors"
          aria-label={`Flag for later: ${flag.description}`}
        >
          Flag for later
        </button>
      </div>
    </div>
  );
};

export default ReviewFlag;
