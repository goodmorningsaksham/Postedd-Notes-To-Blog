'use client';

import React, { useEffect, useState, useRef } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense } from 'react';
import api from '@/lib/api';

function CallbackContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const exchangeAttempted = useRef(false);

  useEffect(() => {
    if (exchangeAttempted.current) return;
    exchangeAttempted.current = true;

    const code = searchParams.get('code');
    const state = searchParams.get('state');
    const errorParam = searchParams.get('error');
    const errorDescription = searchParams.get('error_description');

    if (errorParam) {
      setError(errorDescription || errorParam || 'Authentication was denied.');
      return;
    }

    if (!code) {
      setError('No authorization code received. Please try again.');
      return;
    }

    const exchangeCode = async () => {
      const resp = await api.microsoftCallback(code, state || undefined);
      if (resp.ok) {
        router.replace('/connect/browse');
      } else {
        setError(resp.error?.message || 'Failed to complete authentication. Please try again.');
      }
    };

    exchangeCode();
  }, [searchParams, router]);

  if (error) {
    return (
      <div className="min-h-screen bg-base-950 flex items-center justify-center px-6">
        <div
          className="max-w-md w-full rounded-[18px] p-8 text-center"
          style={{
            background: 'rgba(255,255,255,0.035)',
            border: '1px solid rgba(255,255,255,0.07)',
          }}
        >
          {/* Error icon */}
          <div className="w-12 h-12 rounded-full mx-auto mb-4 flex items-center justify-center" style={{ background: 'rgba(255, 95, 87, 0.1)' }}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 8v4M12 16h.01" stroke="#FF5F57" strokeWidth="2" strokeLinecap="round" />
              <circle cx="12" cy="12" r="10" stroke="#FF5F57" strokeWidth="2" />
            </svg>
          </div>

          <h1 className="font-heading text-xl text-white mb-2">Connection Failed</h1>
          <p className="font-body text-sm text-white/55 mb-6">{error}</p>

          <button
            onClick={() => router.push('/connect')}
            aria-label="Try connecting again"
            className="inline-flex items-center px-6 py-3 rounded-full font-body text-sm font-semibold text-white transition-all"
            style={{
              background: 'linear-gradient(135deg, #5B93FF, #3D7DFF)',
              boxShadow: '0 8px 20px rgba(61,125,255,0.3)',
              transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
              transitionDuration: '300ms',
            }}
          >
            Try Again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-base-950 flex items-center justify-center px-6">
      <div className="text-center">
        {/* Spinner */}
        <div className="w-10 h-10 mx-auto mb-4">
          <svg className="animate-spin w-10 h-10" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="12" cy="12" r="10" stroke="rgba(255,255,255,0.1)" strokeWidth="3" />
            <path
              d="M12 2a10 10 0 019.8 8"
              stroke="#3D7DFF"
              strokeWidth="3"
              strokeLinecap="round"
            />
          </svg>
        </div>
        <p className="font-body text-sm text-white/60" role="status" aria-live="polite">
          Completing connection...
        </p>
      </div>
    </div>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-base-950 flex items-center justify-center">
          <div className="w-10 h-10">
            <svg className="animate-spin w-10 h-10" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <circle cx="12" cy="12" r="10" stroke="rgba(255,255,255,0.1)" strokeWidth="3" />
              <path d="M12 2a10 10 0 019.8 8" stroke="#3D7DFF" strokeWidth="3" strokeLinecap="round" />
            </svg>
          </div>
        </div>
      }
    >
      <CallbackContent />
    </Suspense>
  );
}
