import React from 'react';

const FRIENDLY_STATUS_LABELS = {
  'ML READY': 'Ready for Predictions',
  'LIMITED DATA': 'Limited Past Sales',
  'COLD START': 'Not Enough Sales History',
  'VALID': 'Good Price Variety',
  'WARNING': 'Needs More Prices',
};

export const StatusBadge = ({ status }) => {
  const normalized = (status || '').toUpperCase();
  const displayLabel = FRIENDLY_STATUS_LABELS[normalized] || status;

  if (normalized === 'ML READY' || normalized === 'VALID' || normalized === 'SUCCESS') {
    return (
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
        <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
        {displayLabel}
      </span>
    );
  }

  if (normalized === 'LIMITED DATA' || normalized === 'WARNING') {
    return (
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
        <span className="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
        {displayLabel}
      </span>
    );
  }

  if (normalized === 'COLD START' || normalized === 'ERROR' || normalized === 'INVALID' || normalized === 'CONFLICT') {
    return (
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/30">
        <span className="w-1.5 h-1.5 rounded-full bg-rose-400"></span>
        {displayLabel}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-800 text-slate-300 border border-slate-700">
      {displayLabel}
    </span>
  );
};
