/** The table twin of a chart, for screen readers: every value a chart draws, in words. */
type Props = { caption: string; headers: string[]; rows: (string | number)[][] };

export function ChartTable({ caption, headers, rows }: Props) {
  return (
    // A table ignores the 1px width of .sr-only and would widen the page: hide a wrapper instead.
    <div className="sr-only">
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            {headers.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
