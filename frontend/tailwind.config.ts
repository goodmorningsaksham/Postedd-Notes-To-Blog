import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        base: {
          '950': '#0a0b0c',
          '900': '#0d0e10',
          '850': '#15161B',
          '800': '#181920',
          '750': '#1A1A1C',
          '700': '#1E1F22',
          '600': '#45464C',
          '500': '#6E6E73',
          '400': '#9A9CA3',
          '200': '#E2E1DD',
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
          'tag-bg': '#EEF3FF',
          'tag-text': '#2957C7',
        },
      },
      fontFamily: {
        heading: ['Fraunces', 'serif'],
        body: ['Inter', 'sans-serif'],
        handwritten: ['Caveat', 'cursive'],
        editorial: ['Source Serif 4', 'serif'],
      },
      keyframes: {
        auroraDrift1: {
          '0%': { transform: 'translate(0, 0) scale(1)' },
          '50%': { transform: 'translate(50px, 35px) scale(1.15)' },
          '100%': { transform: 'translate(0, 0) scale(1)' },
        },
        auroraDrift2: {
          '0%': { transform: 'translate(0, 0) scale(1)' },
          '50%': { transform: 'translate(-60px, 25px) scale(1.12)' },
          '100%': { transform: 'translate(0, 0) scale(1)' },
        },
        auroraDrift3: {
          '0%': { transform: 'translate(0, 0) scale(1)' },
          '50%': { transform: 'translate(35px, -45px) scale(1.2)' },
          '100%': { transform: 'translate(0, 0) scale(1)' },
        },
        spin: {
          to: { transform: 'rotate(360deg)' },
        },
      },
      animation: {
        'aurora-1': 'auroraDrift1 22s ease-in-out infinite',
        'aurora-2': 'auroraDrift2 26s ease-in-out infinite',
        'aurora-3': 'auroraDrift3 30s ease-in-out infinite',
        spin: 'spin 0.9s linear infinite',
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
};

export default config;
