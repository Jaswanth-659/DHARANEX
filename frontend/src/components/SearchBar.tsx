import React from "react";
import type { ArchiveBucket, SearchResultItem } from "../types/graph";

interface SearchBarProps {
  query: string;
  archive: ArchiveBucket;
  results: SearchResultItem[];
  loading: boolean;
  onQueryChange: (q: string) => void;
  onArchiveChange: (bucket: ArchiveBucket) => void;
  onSearchSubmit: () => void;
  onSelectResult: (item: SearchResultItem) => void;
}

export const SearchBar: React.FC<SearchBarProps> = ({
  query,
  archive,
  results,
  loading,
  onQueryChange,
  onArchiveChange,
  onSearchSubmit,
  onSelectResult,
}) => {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8, flex: 1, maxWidth: 680 }}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSearchSubmit();
        }}
        style={{ display: "flex", gap: 8, flexWrap: "wrap" }}
      >
        <input
          aria-label="Search legal entities"
          placeholder="Search judgments, Acts, sections, legal principles..."
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          style={{ flex: 1, minWidth: 220 }}
        />
        <select
          aria-label="Archive scope"
          value={archive}
          onChange={(e) => onArchiveChange(e.target.value as ArchiveBucket)}
        >
          <option value="ALL">All Archives</option>
          <option value="MAIN_ARCHIVE">Main Legal Archive</option>
          <option value="HISTORICAL_ARCHIVE">Historical / Old-Law Archive</option>
        </select>
        <button type="submit" className="btn-primary" disabled={loading}>
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      {results.length > 0 && (
        <div
          className="panel-card"
          role="list"
          aria-label="Search results"
          style={{ maxHeight: 160, overflowY: "auto", padding: 6 }}
        >
          {results.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectResult(item)}
              style={{
                width: "100%",
                textAlign: "left",
                marginBottom: 4,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 8,
              }}
            >
              <span>
                <strong>{item.label}</strong>{" "}
                <span style={{ color: "var(--text-muted)", fontSize: 12 }}>
                  ({item.node_type ?? "ENTITY"})
                </span>
              </span>
              <span style={{ display: "flex", gap: 4 }}>
                {item.has_historical_law_indicator && (
                  <span className="badge badge-historical">Historical Law</span>
                )}
                <span className="badge">{item.archive_bucket}</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
