import Link from 'next/link';

export default function NotFound() {
  return (
    <div className="min-h-screen bg-base-950 flex flex-col items-center justify-center px-4">
      {/* Background gradient */}
      <div
        className="fixed inset-0 pointer-events-none"
        style={{
          background: 'radial-gradient(ellipse 60% 40% at 50% 40%, rgba(61,125,255,0.06) 0%, transparent 70%)',
        }}
        aria-hidden="true"
      />

      <div className="relative z-10 text-center max-w-md">
        {/* 404 number */}
        <div className="mb-6">
          <span
            className="font-heading text-[120px] sm:text-[160px] font-bold leading-none"
            style={{
              background: 'linear-gradient(135deg, rgba(255,255,255,0.15) 0%, rgba(61,125,255,0.2) 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
            aria-hidden="true"
          >
            404
          </span>
        </div>

        {/* Message */}
        <h1 className="font-heading text-2xl sm:text-3xl text-white mb-3">
          Page not found
        </h1>
        <p className="text-white/50 text-sm sm:text-base mb-8 max-w-sm mx-auto">
          The page you are looking for does not exist or has been moved.
        </p>

        {/* Navigation links */}
        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-2 font-body text-sm font-semibold text-white bg-gradient-to-br from-accent-light to-accent-dark px-6 py-3 rounded-full border border-white/15 transition-all duration-300 ease-out hover:translate-y-[-1px]"
            style={{
              boxShadow: '0 6px 18px rgba(61,125,255,0.35), inset 0 1px 0 rgba(255,255,255,0.25)',
            }}
            aria-label="Go back to home"
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path d="M10 12L6 8l4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Back to Home
          </Link>

          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 font-body text-sm font-medium text-white/70 hover:text-white px-5 py-3 rounded-full transition-all"
            style={{
              background: 'rgba(255,255,255,0.04)',
              border: '1px solid rgba(255,255,255,0.1)',
            }}
            aria-label="Go to dashboard"
          >
            Dashboard
          </Link>

          <Link
            href="/upload"
            className="inline-flex items-center gap-2 font-body text-sm font-medium text-white/70 hover:text-white px-5 py-3 rounded-full transition-all"
            style={{
              background: 'rgba(255,255,255,0.04)',
              border: '1px solid rgba(255,255,255,0.1)',
            }}
            aria-label="Upload a new file"
          >
            Upload
          </Link>
        </div>
      </div>
    </div>
  );
}
