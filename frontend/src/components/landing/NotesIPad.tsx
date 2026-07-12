'use client';

import React from 'react';

interface NotesIPadProps {
  hovered: boolean;
}

const NotesIPad: React.FC<NotesIPadProps> = ({ hovered }) => {
  return (
    <>
      {/* iPad bezel */}
      <div
        className="absolute inset-0 rounded-[28px]"
        style={{
          background:
            'linear-gradient(135deg, #EAEBEF 0%, #9A9CA3 22%, #4B4C52 55%, #1E1F22 100%)',
          boxShadow:
            '0 30px 55px rgba(0,0,0,0.5), inset 0 1px 1px rgba(255,255,255,0.4)',
        }}
      />

      {/* iPad screen */}
      <div
        className="absolute rounded-[22px] overflow-hidden"
        style={{
          inset: '9px',
          background: '#181920',
          boxShadow:
            'inset 0 2px 8px rgba(0,0,0,0.8), inset 0 0 0 1px rgba(255,255,255,0.05)',
        }}
      >
        {/* Camera dot */}
        <div
          className="absolute top-[7px] left-1/2 -translate-x-1/2 w-[5px] h-[5px] rounded-full bg-black opacity-70 z-[6]"
        />

        {/* Status bar */}
        <div className="absolute top-0 left-0 right-0 h-[34px] flex items-center justify-between px-4 z-[5]">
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
          className="absolute z-[6] pointer-events-none"
          style={{
            inset: '-30% -50%',
            background:
              'linear-gradient(115deg, transparent 42%, rgba(255,255,255,0.06) 50%, transparent 58%)',
          }}
        />

        {/* Teaser content */}
        <div
          className="absolute inset-0 p-5 pt-11 z-[3]"
          style={{
            backgroundImage:
              'radial-gradient(circle, rgba(255,255,255,0.14) 1px, transparent 1.6px)',
            backgroundSize: '14px 14px',
            opacity: hovered ? 0 : 1,
            transition: 'opacity .35s ease',
          }}
        >
          <div
            className="font-handwritten text-[29px] font-semibold text-white/[0.88] mb-3"
            style={{ transform: 'rotate(-1deg)' }}
          >
            auth refresh flow
          </div>

          {/* Sketch SVG */}
          <svg
            viewBox="0 0 210 82"
            className="w-full max-w-[206px] h-auto block mb-4"
            xmlns="http://www.w3.org/2000/svg"
          >
            <rect
              x="6"
              y="30"
              width="64"
              height="30"
              rx="8"
              transform="rotate(-2 38 45)"
              stroke="rgba(255,255,255,0.4)"
              strokeWidth="1.6"
              fill="none"
            />
            <text
              x="38"
              y="49"
              transform="rotate(-2 38 45)"
              textAnchor="middle"
              fill="rgba(255,255,255,0.55)"
              fontFamily="Caveat"
              fontSize="15"
            >
              notes
            </text>
            <path
              d="M72 42 C82 38, 88 36, 96 34"
              stroke="rgba(255,255,255,0.35)"
              strokeWidth="1.4"
              fill="none"
            />
            <path
              d="M92 30 L96 34 L91 36"
              stroke="rgba(255,255,255,0.35)"
              strokeWidth="1.4"
              fill="none"
            />
            <rect
              x="98"
              y="14"
              width="72"
              height="30"
              rx="8"
              transform="rotate(1.5 134 29)"
              stroke="rgba(255,255,255,0.4)"
              strokeWidth="1.6"
              fill="none"
            />
            <text
              x="134"
              y="33"
              transform="rotate(1.5 134 29)"
              textAnchor="middle"
              fill="rgba(255,255,255,0.55)"
              fontFamily="Caveat"
              fontSize="15"
            >
              outline
            </text>
            <path
              d="M138 44 C142 52, 144 58, 148 64"
              stroke="rgba(255,255,255,0.35)"
              strokeWidth="1.4"
              fill="none"
            />
            <path
              d="M144 60 L148 64 L149 59"
              stroke="rgba(255,255,255,0.35)"
              strokeWidth="1.4"
              fill="none"
            />
            <rect
              x="150"
              y="60"
              width="54"
              height="18"
              rx="9"
              transform="rotate(-1 177 69)"
              stroke="rgba(140,180,255,0.6)"
              strokeWidth="1.6"
              fill="none"
            />
            <text
              x="177"
              y="73"
              transform="rotate(-1 177 69)"
              textAnchor="middle"
              fill="rgba(160,195,255,0.85)"
              fontFamily="Caveat"
              fontSize="14"
            >
              post
            </text>
          </svg>

          <div
            className="font-handwritten text-[17px] text-white/[0.48] mb-1"
            style={{ transform: 'rotate(-0.6deg)' }}
          >
            check token expiry??
          </div>
          <div
            className="font-handwritten text-[17px] text-white/[0.48]"
            style={{ transform: 'rotate(0.8deg)' }}
          >
            retry w/ backoff
          </div>
        </div>

        {/* Detail content */}
        <div
          className="absolute inset-0 p-5 pt-11 z-[4]"
          style={{
            background: '#181920',
            opacity: hovered ? 1 : 0,
            transition: 'opacity .45s ease .07s',
          }}
        >
          <div className="font-body text-[10.5px] font-bold tracking-[0.12em] text-accent-soft mb-[15px]">
            WHAT POSTEDD READS
          </div>
          <div className="flex flex-col gap-[11px]">
            {[
              'Reads your handwriting',
              'Understands your sketches',
              'Turns the mess into an outline',
              'Keeps code blocks intact',
              'Sounds like you wrote it',
            ].map((item) => (
              <div key={item} className="flex items-start gap-[9px]">
                <svg
                  width="17"
                  height="17"
                  viewBox="0 0 18 18"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  className="shrink-0 mt-[3px]"
                >
                  <circle cx="9" cy="9" r="8.5" fill="#3D7DFF" opacity="0.15" />
                  <path
                    d="M5.5 9.2l2.2 2.2 4.8-5"
                    stroke="#6FA0FF"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    fill="none"
                  />
                </svg>
                <span className="font-handwritten text-[19px] font-semibold text-white/90 leading-tight">
                  {item}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
};

export default NotesIPad;
