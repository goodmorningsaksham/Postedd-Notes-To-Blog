'use client';

import React from 'react';
import GradientButton from '@/components/ui/GradientButton';

const HeroSection: React.FC = () => {
  return (
    <div className="max-w-[400px] shrink-0 text-center md:text-left flex flex-col items-center md:items-start">
      {/* Eyebrow */}
      <div className="font-body text-xs font-semibold tracking-[0.14em] text-accent-pale mb-4">
        POSTEDD
      </div>

      {/* Headline */}
      <h1
        className="font-heading font-medium leading-[1.08] tracking-tight text-white/[0.97] m-0"
        style={{ fontSize: 'clamp(38px, 5.2vw, 58px)', letterSpacing: '-0.01em' }}
      >
        Notebook in.
        <br />
        Blog post out.
      </h1>

      {/* Subhead */}
      <p className="font-body text-[17px] leading-relaxed text-white/[0.58] mt-5 mb-0">
        Postedd turns your messiest OneNote pages &mdash; handwriting, sketches,
        and code &mdash; into a finished technical post, written the way you&apos;d
        write it.
      </p>

      {/* CTAs */}
      <div className="flex flex-col items-center md:items-start gap-4 mt-[30px]">
        <GradientButton href="/upload" size="md">
          Get started free
        </GradientButton>
        <a
          href="#how-it-works"
          className="font-body text-[15px] font-medium text-white/[0.72] flex items-center gap-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
          aria-label="Watch how it works"
        >
          Watch it work &rsaquo;
        </a>
      </div>
    </div>
  );
};

export default HeroSection;
