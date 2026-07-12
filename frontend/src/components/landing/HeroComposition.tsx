'use client';

import React, { useState, useCallback, useRef, useEffect } from 'react';
import NotesIPad from './NotesIPad';
import BlogIPad from './BlogIPad';
import LaptopDevice from './LaptopDevice';

/** Exact rest/hover transform values from the design reference DCLogic */
const REST_NOTES = { rx: 10, ry: -30, rz: -4 };
const HOV_NOTES = { rx: 3, ry: -15, rz: -1, ty: -22, tz: 75, s: 1.07 };
const REST_BLOG = { rx: -7, ry: 28, rz: 5 };
const HOV_BLOG = { rx: -2, ry: 14, rz: 2, ty: -22, tz: 75, s: 1.07 };

interface RestConfig {
  rx: number;
  ry: number;
  rz: number;
}

interface HoverConfig {
  rx: number;
  ry: number;
  rz: number;
  ty: number;
  tz: number;
  s: number;
}

/**
 * Port of DCLogic.ipadT — computes CSS transform for iPad devices.
 * When hovered: uses fixed hover values (perspective + rotations + translate + scale).
 * When not hovered: applies mouse-reactive parallax to rest rotations.
 */
function ipadTransform(
  hovered: boolean,
  rest: RestConfig,
  hov: HoverConfig,
  mx: number,
  my: number
): string {
  if (hovered) {
    return (
      `perspective(1100px) rotateX(${hov.rx}deg) rotateY(${hov.ry}deg) rotateZ(${hov.rz}deg) ` +
      `translateY(${hov.ty}px) translateZ(${hov.tz}px) scale(${hov.s})`
    );
  }
  const rx = rest.rx + -my * 3.5;
  const ry = rest.ry + mx * 6;
  return `perspective(1100px) rotateX(${rx}deg) rotateY(${ry}deg) rotateZ(${rest.rz}deg)`;
}

