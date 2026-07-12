import type { Metadata } from 'next';
import './globals.css';
import { ToastProvider } from '@/lib/toast-context';
import ToastContainer from '@/components/ui/Toast';
import ErrorBoundary from '@/components/ui/ErrorBoundary';

export const metadata: Metadata = {
  title: 'Postedd — Notebook in. Blog post out.',
  description:
    'Postedd turns your messiest OneNote pages — handwriting, sketches, and code — into a finished technical post, written the way you\'d write it.',
  keywords: ['blog', 'OneNote', 'writing', 'AI', 'technical writing', 'note-taking', 'content creation'],
  authors: [{ name: 'Postedd' }],
  creator: 'Postedd',
  metadataBase: new URL('https://postedd.app'),
  openGraph: {
    type: 'website',
    locale: 'en_US',
    url: 'https://postedd.app',
    siteName: 'Postedd',
    title: 'Postedd — Notebook in. Blog post out.',
    description: 'Turn your messiest OneNote pages into polished technical blog posts with AI.',
    images: [
      {
        url: '/og-image.png',
        width: 1200,
        height: 630,
        alt: 'Postedd — Transform notebooks into blog posts',
      },
    ],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Postedd — Notebook in. Blog post out.',
    description: 'Turn your messiest OneNote pages into polished technical blog posts with AI.',
    images: ['/og-image.png'],
    creator: '@postedd',
  },
  icons: {
    icon: '/favicon.svg',
    shortcut: '/favicon.svg',
    apple: '/favicon.svg',
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-base-950 font-body text-white antialiased">
        {/* Skip to content link for keyboard/screen reader users */}
        <a href="#main-content" className="skip-to-content">
          Skip to content
        </a>

        <ToastProvider>
          <ErrorBoundary>
            <main id="main-content">
              {children}
            </main>
          </ErrorBoundary>
          <ToastContainer />
        </ToastProvider>
      </body>
    </html>
  );
}
