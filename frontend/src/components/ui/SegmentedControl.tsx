'use client';

import React, { useCallback } from 'react';

export interface SegmentOption {
  value: string;
  label: string;
}

interface SegmentedControlProps {
  options: SegmentOption[];
  value: string;
  onChange: (value: string) => void;
  label?: string;
  className?: string;
}

const SegmentedControl: React.FC<SegmentedControlProps> = ({
  options,
  value,
  onChange,
  label,
  className = '',
}) => {
  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      const currentIndex = options.findIndex((o) => o.value === value);
      let nextIndex = currentIndex;

      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
        e.preventDefault();
        nextIndex = (currentIndex + 1) % options.length;
      } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
        e.preventDefault();
        nextIndex = (currentIndex - 1 + options.length) % options.length;
      }

      if (nextIndex !== currentIndex) {
        onChange(options[nextIndex].value);
      }
    },
    [options, value, onChange]
  );

  return (
    <div className={className}>
      {label && (
        <label id={`seg-label-${label.replace(/\s/g, '-').toLowerCase()}`} className="block text-sm font-medium text-white/70 mb-2">
          {label}
        </label>
      )}
      <div
        className="inline-flex flex-wrap rounded-xl p-1 gap-1"
        style={{
          background: 'rgba(255,255,255,0.035)',
          border: '1px solid rgba(255,255,255,0.07)',
        }}
        role="radiogroup"
        aria-labelledby={label ? `seg-label-${label.replace(/\s/g, '-').toLowerCase()}` : undefined}
        aria-label={!label ? 'Segmented control' : undefined}
        onKeyDown={handleKeyDown}
      >
        {options.map((option) => {
          const isActive = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              role="radio"
              aria-checked={isActive}
              aria-label={option.label}
              tabIndex={isActive ? 0 : -1}
              onClick={() => onChange(option.value)}
              className={`
                px-3 sm:px-4 py-2 rounded-lg text-xs sm:text-sm font-medium transition-all duration-200
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1 focus-visible:ring-offset-transparent
                ${
                  isActive
                    ? 'bg-gradient-to-br from-accent-light to-accent-dark text-white shadow-[0_4px_12px_rgba(61,125,255,0.3)]'
                    : 'text-white/60 hover:text-white/90 hover:bg-white/5'
                }
              `}
              style={{
                transitionTimingFunction: 'cubic-bezier(0.32,0.72,0,1)',
              }}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </div>
  );
};

export default SegmentedControl;
