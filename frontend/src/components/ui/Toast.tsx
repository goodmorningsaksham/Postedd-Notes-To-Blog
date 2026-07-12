'use client';

import React, { useEffect, useState } from 'react';
import { useToast, Toast as ToastData, ToastType } from '@/lib/toast-context';

const ICON_MAP: Record<ToastType, React.ReactNode> = {
  success: (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <circle cx="9" cy="9" r="8" stroke="#28C840" strokeWidth="1.5" />
      <path d="M6 9.5L8 11.5L12 7.5" stroke="#28C840" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  ),
  error: (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <circle cx="9" cy="9" r="8" stroke="#FF5F57" strokeWidth="1.5" />
      <path d="M9 6V10" stroke="#FF5F57" strokeWidth="1.5" strokeLinecap="round" />
      <circle cx="9" cy="12.5" r="0.75" fill="#FF5F57" />
    </svg>
  ),
  info: (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <circle cx="9" cy="9" r="8" stroke="#3D7DFF" strokeWidth="1.5" />
      <path d="M9 8V12" stroke="#3D7DFF" strokeWidth="1.5" strokeLinecap="round" />
      <circle cx="9" cy="5.5" r="0.75" fill="#3D7DFF" />
    </svg>
  ),
  warning: (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <path d="M9 2L16.5 15H1.5L9 2Z" stroke="#FEBC2E" strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M9 7V10.5" stroke="#FEBC2E" strokeWidth="1.5" strokeLinecap="round" />
      <circle cx="9" cy="12.5" r="0.75" fill="#FEBC2E" />
    </svg>
  ),
};

const BORDER_COLOR_MAP: Record<ToastType, string> = {
  success: 'rgba(40,200,64,0.25)',
  error: 'rgba(255,95,87,0.25)',
  info: 'rgba(61,125,255,0.25)',
  warning: 'rgba(254,188,46,0.25)',
};

function ToastItem({ toast, onDismiss }: { toast: ToastData; onDismiss: (id: string) => void }) {
  const [exiting, setExiting] = useState(false);

  const handleDismiss = () => {
    setExiting(true);
    setTimeout(() => onDismiss(toast.id), 200);
  };

  return (
    <div
      className={`
        flex items-start gap-3 px-4 py-3 rounded-xl max-w-sm w-full
        transition-all duration-200 ease-out
        ${exiting ? 'opacity-0 translate-x-4' : 'opacity-100 translate-x-0'}
      `}
      style={{
        background: 'rgba(18,19,22,0.92)',
        backdropFilter: 'blur(12px)',
        border: `1px solid ${BORDER_COLOR_MAP[toast.type]}`,
        boxShadow: '0 8px 24px rgba(0,0,0,0.4)',
      }}
      role="alert"
      aria-live="polite"
    >
      <div className="shrink-0 mt-0.5">{ICON_MAP[toast.type]}</div>
      <p className="font-body text-sm text-white/90 flex-1 leading-snug">{toast.message}</p>
      <button
        onClick={handleDismiss}
        className="shrink-0 text-white/30 hover:text-white/60 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
        aria-label="Dismiss notification"
      >
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
          <path d="M3.5 3.5L10.5 10.5M10.5 3.5L3.5 10.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </button>
    </div>
  );
}

export default function ToastContainer() {
  const { toasts, removeToast } = useToast();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) return null;

  return (
    <div
      className="fixed bottom-6 right-6 z-[9999] flex flex-col-reverse gap-3 pointer-events-none"
      aria-label="Notifications"
    >
      {toasts.map((toast) => (
        <div key={toast.id} className="pointer-events-auto">
          <ToastItem toast={toast} onDismiss={removeToast} />
        </div>
      ))}
    </div>
  );
}
