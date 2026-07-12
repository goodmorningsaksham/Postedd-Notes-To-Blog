'use client';

import React from 'react';

interface BlogIPadProps {
  hovered: boolean;
}

const BlogIPad: React.FC<BlogIPadProps> = ({ hovered }) => {
  return (
    <>
      {/* iPad bezel */}
      <div
        className="absolute inset-0 rounded-[30px]"
        style={{
          background:
            'linear-gradient(135deg, #EAEBEF 0%, #9A9CA3 22%, #4B4C52 55%, #1E1F22 100%)',
          boxShadow:
            '0 34px 64px rgba(0,0,0,0.5), inset 0 1px 1px rgba(255,255,255,0.4)',
        }}
      />

      {/* iPad screen */}
      <div
        className="absolute rounded-[24px] overflow-hidden"
        style={{
          inset: '10px',
          background: '#181920',
          boxShadow:
            'inset 0 2px 8px rgba(0,0,0,0.8), inset 0 0 0 1px rgba(255,255,255,0.05)',
        }}
      >
        {/* Camera dot */}
        <div className="absolute top-[7px] left-1/2 -translate-x-1/2 w-[5px] h-[5px] rounded-full bg-black opacity-70 z-[6]" />

        {/* Status bar */}
        <div className="absolute top-0 left-0 right-0 h-[34px] flex items-center justify-between px-[18px] z-[5]">
          <div className="flex items-center gap-1.5">
            <div className="w-3 h-3 rounded bg-accent" />
            <span className="font-body text-xs font-semibold text-white/[0.92]">
              9:41
            </span>
          </div>
          <div className="flex items-center gap-[5px]">
            {/* WiFi icon */}
            <svg
              width="15"
              height="11"
              viewBox="0 0 15 11"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                d="M7.5 9.2a1 1 0 1 0 0 2 1 1 0 0 0 0-2z"
                fill="rgba(255,255,255,0.92)"
              />
              <path
                d="M4.8 6.7a3.8 3.8 0 0 1 5.4 0"
                stroke="rgba(255,255,255,0.92)"
                strokeWidth="1.3"
                strokeLinecap="round"
                fill="none"
              />
              <path
                d="M2.3 4.3a7.3 7.3 0 0 1 10.4 0"
                stroke="rgba(255,255,255,0.92)"
                strokeWidth="1.3"
                strokeLinecap="round"
                fill="none"
              />
            </svg>
            {/* Battery icon */}
            <svg
              width="22"
              height="11"
              viewBox="0 0 24 12"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <rect
                x="1"
                y="1"
                width="19"
                height="10"
                rx="2.5"
                stroke="rgba(255,255,255,0.5)"
                strokeWidth="1"
              />
              <rect
                x="2.5"
                y="2.5"
                width="14"
                height="7"
                rx="1.5"
                fill="rgba(255,255,255,0.92)"
              />
              <rect
                x="21"
                y="4"
                width="1.6"
                height="4"
                rx="0.8"
                fill="rgba(255,255,255,0.5)"
              />
            </svg>
          </div>
        </div>

        {/* Screen reflection */}
        <div
          className="absolute z-[7] pointer-events-none"
          style={{
            inset: '-30% -50%',
            background:
              'linear-gradient(115deg, transparent 42%, rgba(255,255,255,0.06) 50%, transparent 58%)',
          }}
        />

        {/* Teaser content - spinner/drafting */}
        <div
          className="absolute inset-0 pt-[34px] flex flex-col items-center justify-center gap-[14px] z-[3]"
          style={{
            opacity: hovered ? 0 : 1,
            transition: 'opacity .35s ease',
          }}
        >
          {/* Spinner */}
          <div
            className="w-11 h-11 rounded-full animate-spin"
            style={{
              border: '3px solid rgba(255,255,255,0.12)',
              borderTopColor: '#5B93FF',
            }}
          />
          <div className="font-body text-[13px] font-semibold text-white/[0.88]">
            Drafting your post&hellip;
          </div>
          <div className="font-body text-[11px] text-white/[0.42]">
            Step 2 of 3 &middot; Structuring sections
          </div>
          <div className="flex gap-1.5 mt-1">
            <div className="w-5 h-1 rounded-sm bg-accent-light" />
            <div className="w-5 h-1 rounded-sm bg-accent-light" />
            <div className="w-5 h-1 rounded-sm bg-white/15" />
          </div>
        </div>

        {/* Detail content - editorial blog */}
        <div
          className="absolute inset-0 pt-[34px] z-[4] overflow-hidden"
          style={{
            background: '#FDFCFB',
            opacity: hovered ? 1 : 0,
            transition: 'opacity .45s ease .07s',
          }}
        >
          <div className="px-[22px] pt-5">
            {/* Tags */}
            <div className="flex gap-1.5 mb-3">
              <span
                className="font-body text-[9.5px] font-bold tracking-[0.04em] px-[9px] py-[3px] rounded-[20px] whitespace-nowrap"
                style={{
                  color: '#2957C7',
                  background: '#EEF3FF',
                  border: '1px solid rgba(41,87,199,0.15)',
                }}
              >
                BACKEND
              </span>
              <span
                className="font-body text-[9.5px] font-bold tracking-[0.04em] px-[9px] py-[3px] rounded-[20px] whitespace-nowrap"
                style={{
                  color: '#2957C7',
                  background: '#EEF3FF',
                  border: '1px solid rgba(41,87,199,0.15)',
                }}
              >
                API DESIGN
              </span>
            </div>

            {/* Headline */}
            <div className="font-editorial text-2xl font-semibold leading-[1.15] text-editorial-headline mb-2">
              Designing Idempotent APIs
            </div>

            {/* Byline */}
            <div className="font-body text-[11px] text-editorial-meta mb-[14px]">
              By You &middot; 6 min read
            </div>

            {/* Body paragraph */}
            <div className="font-body text-xs leading-[1.55] text-editorial-body mb-4">
              Idempotency keys let clients safely retry a request without creating
              duplicate side effects &mdash; even on flaky networks.
            </div>

            {/* Diagram SVG */}
            <svg
              viewBox="0 0 300 76"
              className="w-full h-auto block"
              xmlns="http://www.w3.org/2000/svg"
            >
              <rect
                x="4"
                y="22"
                width="66"
                height="32"
                rx="8"
                fill="#fff"
                stroke="#E2E1DD"
                strokeWidth="1.2"
              />
              <text
                x="37"
                y="42"
                textAnchor="middle"
                fill="#55555A"
                fontFamily="Inter"
                fontSize="10"
                fontWeight="600"
              >
                Request
              </text>
              <path d="M72 38 L96 38" stroke="#C9C8C4" strokeWidth="1.3" />
              <path
                d="M92 34 L96 38 L92 42"
                stroke="#C9C8C4"
                strokeWidth="1.3"
                fill="none"
              />
              <rect
                x="98"
                y="14"
                width="112"
                height="48"
                rx="10"
                fill="#EEF3FF"
                stroke="#2957C7"
                strokeWidth="1.3"
              />
              <text
                x="154"
                y="35"
                textAnchor="middle"
                fill="#2957C7"
                fontFamily="Inter"
                fontSize="10"
                fontWeight="700"
              >
                Idempotency
              </text>
              <text
                x="154"
                y="48"
                textAnchor="middle"
                fill="#2957C7"
                fontFamily="Inter"
                fontSize="10"
                fontWeight="700"
              >
                Check
              </text>
              <path d="M212 38 L236 38" stroke="#C9C8C4" strokeWidth="1.3" />
              <path
                d="M232 34 L236 38 L232 42"
                stroke="#C9C8C4"
                strokeWidth="1.3"
                fill="none"
              />
              <rect
                x="238"
                y="22"
                width="58"
                height="32"
                rx="8"
                fill="#fff"
                stroke="#E2E1DD"
                strokeWidth="1.2"
              />
              <text
                x="267"
                y="42"
                textAnchor="middle"
                fill="#55555A"
                fontFamily="Inter"
                fontSize="10"
                fontWeight="600"
              >
                Response
              </text>
            </svg>
          </div>
        </div>
      </div>
    </>
  );
};

export default BlogIPad;