const HeroComposition: React.FC = () => {
  const [mx, setMx] = useState(0);
  const [my, setMy] = useState(0);
  const [hoverNotes, setHoverNotes] = useState(false);
  const [hoverBlog, setHoverBlog] = useState(false);
  const [canHover, setCanHover] = useState(true);
  const rafRef = useRef<number | null>(null);

  // Detect if device supports hover (no touch-only devices)
  useEffect(() => {
    const mq = window.matchMedia('(hover: hover)');
    setCanHover(mq.matches);

    const handler = (e: MediaQueryListEvent) => setCanHover(e.matches);
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);

  /** Mouse tracking with requestAnimationFrame throttling — disabled on touch devices */
  const onStageMove = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    if (!canHover) return;

    const rect = e.currentTarget.getBoundingClientRect();
    const normalizedX = Math.max(
      -1,
      Math.min(1, ((e.clientX - rect.left) / rect.width) * 2 - 1)
    );
    const normalizedY = Math.max(
      -1,
      Math.min(1, ((e.clientY - rect.top) / rect.height) * 2 - 1)
    );

    if (rafRef.current) return;
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null;
      setMx(normalizedX);
      setMy(normalizedY);
    });
  }, [canHover]);

  const onStageLeave = useCallback(() => {
    setMx(0);
    setMy(0);
  }, []);

  // Compute transforms
  const notesTransform = ipadTransform(hoverNotes, REST_NOTES, HOV_NOTES, mx, my);
  const blogTransform = ipadTransform(hoverBlog, REST_BLOG, HOV_BLOG, mx, my);
  const laptopRX = 5 + -my * 3;
  const laptopRY = -9 + mx * 6;
  const laptopTransform = `perspective(1600px) rotateX(${laptopRX}deg) rotateY(${laptopRY}deg) rotateZ(0deg)`;

  // Transition asymmetry: springy in, gentle out
  const notesTransition = hoverNotes
    ? 'transform .6s cubic-bezier(0.32, 0.72, 0, 1)'
    : 'transform .35s ease-out';
  const blogTransition = hoverBlog
    ? 'transform .6s cubic-bezier(0.32, 0.72, 0, 1)'
    : 'transform .35s ease-out';

  return (
    <>
      {/*
        Hidden below 768px (entire composition hidden on mobile).
        Between 768-1024px: only laptop shown, reduced size.
        Above 1024px: full composition with all devices.
      */}
      <div
        className="relative flex-1 hidden md:block"
        onMouseMove={onStageMove}
        onMouseLeave={onStageLeave}
        aria-hidden="true"
      >
        {/* Container with responsive sizing */}
        <div className="relative md:w-[500px] md:h-[450px] lg:w-[940px] lg:h-[820px]">
          {/* Notes iPad shadow - hidden below 1024px */}
          <div
            className="absolute pointer-events-none z-[1] hidden lg:block"
            style={{
              left: '-6px',
              top: '300px',
              width: '230px',
              height: '50px',
              borderRadius: '50%',
              background:
                'radial-gradient(closest-side, rgba(0,0,0,0.65), transparent 75%)',
              filter: 'blur(16px)',
              transform: hoverNotes ? 'rotate(-5deg) scale(1.15)' : 'rotate(-5deg) scale(1)',
              opacity: hoverNotes ? 0.45 : 0.8,
              transition: 'transform .35s ease-out, opacity .35s ease-out',
            }}
          />

          {/* Notes iPad - hidden below 1024px */}
          <div
            className="absolute z-[2] cursor-pointer will-change-transform hidden lg:block"
            style={{
              left: '0px',
              top: '10px',
              width: '250px',
              height: '336px',
              transform: notesTransform,
              transition: notesTransition,
              transformOrigin: 'center bottom',
            }}
            onMouseEnter={() => canHover && setHoverNotes(true)}
            onMouseLeave={() => setHoverNotes(false)}
          >
            <NotesIPad hovered={hoverNotes} />
          </div>

          {/* Laptop shadow */}
          <div
            className="absolute pointer-events-none z-[3]"
            style={{
              left: '50%',
              top: '78%',
              width: '80%',
              height: '86px',
              borderRadius: '50%',
              background:
                'radial-gradient(closest-side, rgba(0,0,0,0.65), transparent 75%)',
              filter: 'blur(22px)',
              transform: 'translateX(-50%)',
            }}
          />

          {/* Laptop - responsive positioning */}
          <div
            className="absolute z-[4] md:left-[10%] md:top-[15%] md:w-[80%] md:h-[65%] lg:left-[160px] lg:top-[80px] lg:w-[660px] lg:h-[415px]"
            style={{
              transform: laptopTransform,
              transition: 'transform .35s ease-out',
              transformOrigin: 'center bottom',
            }}
          >
            <LaptopDevice />
          </div>

          {/* Blog iPad shadow - hidden below 1024px */}
          <div
            className="absolute pointer-events-none z-[5] hidden lg:block"
            style={{
              left: '540px',
              top: '640px',
              width: '300px',
              height: '70px',
              borderRadius: '50%',
              background:
                'radial-gradient(closest-side, rgba(0,0,0,0.65), transparent 75%)',
              filter: 'blur(20px)',
              transform: hoverBlog ? 'rotate(5deg) scale(1.15)' : 'rotate(5deg) scale(1)',
              opacity: hoverBlog ? 0.45 : 0.8,
              transition: 'transform .35s ease-out, opacity .35s ease-out',
            }}
          />

          {/* Blog iPad - hidden below 1024px */}
          <div
            className="absolute z-[6] cursor-pointer will-change-transform hidden lg:block"
            style={{
              left: '560px',
              top: '300px',
              width: '340px',
              height: '460px',
              transform: blogTransform,
              transition: blogTransition,
              transformOrigin: 'center bottom',
            }}
            onMouseEnter={() => canHover && setHoverBlog(true)}
            onMouseLeave={() => setHoverBlog(false)}
          >
            <BlogIPad hovered={hoverBlog} />
          </div>
        </div>
      </div>
    </>
  );
};

export default HeroComposition;
