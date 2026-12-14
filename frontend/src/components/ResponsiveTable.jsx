import React, { useId } from 'react';

export default function ResponsiveTable({ caption, columns, rows, emptyMessage = 'No records yet.' }) {
  const captionId = useId();

  if (!rows || rows.length === 0) {
    return (
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-6 text-center text-sm text-slate-400">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div tabIndex={0} role="region" aria-labelledby={captionId} className="table-wrapper">
      <table className="tm-table">
        <caption id={captionId} className="sr-only">
          {caption}
        </caption>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col" className={col.align === 'right' ? 'text-right' : ''}>
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr key={row.id || row.symbol || idx}>
              {columns.map((col, colIdx) => {
                const content = col.render ? col.render(row) : row[col.key];
                if (colIdx === 0) {
                  return (
                    <th key={col.key} scope="row">
                      {content}
                    </th>
                  );
                }
                return (
                  <td
                    key={col.key}
                    data-label={col.label}
                    className={col.align === 'right' ? 'sm:text-right' : ''}
                  >
                    {content}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
