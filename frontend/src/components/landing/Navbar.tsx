'use client';

import React, { useState, useEffect } from 'react';
import { usePathname } from 'next/navigation';
import Link from 'next/link';
import api from '@/lib/api';

interface NavLink {
  href: string;
  label: string;
  isAnchor?: boolean;
}

const NAV_LINKS: NavLink[] = [
  { href: '#product', label: 'Product', isAnchor: true },
  { href: '#how-it-works', label: 'How it works', isAnchor: true },
  { href: '#pricing', label: 'Pricing', isAnchor: true },
];

const Navbar: React.FC = () => {
  const pathname = usePathname();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [hasProjects, setHasProjects] = useState(false);

  // Detect scroll for subtle styling
  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 20);
    };
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  // Check if user has projects (for showing Dashboard link)
  useEffect(() => {
    let cancelled = false;
    async function checkProjects() {
      try {
        const resp = await api.listProjects();
        if (!cancelled && resp.ok && resp.data) {
          setHasProjects(resp.data.count > 0);
        }
      } catch {
        // Silently fail - don't block navigation
      }
    }
    checkProjects();
    return () => { cancelled = true; };
  }, []);

  // Close mobile menu on route change
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  // Determine if we are inside a project route (for breadcrumb)
  const projectMatch = pathname.match(/^\/projects\/([^/]+)/);
  const isProjectRoute = !!projectMatch;

  // Smooth scroll handler for anchor links
  const handleAnchorClick = (e: React.MouseEvent<HTMLAnchorElement>, href: string) => {
    // Only smooth scroll on landing page
    if (pathname !== '/') return;

    const target = document.querySelector(href);
    if (target) {
      e.preventDefault();
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      setMobileMenuOpen(false);
    }
  };

  return (
    <nav
      className="sticky top-5 z-20 mx-4 sm:mx-8 mt-5 rounded-[20px]"
      style={{
        background: scrolled ? 'rgba(18,19,22,0.75)' : 'rgba(18,19,22,0.55)',
        backdropFilter: 'blur(20px) saturate(160%)',
        WebkitBackdropFilter: 'blur(20px) saturate(160%)',
        border: '1px solid rgba(255,255,255,0.09)',
        boxShadow:
          '0 12px 34px rgba(0,0,0,0.35), inset 0 1px 0 rgba(255,255,255,0.06)',
        transition: 'background 0.3s ease',
      }}
      aria-label="Main navigation"
    >
      <div className="flex items-center justify-between px-5 sm:px-7 h-16">
        {/* Wordmark */}
        <Link
          href="/"
          className="font-body text-[19px] font-semibold tracking-tight text-white/95 hover:text-white transition-colors"
          aria-label="Postedd home"
        >
          Postedd
        </Link>

        {/* Breadcrumb in project routes (desktop only) */}
        {isProjectRoute && (
          <div className="hidden md:flex items-center gap-2 text-sm">
            <Link
              href="/"
              className="text-white/40 hover:text-white/70 transition-colors"
              aria-label="Back to home"
            >
              Home
            </Link>
            <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true" className="text-white/20">
              <path d="M4.5 2.5L7.5 6L4.5 9.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span className="text-white/70 font-medium">Project</span>
          </div>
        )}

        {/* Center links - hidden on mobile and in project routes */}
        {!isProjectRoute && (
          <div className="hidden md:flex items-center gap-9">
            {hasProjects && (
              <Link
                href="/dashboard"
                className="font-body text-sm font-medium text-white/60 transition-colors duration-200 hover:text-white/95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-transparent rounded"
                aria-label="Dashboard"
              >
                Dashboard
              </Link>
            )}
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={(e) => link.isAnchor ? handleAnchorClick(e, link.href) : undefined}
                className="font-body text-sm font-medium text-white/60 transition-colors duration-200 hover:text-white/95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-transparent rounded"
                aria-label={link.label}
              >
                {link.label}
              </a>
            ))}
          </div>
        )}

        {/* Right actions (desktop) */}
        <div className="hidden md:flex items-center gap-[18px]">
          <Link
            href="/upload"
            className="font-body text-sm font-medium text-white/65 transition-colors duration-200 hover:text-white/95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded"
            aria-label="Log in"
          >
            Log in
          </Link>
          <Link
            href="/upload"
            className="font-body text-[13.5px] font-semibold text-white bg-gradient-to-br from-accent-light to-accent-dark px-5 py-[9px] rounded-full whitespace-nowrap transition-all duration-250 ease-out border border-white/15 hover:translate-y-[-1px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-transparent"
            style={{
              boxShadow:
                '0 6px 18px rgba(61,125,255,0.35), inset 0 1px 0 rgba(255,255,255,0.25)',
            }}
            aria-label="Get started"
          >
            Get started
          </Link>
        </div>

        {/* Mobile hamburger button */}
        <button
          className="md:hidden flex items-center justify-center w-10 h-10 rounded-lg text-white/70 hover:text-white hover:bg-white/5 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={mobileMenuOpen}
        >
          {mobileMenuOpen ? (
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M5 5L15 15M15 5L5 15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          ) : (
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M3 6H17M3 10H17M3 14H17" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          )}
        </button>
      </div>

      {/* Mobile menu dropdown */}
      {mobileMenuOpen && (
        <div
          className="md:hidden px-5 pb-5 pt-2 border-t border-white/5"
          role="menu"
        >
          {!isProjectRoute && (
            <div className="space-y-1 mb-4">
              {hasProjects && (
                <Link
                  href="/dashboard"
                  className="block px-4 py-3 rounded-xl font-body text-sm font-medium text-white/70 hover:text-white hover:bg-white/5 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  role="menuitem"
                  aria-label="Dashboard"
                >
                  Dashboard
                </Link>
              )}
              {NAV_LINKS.map((link) => (
                <a
                  key={link.href}
                  href={link.href}
                  onClick={(e) => {
                    if (link.isAnchor) handleAnchorClick(e, link.href);
                    setMobileMenuOpen(false);
                  }}
                  className="block px-4 py-3 rounded-xl font-body text-sm font-medium text-white/70 hover:text-white hover:bg-white/5 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  role="menuitem"
                  aria-label={link.label}
                >
                  {link.label}
                </a>
              ))}
            </div>
          )}

          {isProjectRoute && (
            <div className="mb-4">
              <Link
                href="/"
                className="flex items-center gap-2 px-4 py-3 rounded-xl font-body text-sm font-medium text-white/70 hover:text-white hover:bg-white/5 transition-all"
                role="menuitem"
                aria-label="Back to home"
              >
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
                  <path d="M9 11L5 7L9 3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                Back to home
              </Link>
            </div>
          )}

          <div className="space-y-2 pt-3 border-t border-white/5">
            <Link
              href="/upload"
              className="block px-4 py-3 rounded-xl font-body text-sm font-medium text-white/60 hover:text-white hover:bg-white/5 transition-all"
              role="menuitem"
              aria-label="Log in"
            >
              Log in
            </Link>
            <Link
              href="/upload"
              className="block mx-4 text-center font-body text-sm font-semibold text-white bg-gradient-to-br from-accent-light to-accent-dark px-5 py-3 rounded-full border border-white/15"
              style={{
                boxShadow: '0 6px 18px rgba(61,125,255,0.35), inset 0 1px 0 rgba(255,255,255,0.25)',
              }}
              role="menuitem"
              aria-label="Get started"
            >
              Get started
            </Link>
          </div>
        </div>
      )}
    </nav>
  );
};

export default Navbar;
