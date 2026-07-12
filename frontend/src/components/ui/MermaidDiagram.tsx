'use client';

import React, { useEffect, useRef, useState } from 'react';

interface MermaidDiagramProps {
  code: string;
  caption?: string;
  className?: string;
  variant?: 'dark' | 'editorial';
}

const MermaidDiagram: React.FC<MermaidDiagramProps> = ({
  code,
  caption,
  className = '',
  variant = 'dark',
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [svg, setSvg] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function renderDiagram() {
      try {
        setLoading(true);
        setError(null);

        const mermaid = (await import('mermaid')).default;
        mermaid.initialize({
          startOnLoad: false,
          theme: variant === 'editorial' ? 'default' : 'dark',
          themeVariables: variant === 'dark' ? {
            primaryColor: '#3D7DFF',
            primaryTextColor: '#ffffff',
            primaryBorderColor: '#5B93FF',
            lineColor: '#6E6E73',
            secondaryColor: '#1E1F22',
            tertiaryColor: '#15161B',
            background: '#0a0b0c',
            mainBkg: '#1E1F22',
            nodeBorder: '#5B93FF',
          } : undefined,
        });

        const id = `mermaid-${Date.now()}-${Math.random().toString(36).slice(2)}`;
        const { svg: renderedSvg } = await mermaid.render(id, code);

        if (!cancelled) {
          setSvg(renderedSvg);
          setLoading(false);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to render diagram');
          setLoading(false);
        }
      }
    }

    renderDiagram();
    return () => { cancelled = true; };
  }, [code, variant]);

  if (loading) {
    return (
      <div className={`flex items-center justify-center py-8 ${className}`} aria-label="Loading diagram">
        <div className="w-6 h-6 border-2 border-accent border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className={`p-4 rounded-xl ${variant === 'editorial' ? 'bg-red-50 border border-red-200' : 'bg-traffic-red/10 border border-traffic-red/20'} ${className}`}>
        <p className={`text-sm ${variant === 'editorial' ? 'text-red-600' : 'text-traffic-red'}`}>
          Failed to render diagram: {error}
        </p>
        <pre className="text-xs mt-2 opacity-60 overflow-x-auto">{code}</pre>
      </div>
    );
  }

  return (
    <figure className={`my-6 ${className}`}>
      <div
        ref={containerRef}
        className={`overflow-x-auto p-4 rounded-xl ${
          variant === 'editorial'
            ? 'bg-gray-50 border border-gray-200'
            : 'bg-white/5 border border-white/10'
        }`}
        dangerouslySetInnerHTML={{ __html: svg }}
        aria-label={caption || 'Mermaid diagram'}
      />
      {caption && (
        <figcaption className={`text-center text-sm mt-2 ${
          variant === 'editorial' ? 'text-editorial-meta' : 'text-white/50'
        }`}>
          {caption}
        </figcaption>
      )}
    </figure>
  );
};

export default MermaidDiagram;
