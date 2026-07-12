'use client';

import React from 'react';

const AuroraBackground: React.FC = () => {
  return (
    <div className="absolute inset-0 pointer-events-none overflow-hidden">
      {/* Top radial glow */}
      <div
        className="absolute inset-0 z-0"
        style={{
          background:
            'radial-gradient(ellipse 950px 520px at 22% 0%, rgba(255,255,255,0.06), transparent 70%)',
        }}
      />

      {/* Blob 1 - large blue left */}
      <div
        className="absolute z-0 animate-aurora-1"
        style={{
          width: '900px',
          height: '900px',
          left: '-220px',
          top: '-320px',
          background: 'radial-gradient(circle, rgba(61,125,255,0.35), transparent 70%)',
          filter: 'blur(30px)',
        }}
      />

      {/* Blob 2 - purple right */}
      <div
        className="absolute z-0 animate-aurora-2"
        style={{
          width: '720px',
          height: '720px',
          right: '-180px',
          top: '20px',
          background: 'radial-gradient(circle, rgba(124,108,255,0.26), transparent 70%)',
          filter: 'blur(30px)',
        }}
      />

      {/* Blob 3 - blue center-bottom */}
      <div
        className="absolute z-0 animate-aurora-3"
        style={{
          width: '640px',
          height: '640px',
          left: '32%',
          top: '560px',
          background: 'radial-gradient(circle, rgba(61,125,255,0.18), transparent 70%)',
          filter: 'blur(40px)',
        }}
      />
    </div>
  );
};

export default AuroraBackground;
