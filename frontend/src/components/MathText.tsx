import React from 'react';
import katex from 'katex';
import { useAppStore } from '../store';
import { VIEWER_THEMES } from '../theme';

interface MathTextProps {
  text: string;
  className?: string;
}

/** Safely renders plain Vietnamese prose with inline $...$ KaTeX formulas. */
export const MathText: React.FC<MathTextProps> = ({ text, className = '' }) => {
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];
  const parts = React.useMemo(() => text.split(/(\$[^$]+\$)/g), [text]);

  return (
    <span className={className}>
      {parts.map((part, idx) => {
        if (part.startsWith('$') && part.endsWith('$') && part.length > 2) {
          const tex = part.slice(1, -1);
          try {
            const html = katex.renderToString(tex, {
              throwOnError: false,
              displayMode: false,
              trust: false,
            });
            return (
              <span
                key={idx}
                className="inline-block align-middle mx-0.5 font-medium"
                style={{ color: theme.isLight ? '#0369a1' : '#bae6fd' }}
                dangerouslySetInnerHTML={{ __html: html }}
              />
            );
          } catch {
            return <code key={idx}>{tex}</code>;
          }
        }
        return <React.Fragment key={idx}>{part}</React.Fragment>;
      })}
    </span>
  );
};

interface MathBlockProps {
  latex: string;
  className?: string;
}

export const MathBlock: React.FC<MathBlockProps> = ({ latex, className = '' }) => {
  const html = React.useMemo(() => {
    try {
      return katex.renderToString(latex, {
        throwOnError: false,
        displayMode: false,
        trust: false,
      });
    } catch {
      return latex;
    }
  }, [latex]);

  return <span className={className} dangerouslySetInnerHTML={{ __html: html }} />;
};
