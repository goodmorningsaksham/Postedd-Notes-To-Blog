'use client';

import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';

interface MarkdownRendererProps {
  content: string;
  className?: string;
  variant?: 'dark' | 'editorial';
}

const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({
  content,
  className = '',
  variant = 'dark',
}) => {
  const baseClasses = variant === 'editorial'
    ? 'prose prose-lg max-w-none prose-headings:font-editorial prose-headings:text-editorial-headline prose-p:text-editorial-body prose-a:text-accent-darker prose-code:text-accent-darker prose-pre:bg-gray-50 prose-pre:border prose-pre:border-gray-200'
    : 'prose prose-invert prose-lg max-w-none prose-headings:text-white prose-p:text-white/80 prose-a:text-accent-soft prose-code:text-accent-pale prose-pre:bg-white/5 prose-pre:border prose-pre:border-white/10 prose-strong:text-white';

  return (
    <div className={`${baseClasses} ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeHighlight]}
        components={{
          h1: ({ children, ...props }) => (
            <h1 className={variant === 'editorial' ? 'font-editorial text-[32px] leading-tight text-editorial-headline mt-10 mb-4' : 'text-2xl font-heading text-white mt-10 mb-4'} {...props}>
              {children}
            </h1>
          ),
          h2: ({ children, ...props }) => (
            <h2 className={variant === 'editorial' ? 'font-editorial text-[26px] leading-tight text-editorial-headline mt-8 mb-3' : 'text-xl font-heading text-white mt-8 mb-3'} {...props}>
              {children}
            </h2>
          ),
          h3: ({ children, ...props }) => (
            <h3 className={variant === 'editorial' ? 'font-editorial text-[20px] text-editorial-headline mt-6 mb-2' : 'text-lg font-medium text-white mt-6 mb-2'} {...props}>
              {children}
            </h3>
          ),
          p: ({ children, ...props }) => (
            <p className={variant === 'editorial' ? 'text-base leading-[1.7] text-editorial-body mb-4' : 'text-base leading-[1.7] text-white/80 mb-4'} {...props}>
              {children}
            </p>
          ),
          code: ({ className: codeClass, children, ...props }) => {
            const isInline = !codeClass;
            if (isInline) {
              return (
                <code
                  className={variant === 'editorial'
                    ? 'px-1.5 py-0.5 bg-gray-100 text-accent-darker rounded text-[0.9em]'
                    : 'px-1.5 py-0.5 bg-white/10 text-accent-pale rounded text-[0.9em]'}
                  {...props}
                >
                  {children}
                </code>
              );
            }
            return (
              <code className={codeClass} {...props}>
                {children}
              </code>
            );
          },
          pre: ({ children, ...props }) => (
            <pre
              className={variant === 'editorial'
                ? 'rounded-xl p-4 overflow-x-auto bg-gray-50 border border-gray-200 text-sm my-6'
                : 'rounded-xl p-4 overflow-x-auto bg-white/5 border border-white/10 text-sm my-6'}
              {...props}
            >
              {children}
            </pre>
          ),
          blockquote: ({ children, ...props }) => (
            <blockquote
              className={variant === 'editorial'
                ? 'border-l-4 border-accent-darker/30 pl-4 italic text-editorial-body/80 my-4'
                : 'border-l-4 border-accent/30 pl-4 italic text-white/60 my-4'}
              {...props}
            >
              {children}
            </blockquote>
          ),
          ul: ({ children, ...props }) => (
            <ul className="list-disc list-inside space-y-1 mb-4" {...props}>{children}</ul>
          ),
          ol: ({ children, ...props }) => (
            <ol className="list-decimal list-inside space-y-1 mb-4" {...props}>{children}</ol>
          ),
          table: ({ children, ...props }) => (
            <div className="overflow-x-auto my-6">
              <table className={variant === 'editorial'
                ? 'min-w-full text-sm border-collapse border border-gray-200'
                : 'min-w-full text-sm border-collapse border border-white/10'}
                {...props}
              >
                {children}
              </table>
            </div>
          ),
          th: ({ children, ...props }) => (
            <th className={variant === 'editorial'
              ? 'px-3 py-2 text-left font-medium bg-gray-50 border border-gray-200'
              : 'px-3 py-2 text-left font-medium bg-white/5 border border-white/10'}
              {...props}
            >
              {children}
            </th>
          ),
          td: ({ children, ...props }) => (
            <td className={variant === 'editorial'
              ? 'px-3 py-2 border border-gray-200'
              : 'px-3 py-2 border border-white/10'}
              {...props}
            >
              {children}
            </td>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
};

export default MarkdownRenderer;
