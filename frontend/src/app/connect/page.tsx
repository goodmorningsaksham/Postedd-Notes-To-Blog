'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import Navbar from '@/components/landing/Navbar';
import AuroraBackground from '@/components/landing/AuroraBackground';
import MicrosoftLogo from '@/components/connect/MicrosoftLogo';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export default function ConnectPage() {
  const router = useRouter();

  const handleConnect = () => {
    // Redirect to backend Microsoft OAuth login endpoint
    window.location.href = `${API_BASE_URL}/api/v1/auth/microsoft/login`;
  };

  return (
    <div className="min-h-screen bg-base-950 relative">
      <AuroraBackground />
      <div className="relative z-10">
        <Navbar />

        <main className="max-w-lg mx-auto px-6 pt-24 pb-16">
          {/* Header */}
          <div className="text-center mb-10">
            <div className="flex items-center justify-center gap-3 mb-4">
              <MicrosoftLogo size={32} />
              <h1 className="font-heading text-3xl md:text-4xl text-white">
                Connect your OneNote
              </h1>
            </div>
            <p className="text-white/60 text-base max-w-md mx-auto">
              Sign in with your Microsoft account to import pages directly from OneNote
            </p>
          </div>

          {/* Connect button */}
          <div className="text-center mb-12">
            <button
              onClick={handleConnect}
              aria-label="Connect with Microsoft"
              className="inline-flex items-center gap-3 px-8 py-4 rounded-full font-body text-base font-semibold text-white transition-all"
              style={{
                background: '#0078D4',
                boxShadow: '0 10px 26px rgba(0, 120, 212, 0.35), inset 0 1px 0 rgba(255,255,255,0.2)',
                border: '1px solid rgba(255,255,255,0.15)',
                transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
                transitionDuration: '300ms',
              }}
              onMouseEnter={(e) => {
                (e.currentTarget as HTMLButtonElement).style.transform = 'translateY(-1px)';
                (e.currentTarget as HTMLButtonElement).style.boxShadow =
                  '0 14px 32px rgba(0, 120, 212, 0.5), inset 0 1px 0 rgba(255,255,255,0.25)';
              }}
              onMouseLeave={(e) => {
                (e.currentTarget as HTMLButtonElement).style.transform = 'translateY(0)';
                (e.currentTarget as HTMLButtonElement).style.boxShadow =
                  '0 10px 26px rgba(0, 120, 212, 0.35), inset 0 1px 0 rgba(255,255,255,0.2)';
              }}
            >
              <MicrosoftLogo size={20} />
              Connect with Microsoft
            </button>
          </div>

          {/* What we access section */}
          <div
            className="rounded-[18px] p-6 mb-6"
            style={{
              background: 'rgba(255,255,255,0.035)',
              border: '1px solid rgba(255,255,255,0.07)',
            }}
          >
            <h2 className="font-body text-sm font-semibold text-white/90 mb-4">
              What we access
            </h2>

            <div className="space-y-3">
              <div className="flex items-start gap-3">
                <div className="w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5" style={{ background: 'rgba(40, 200, 64, 0.1)' }}>
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
                    <path d="M2.5 6L5 8.5L9.5 3.5" stroke="#28C840" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </div>
                <div>
                  <p className="font-body text-sm text-white/80 font-medium">Notes.Read (read-only)</p>
                  <p className="font-body text-xs text-white/45 mt-0.5">
                    We can view your notebook names, sections, and page content
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5" style={{ background: 'rgba(255, 95, 87, 0.1)' }}>
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
                    <path d="M3 3L9 9M9 3L3 9" stroke="#FF5F57" strokeWidth="1.5" strokeLinecap="round" />
                  </svg>
                </div>
                <div>
                  <p className="font-body text-sm text-white/80 font-medium">We never modify your notebooks</p>
                  <p className="font-body text-xs text-white/45 mt-0.5">
                    No write permissions are requested. Your notes remain untouched.
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Privacy note */}
          <div
            className="rounded-[12px] p-4 flex items-start gap-3"
            style={{
              background: 'rgba(61, 125, 255, 0.04)',
              border: '1px solid rgba(61, 125, 255, 0.1)',
            }}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" className="shrink-0 mt-0.5" aria-hidden="true">
              <path d="M8 1.5A3.5 3.5 0 004.5 5v2h-1a1 1 0 00-1 1v6a1 1 0 001 1h9a1 1 0 001-1V8a1 1 0 00-1-1h-1V5A3.5 3.5 0 008 1.5zM6 5a2 2 0 114 0v2H6V5z" fill="rgba(61,125,255,0.6)" />
            </svg>
            <p className="font-body text-xs text-white/55 leading-relaxed">
              Your notes are processed locally and never stored permanently. We import the content once to generate your blog post, then discard the raw source.
            </p>
          </div>

          {/* Back link */}
          <div className="text-center mt-8">
            <button
              onClick={() => router.push('/upload')}
              aria-label="Go back to upload page"
              className="font-body text-sm text-white/40 hover:text-white/70 transition-colors underline"
            >
              Or upload a file instead
            </button>
          </div>
        </main>
      </div>
    </div>
  );
}
