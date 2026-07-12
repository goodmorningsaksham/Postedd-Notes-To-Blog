'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';

const LaptopDevice: React.FC = () => {
  const [tab, setTab] = useState<'upload' | 'connect'>('upload');
  const router = useRouter();

  return (
    <>
      {/* Laptop screen bezel */}
      <div
        className="absolute inset-0 rounded-[16px_16px_4px_4px]"
        style={{
          background:
            'linear-gradient(135deg, #EAEBEF 0%, #9A9CA3 20%, #45464C 55%, #1B1C1F 100%)',
          boxShadow:
            '0 40px 80px rgba(0,0,0,0.5), inset 0 1px 1px rgba(255,255,255,0.4)',
        }}
      />

      {/* Screen */}
      <div
        className="absolute rounded-[10px_10px_2px_2px] overflow-hidden"
        style={{
          inset: '8px',
          background: '#15161B',
          boxShadow:
            'inset 0 2px 10px rgba(0,0,0,0.85), inset 0 0 0 1px rgba(255,255,255,0.05)',
        }}
      >
        {/* Screen reflection */}
        <div
          className="absolute z-[6] pointer-events-none"
          style={{
            inset: '-30% -50%',
            background:
              'linear-gradient(115deg, transparent 42%, rgba(255,255,255,0.05) 50%, transparent 58%)',
          }}
        />

        {/* Screen content */}
        <div className="relative z-[2] flex flex-col h-full">
          {/* Title bar with traffic lights */}
          <div className="h-[30px] flex items-center gap-2 px-[14px] border-b border-white/[0.06] shrink-0">
            <div className="w-[10px] h-[10px] rounded-full bg-traffic-red" />
            <div className="w-[10px] h-[10px] rounded-full bg-traffic-yellow" />
            <div className="w-[10px] h-[10px] rounded-full bg-traffic-green" />
          </div>

          {/* App bar */}
          <div className="h-11 flex items-center px-6 shrink-0">
            <span className="font-body text-[13px] font-semibold text-white/[0.92]">
              Postedd
            </span>
          </div>

          {/* Main content area */}
          <div className="flex-1 flex items-center justify-center px-6 pb-5">
            <div
              className="w-full max-w-[400px] rounded-[18px] p-[26px]"
              style={{
                background: 'rgba(255,255,255,0.035)',
                border: '1px solid rgba(255,255,255,0.07)',
              }}
            >
              <div className="font-body text-[15px] font-semibold text-white/95 mb-1">
                Add a notebook
              </div>
              <div className="font-body text-xs text-white/50 mb-5">
                Bring in a page to turn into a post
              </div>

              {/* Tab toggle */}
              <div
                className="relative w-[240px] h-[38px] rounded-[19px] p-[3px] flex mb-5"
                style={{ background: 'rgba(255,255,255,0.06)' }}
              >
                {/* Sliding pill indicator */}
                <div
                  className="absolute top-[3px] left-[3px] w-[117px] h-[32px] rounded-[16px]"
                  style={{
                    background: 'linear-gradient(135deg, #5B93FF, #3D7DFF)',
                    boxShadow: '0 4px 14px rgba(61,125,255,0.4)',
                    transition: 'transform .5s cubic-bezier(0.32, 0.72, 0, 1)',
                    transform:
                      tab === 'upload' ? 'translateX(0%)' : 'translateX(100%)',
                  }}
                />
                <div
                  onClick={() => setTab('upload')}
                  className="relative flex-1 flex items-center justify-center font-body text-[13px] font-semibold z-[2] cursor-pointer"
                  style={{
                    color:
                      tab === 'upload'
                        ? 'rgba(255,255,255,0.97)'
                        : 'rgba(255,255,255,0.48)',
                  }}
                >
                  Upload
                </div>
                <div
                  onClick={() => setTab('connect')}
                  className="relative flex-1 flex items-center justify-center font-body text-[13px] font-semibold z-[2] cursor-pointer"
                  style={{
                    color:
                      tab === 'connect'
                        ? 'rgba(255,255,255,0.97)'
                        : 'rgba(255,255,255,0.48)',
                  }}
                >
                  Connect
                </div>
              </div>

              {/* Tab content */}
              {tab === 'upload' ? (
                <div
                  className="h-[100px] rounded-[14px] flex flex-col items-center justify-center gap-1.5"
                  style={{
                    border: '1.5px dashed rgba(255,255,255,0.18)',
                    background: 'rgba(255,255,255,0.02)',
                  }}
                >
                  {/* Upload icon */}
                  <svg
                    width="22"
                    height="22"
                    viewBox="0 0 24 24"
                    fill="none"
                    xmlns="http://www.w3.org/2000/svg"
                  >
                    <path
                      d="M12 3v11"
                      stroke="rgba(255,255,255,0.6)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                    />
                    <path
                      d="M7.5 8.5 12 4l4.5 4.5"
                      stroke="rgba(255,255,255,0.6)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      fill="none"
                    />
                    <path
                      d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"
                      stroke="rgba(255,255,255,0.6)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                      fill="none"
                    />
                  </svg>
                  <div className="font-body text-[12.5px] font-medium text-white/[0.78]">
                    Drop your OneNote export
                  </div>
                  <div className="font-body text-[11px] text-white/40">
                    or click to browse
                  </div>
                </div>
              ) : (
                <button
                  onClick={() => router.push('/connect')}
                  aria-label="Connect your OneNote account"
                  className="w-full h-[100px] rounded-[14px] flex flex-col items-center justify-center gap-2 cursor-pointer transition-all hover:scale-[1.01]"
                  style={{
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid rgba(255,255,255,0.07)',
                    transitionTimingFunction: 'cubic-bezier(0.32, 0.72, 0, 1)',
                    transitionDuration: '300ms',
                  }}
                >
                  {/* Link icon */}
                  <svg
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    xmlns="http://www.w3.org/2000/svg"
                  >
                    <path
                      d="M9 15l6-6"
                      stroke="rgba(255,255,255,0.6)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                    />
                    <path
                      d="M11 6l1.5-1.5a4 4 0 0 1 5.6 5.6L16.5 11.5"
                      stroke="rgba(255,255,255,0.6)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                      fill="none"
                    />
                    <path
                      d="M13 18l-1.5 1.5a4 4 0 0 1-5.6-5.6L7.5 12.5"
                      stroke="rgba(255,255,255,0.6)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                      fill="none"
                    />
                  </svg>
                  <div className="font-body text-[12.5px] font-medium text-white/[0.78]">
                    Connect your OneNote account
                  </div>
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Laptop chin/hinge */}
      <div
        className="absolute"
        style={{
          left: '-25px',
          top: '415px',
          width: '710px',
          height: '24px',
          borderRadius: '0 0 12px 12px',
          background: 'linear-gradient(180deg, #3a3b40, #17181b)',
          boxShadow: '0 8px 16px rgba(0,0,0,0.4)',
        }}
      >
        <div
          className="absolute left-1/2 top-[5px] w-[110px] h-[3px] -translate-x-1/2 rounded-sm"
          style={{ background: 'rgba(0,0,0,0.5)' }}
        />
      </div>
    </>
  );
};

export default LaptopDevice;
