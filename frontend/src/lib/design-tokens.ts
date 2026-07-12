/** Design tokens for Postedd — single source of truth for the design system */

export const colors = {
  base: {
    950: '#0a0b0c',
    900: '#0d0e10',
    850: '#15161B',
    800: '#181920',
    750: '#1A1A1C',
    700: '#1E1F22',
    600: '#45464C',
    500: '#6E6E73',
    400: '#9A9CA3',
    200: '#E2E1DD',
  },
  accent: {
    DEFAULT: '#3D7DFF',
    light: '#5B93FF',
    dark: '#2E63D6',
    darker: '#2957C7',
    soft: '#6FA0FF',
    pale: '#8AB4FF',
  },
  traffic: {
    red: '#FF5F57',
    yellow: '#FEBC2E',
    green: '#28C840',
  },
  editorial: {
    bg: '#FDFCFB',
    headline: '#1A1A1C',
    body: '#4B4B50',
    meta: '#6E6E73',
    tagBg: '#EEF3FF',
    tagText: '#2957C7',
  },
} as const;

export const surfaces = {
  card: {
    background: 'rgba(255,255,255,0.035)',
    border: '1px solid rgba(255,255,255,0.07)',
    borderRadius: '18px',
  },
  glass: {
    background: 'rgba(18,19,22,0.55)',
    backdropFilter: 'blur(20px) saturate(160%)',
    border: '1px solid rgba(255,255,255,0.09)',
  },
} as const;

export const fonts = {
  heading: "'Fraunces', serif",
  body: "'Inter', sans-serif",
  handwritten: "'Caveat', cursive",
  editorial: "'Source Serif 4', serif",
} as const;

export const motion = {
  springIn: 'cubic-bezier(0.32,0.72,0,1)',
  easeOut: 'ease-out',
  duration: {
    fast: '150ms',
    normal: '250ms',
    slow: '400ms',
  },
} as const;

export const spacing = {
  maxContentWidth: '720px',
  navHeight: '64px',
} as const;
