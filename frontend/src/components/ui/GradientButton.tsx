'use client';

import React from 'react';

interface GradientButtonProps {
  children: React.ReactNode;
  href?: string;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  onClick?: () => void;
  ariaLabel?: string;
}

const GradientButton: React.FC<GradientButtonProps> = ({
  children,
  href = '#',
  size = 'md',
  className = '',
  onClick,
  ariaLabel,
}) => {
  const sizeClasses = {
    sm: 'px-5 py-2 text-[13.5px]',
    md: 'px-7 py-[14px] text-[15px]',
    lg: 'px-8 py-4 text-base',
  };

  const baseClasses = `
    inline-block font-body font-semibold text-white
    bg-gradient-to-br from-accent-light to-accent-dark
    rounded-full whitespace-nowrap
    shadow-[0_10px_26px_rgba(61,125,255,0.38),inset_0_1px_0_rgba(255,255,255,0.25)]
    border border-white/15
    transition-all duration-300 ease-out
    hover:translate-y-[-1px]
    hover:shadow-[0_14px_32px_rgba(61,125,255,0.5),inset_0_1px_0_rgba(255,255,255,0.3)]
    focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
    ${sizeClasses[size]}
    ${className}
  `;

  if (onClick) {
    return (
      <button onClick={onClick} className={baseClasses} aria-label={ariaLabel}>
        {children}
      </button>
    );
  }

  return (
    <a href={href} className={baseClasses} aria-label={ariaLabel}>
      {children}
    </a>
  );
};

export default GradientButton;
