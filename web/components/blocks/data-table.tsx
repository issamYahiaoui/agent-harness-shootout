"use client";

import { useState } from "react";

import { compareCells } from "@/lib/ink";

export interface Column {
  label: string;
  /** Right-aligned, tabular figures. */
  numeric?: boolean;
}

export interface Cell {
  text: string;
  /** What the column sorts by when the shown text is not enough ("–" for none, say). */
  sortValue?: string;
  strong?: boolean;
}

export interface Row {
  key: string;
  cells: Cell[];
}

interface Sort {
  column: number;
  down: boolean;
}

/** Sort rows by one column; the script's order is numbers by value, then names. */
export function sortRows(rows: Row[], sort: Sort | null): Row[] {
  if (!sort) return rows;
  const value = (row: Row) => {
    const cell = row.cells[sort.column];
    return cell?.sortValue ?? cell?.text ?? "";
  };
  return [...rows].sort((a, b) => compareCells(value(a), value(b), sort.down));
}

/** Rows whose text contains the filter, ignoring case. */
export function filterRows(rows: Row[], filter: string): Row[] {
  const wanted = filter.trim().toLowerCase();
  if (!wanted) return rows;
  return rows.filter((row) => row.cells.some((cell) => cell.text.toLowerCase().includes(wanted)));
}

/** Rows of records in a titled block: sort by any header, and filter when `filter` is set. */
export function DataTable({
  title,
  columns,
  rows,
  filter,
  testId,
}: {
  title: string;
  columns: Column[];
  rows: Row[];
  /** Placeholder of the filter box; no box without it. */
  filter?: string;
  testId?: string;
}) {
  const [sort, setSort] = useState<Sort | null>(null);
  const [query, setQuery] = useState("");
  const shown = sortRows(filterRows(rows, query), sort);

  return (
    <figure className="block" data-testid={testId}>
      <figcaption>
        <span>{title}</span>
        {filter && (
          <>
            <input
              className="filter"
              type="search"
              placeholder={filter}
              aria-label={filter}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
            <span className="sr" role="status">
              {query ? `${shown.length} rows shown` : ""}
            </span>
          </>
        )}
      </figcaption>
      <div className="scroll">
        <table className="data">
          <thead>
            <tr>
              {columns.map((column, index) => (
                <th
                  key={index}
                  className={column.numeric ? "num" : undefined}
                  aria-sort={
                    sort?.column === index ? (sort.down ? "descending" : "ascending") : undefined
                  }
                >
                  <button
                    type="button"
                    className="sort"
                    onClick={() =>
                      setSort({ column: index, down: sort?.column === index && !sort.down })
                    }
                  >
                    {column.label}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((row) => (
              <tr key={row.key}>
                {row.cells.map((cell, index) => (
                  <td key={index} className={columns[index]?.numeric ? "num" : undefined}>
                    {cell.strong ? <strong>{cell.text}</strong> : cell.text}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
