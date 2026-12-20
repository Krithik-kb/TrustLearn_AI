import React from 'react';

export type IllustrationSlot =
  | 'learning'
  | 'verification'
  | 'recommendations'
  | 'achievements'
  | 'assistant';

interface TrustLearnIllustrationProps {
  slot: IllustrationSlot;
  size?: 'sm' | 'md' | 'lg';
  /** Reserved for future Meshy/Blender .glb/.gltf model URI swap without layout changes */
  modelSrc?: string;
  label?: string;
  className?: string;
}

const SIZE_CLASSES: Record<'sm' | 'md' | 'lg', string> = {
  sm: 'w-14 h-14',
  md: 'w-24 h-24',
  lg: 'w-36 h-36',
};

const SLOT_DEFAULTS: Record<IllustrationSlot, { alt: string }> = {
  learning: { alt: 'Personalized learning illustration' },
  verification: { alt: 'Claim verification shield illustration' },
  recommendations: { alt: 'Adaptive recommendations illustration' },
  achievements: { alt: 'Achievements and goals trophy illustration' },
  assistant: { alt: 'TrustLearn AI assistant illustration' },
};

/**
 * Modular 2D illustration placeholder designed for drop-in replacement
 * with Meshy/Blender GLB/GLTF 3D models in a future milestone.
 */
export const TrustLearnIllustration: React.FC<TrustLearnIllustrationProps> = ({
  slot,
  size = 'md',
  modelSrc,
  label,
  className = '',
}) => {
  const sizeCls = SIZE_CLASSES[size];
  const alt = label || SLOT_DEFAULTS[slot].alt;

  return (
    <div
      data-3d-slot={slot}
      data-asset-type={modelSrc ? 'glb-configured' : '2d-placeholder-glb-ready'}
      data-model-src={modelSrc || ''}
      className={`inline-flex flex-col items-center justify-center shrink-0 ${className}`}
    >
      {slot === 'learning' && (
        <svg viewBox="0 0 120 120" className={sizeCls} role="img" aria-label={alt}>
          <circle cx="60" cy="60" r="52" fill="#EDF7FF" stroke="#E2D9CE" strokeWidth="2" />
          <path d="M26 42L60 26L94 42L60 58L26 42Z" fill="#153F34" />
          <path d="M38 49V67C38 73 48 79 60 79C72 79 82 73 82 67V49L60 59L38 49Z" fill="#1E5647" />
          <path d="M90 44V64" stroke="#E9BD72" strokeWidth="3" strokeLinecap="round" />
          <circle cx="90" cy="66" r="4" fill="#E9BD72" />
          <rect x="34" y="82" width="52" height="10" rx="5" fill="#FFF5ED" stroke="#153F34" strokeWidth="2" />
          <line x1="46" y1="87" x2="74" y2="87" stroke="#E9BD72" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      )}

      {slot === 'verification' && (
        <svg viewBox="0 0 120 120" className={sizeCls} role="img" aria-label={alt}>
          <circle cx="60" cy="60" r="52" fill="#EDF7FF" stroke="#E2D9CE" strokeWidth="2" />
          <path
            d="M60 22L88 33V58C88 76 75 90 60 97C45 90 32 76 32 58V33L60 22Z"
            fill="#153F34"
          />
          <path
            d="M60 30L81 38V57C81 71 71 83 60 89C49 83 39 71 39 57V38L60 30Z"
            fill="#1E5647"
          />
          <path
            d="M47 59L56 68L74 49"
            fill="none"
            stroke="#E9BD72"
            strokeWidth="5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      )}

      {slot === 'recommendations' && (
        <svg viewBox="0 0 120 120" className={sizeCls} role="img" aria-label={alt}>
          <circle cx="60" cy="60" r="52" fill="#EDF7FF" stroke="#E2D9CE" strokeWidth="2" />
          <rect x="28" y="34" width="64" height="54" rx="10" fill="#FFFFFF" stroke="#153F34" strokeWidth="2.5" />
          <path d="M40 50H80" stroke="#153F34" strokeWidth="3" strokeLinecap="round" />
          <path d="M40 62H68" stroke="#7A8984" strokeWidth="3" strokeLinecap="round" />
          <path d="M40 74H58" stroke="#7A8984" strokeWidth="3" strokeLinecap="round" />
          <circle cx="82" cy="72" r="14" fill="#153F34" />
          <path d="M82 65L84.5 70L90 72L84.5 74L82 79L79.5 74L74 72L79.5 70L82 65Z" fill="#E9BD72" />
        </svg>
      )}

      {slot === 'achievements' && (
        <svg viewBox="0 0 120 120" className={sizeCls} role="img" aria-label={alt}>
          <circle cx="60" cy="60" r="52" fill="#EDF7FF" stroke="#E2D9CE" strokeWidth="2" />
          <path
            d="M42 32H78V54C78 65 70 74 60 74C50 74 42 65 42 54V32Z"
            fill="#E9BD72"
            stroke="#153F34"
            strokeWidth="2.5"
          />
          <path d="M42 38H32C32 49 36 55 42 56" fill="none" stroke="#153F34" strokeWidth="2.5" />
          <path d="M78 38H88C88 49 84 55 78 56" fill="none" stroke="#153F34" strokeWidth="2.5" />
          <rect x="55" y="74" width="10" height="12" fill="#153F34" />
          <rect x="44" y="86" width="32" height="8" rx="4" fill="#153F34" />
          <circle cx="60" cy="51" r="7" fill="#FFF5ED" />
        </svg>
      )}

      {slot === 'assistant' && (
        <svg viewBox="0 0 120 120" className={sizeCls} role="img" aria-label={alt}>
          <circle cx="60" cy="60" r="52" fill="#EDF7FF" stroke="#E2D9CE" strokeWidth="2" />
          <rect x="30" y="36" width="60" height="46" rx="14" fill="#153F34" />
          <circle cx="48" cy="57" r="5" fill="#EDF7FF" />
          <circle cx="72" cy="57" r="5" fill="#EDF7FF" />
          <path d="M48 70C53 74 67 74 72 70" fill="none" stroke="#E9BD72" strokeWidth="3" strokeLinecap="round" />
          <line x1="60" y1="24" x2="60" y2="36" stroke="#153F34" strokeWidth="3" strokeLinecap="round" />
          <circle cx="60" cy="22" r="5" fill="#E9BD72" />
        </svg>
      )}
    </div>
  );
};
