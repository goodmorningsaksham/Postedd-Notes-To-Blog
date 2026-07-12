'use client';

import React, { Component, ErrorInfo, ReactNode } from 'react';

interface ErrorBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error('[ErrorBoundary] Caught error:', error);
    console.error('[ErrorBoundary] Component stack:', errorInfo.componentStack);
  }

  handleRetry = (): void => {
    window.location.reload();
  };

  render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div className="min-h-[400px] flex items-center justify-center p-6">
          <div
            className="max-w-md w-full rounded-[18px] p-8 text-center"
            style={{
              background: 'rgba(255,255,255,0.035)',
              border: '1px solid rgba(255,255,255,0.07)',
            }}
          >
            {/* Error icon */}
            <div className="mb-5">
              <svg
                width="48"
                height="48"
                viewBox="0 0 48 48"
                fill="none"
                className="mx-auto"
                aria-hidden="true"
              >
                <circle cx="24" cy="24" r="22" stroke="rgba(255,95,87,0.4)" strokeWidth="2" />
                <path
                  d="M24 16V28"
                  stroke="#FF5F57"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                />
                <circle cx="24" cy="34" r="1.5" fill="#FF5F57" />
              </svg>
            </div>

            <h2 className="font-heading text-xl text-white mb-2">
              Something went wrong
            </h2>
            <p className="font-body text-sm text-white/50 mb-6">
              An unexpected error occurred. Please try again.
            </p>

            <button
              onClick={this.handleRetry}
              className="
                inline-flex items-center gap-2
                font-body font-semibold text-white text-sm
                bg-gradient-to-br from-accent-light to-accent-dark
                px-6 py-3 rounded-full
                shadow-[0_6px_16px_rgba(61,125,255,0.3),inset_0_1px_0_rgba(255,255,255,0.2)]
                border border-white/15
                transition-all duration-300 ease-out
                hover:translate-y-[-1px]
                hover:shadow-[0_10px_24px_rgba(61,125,255,0.45),inset_0_1px_0_rgba(255,255,255,0.25)]
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base-950
              "
              aria-label="Try again by reloading the page"
            >
              Try again
            </button>

            {/* Error details in dev */}
            {process.env.NODE_ENV === 'development' && this.state.error && (
              <details className="mt-6 text-left">
                <summary className="text-xs text-white/30 cursor-pointer hover:text-white/50">
                  Error details
                </summary>
                <pre className="mt-2 p-3 rounded-lg bg-black/30 text-xs text-traffic-red/80 overflow-x-auto whitespace-pre-wrap break-words">
                  {this.state.error.message}
                  {'\n\n'}
                  {this.state.error.stack}
                </pre>
              </details>
            )}
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
