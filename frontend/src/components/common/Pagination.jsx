import React, { useMemo } from 'react';
import { ChevronLeft, ChevronRight, ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react';

export const SortableHeader = ({
  label,
  sortKey,
  currentSortBy,
  currentSortDir,
  onSort,
  align = 'left',
  className = '',
}) => {
  const isActive = currentSortBy === sortKey;
  const Icon = isActive ? (currentSortDir === 'asc' ? ArrowUp : ArrowDown) : ArrowUpDown;

  return (
    <th
      onClick={() => onSort(sortKey)}
      className={`cursor-pointer select-none whitespace-nowrap group hover:text-white transition ${
        align === 'right' ? 'text-right' : 'text-left'
      } ${className}`}
      title={`Sort by ${label}`}
    >
      <span className={`inline-flex items-center gap-1.5 ${align === 'right' ? 'justify-end' : ''}`}>
        <span>{label}</span>
        <Icon
          className={`w-3.5 h-3.5 transition ${
            isActive ? 'text-purple-400' : 'text-slate-600 group-hover:text-slate-400'
          }`}
        />
      </span>
    </th>
  );
};

export const Pagination = React.memo(({
  page,
  pageSize,
  total,
  totalPages,
  onPageChange,
  onPageSizeChange,
  itemLabel = 'items',
  pageSizeOptions = [10, 25, 50, 100],
}) => {
  const safeTotal = Number(total || 0);
  const safeTotalPages = Math.max(1, Number(totalPages || 1));
  const safePage = Math.min(Math.max(1, Number(page || 1)), safeTotalPages);
  const startIdx = safeTotal === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const endIdx = Math.min(safeTotal, safePage * pageSize);

  const pageNumbers = useMemo(() => {
    if (safeTotalPages <= 7) {
      return Array.from({ length: safeTotalPages }, (_, i) => i + 1);
    }
    const pages = [1];
    const left = Math.max(2, safePage - 1);
    const right = Math.min(safeTotalPages - 1, safePage + 1);
    if (left > 2) pages.push('ellipsis-left');
    for (let p = left; p <= right; p += 1) pages.push(p);
    if (right < safeTotalPages - 1) pages.push('ellipsis-right');
    pages.push(safeTotalPages);
    return pages;
  }, [safePage, safeTotalPages]);

  return (
    <div className="px-4 sm:px-5 py-3.5 border-t border-slate-800/80 bg-[#101524] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-400">
      <div className="flex flex-wrap items-center gap-3">
        <span>
          Showing <strong className="text-slate-200">{startIdx.toLocaleString()}–{endIdx.toLocaleString()}</strong> of{' '}
          <strong className="text-slate-200">{safeTotal.toLocaleString()}</strong> {itemLabel}
        </span>

        {onPageSizeChange && (
          <label className="inline-flex items-center gap-1.5 text-slate-400">
            <span>Rows:</span>
            <select
              value={pageSize}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
              aria-label={`Rows per page for ${itemLabel}`}
              className="bg-[#181E30] border border-slate-700 text-slate-200 rounded-lg px-2 py-1 text-xs font-semibold focus:outline-none focus:border-purple-500 cursor-pointer"
            >
              {pageSizeOptions.map((opt) => (
                <option key={opt} value={opt} className="bg-slate-900">
                  {opt}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {safeTotalPages > 1 && (
        <div className="flex flex-wrap items-center gap-1">
          <button
            type="button"
            onClick={() => onPageChange(safePage - 1)}
            disabled={safePage <= 1}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#181E30] border border-slate-700 text-slate-300 hover:text-white hover:border-purple-500/60 disabled:opacity-40 disabled:pointer-events-none transition font-semibold"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
            <span>Previous</span>
          </button>

          {pageNumbers.map((item) =>
            typeof item === 'string' ? (
              <span key={item} className="px-2 text-slate-500 select-none">
                …
              </span>
            ) : (
              <button
                key={item}
                type="button"
                onClick={() => onPageChange(item)}
                className={`min-w-[30px] px-2.5 py-1.5 rounded-lg text-xs font-semibold transition border ${
                  item === safePage
                    ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white border-purple-500 shadow shadow-purple-600/25'
                    : 'bg-[#181E30] text-slate-300 border-slate-700/80 hover:text-white hover:border-purple-500/60'
                }`}
              >
                {item}
              </button>
            )
          )}

          <button
            type="button"
            onClick={() => onPageChange(safePage + 1)}
            disabled={safePage >= safeTotalPages}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#181E30] border border-slate-700 text-slate-300 hover:text-white hover:border-purple-500/60 disabled:opacity-40 disabled:pointer-events-none transition font-semibold"
          >
            <span>Next</span>
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
    </div>
  );
});
