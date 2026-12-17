import React, { useState, useEffect } from "react";
import { Database, Search, Menu } from "lucide-react";
import type { City, MapLayer, ZoneFeature } from "../../types";
import { SyntheticWarningBadge } from "../common/SyntheticWarningBadge";
import { CommandBar } from "./CommandBar";

export interface TopbarProps {
  city: City | string;
  onCityChange: (city: City) => void;
  onOpenData: () => void;
  databaseStatus?: string;
  className?: string;
  isSynthetic?: boolean;
  onNavigate?: (page: string) => void;
  onSelectZone?: (zoneId: string) => void;
  onSelectLayer?: (layer: MapLayer) => void;
  zones?: ZoneFeature[];
  onToggleSidebar?: () => void;
  isSidebarCollapsed?: boolean;
}

const CITIES: City[] = ["Ahmedabad", "Delhi", "Hyderabad"];

const ALL_INDIA_STATE_CITIES: { city: string; state: string }[] = [
  { city: "Ahmedabad", state: "Gujarat (Landsat Ready)" },
  { city: "Delhi", state: "NCT of Delhi (Landsat Ready)" },
  { city: "Hyderabad", state: "Telangana (Landsat Ready)" },
  { city: "Mumbai", state: "Maharashtra" },
  { city: "Bengaluru", state: "Karnataka" },
  { city: "Chennai", state: "Tamil Nadu" },
  { city: "Kolkata", state: "West Bengal" },
  { city: "Jaipur", state: "Rajasthan" },
  { city: "Lucknow", state: "Uttar Pradesh" },
  { city: "Bhopal", state: "Madhya Pradesh" },
  { city: "Patna", state: "Bihar" },
  { city: "Bhubaneswar", state: "Odisha" },
  { city: "Guwahati", state: "Assam" },
  { city: "Kochi", state: "Kerala" },
  { city: "Chandigarh", state: "Chandigarh" },
  { city: "Gurugram", state: "Haryana" },
  { city: "Ludhiana", state: "Punjab" },
  { city: "Dehradun", state: "Uttarakhand" },
  { city: "Shimla", state: "Himachal Pradesh" },
  { city: "Srinagar", state: "Jammu & Kashmir" },
  { city: "Leh", state: "Ladakh" },
  { city: "Raipur", state: "Chhattisgarh" },
  { city: "Ranchi", state: "Jharkhand" },
  { city: "Vijayawada", state: "Andhra Pradesh" },
  { city: "Panaji", state: "Goa" },
  { city: "Daman", state: "DNH & Daman & Diu" },
  { city: "Puducherry", state: "Puducherry" },
  { city: "Sri Vijaya Puram", state: "Andaman & Nicobar" },
  { city: "Kavaratti", state: "Lakshadweep" },
  { city: "Gangtok", state: "Sikkim" },
  { city: "Shillong", state: "Meghalaya" },
  { city: "Imphal", state: "Manipur" },
  { city: "Aizawl", state: "Mizoram" },
  { city: "Kohima", state: "Nagaland" },
  { city: "Agartala", state: "Tripura" },
  { city: "Itanagar", state: "Arunachal Pradesh" },
];

export function Topbar({
  city,
  onCityChange,
  onOpenData,
  databaseStatus = "sqlite",
  className = "",
  isSynthetic = false,
  onNavigate,
  onSelectZone,
  onSelectLayer,
  zones,
  onToggleSidebar,
}: TopbarProps) {
  const [commandOpen, setCommandOpen] = useState(false);

  // Global Ctrl+K / Cmd+K listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <>
      <header className={`topbar ${className}`.trim()}>
        <div className="topbar-left">
          {onToggleSidebar && (
            <button
              type="button"
              className="topbar-menu-btn"
              onClick={onToggleSidebar}
              title="Toggle sidebar navigation"
              aria-label="Toggle navigation menu"
            >
              <Menu size={18} />
            </button>
          )}

          {/* Quick city switcher */}
          <div className="city-picker" role="tablist" aria-label="City Selector">
            {CITIES.map((c) => (
              <button
                key={c}
                type="button"
                className={`city-tab ${city === c ? "active" : ""}`}
                onClick={() => onCityChange(c)}
                role="tab"
                aria-selected={city === c}
              >
                {c}
              </button>
            ))}
          </div>
          <select
            aria-label="Select any Indian State or UT main city"
            value={city}
            onChange={(e) => onCityChange(e.target.value as City)}
            style={{
              background: "#151D26",
              border: "1px solid rgba(146, 155, 166, 0.28)",
              borderRadius: 6,
              color: "#FCF4EA",
              fontSize: 12,
              padding: "5px 8px",
              maxWidth: 195,
            }}
          >
            {ALL_INDIA_STATE_CITIES.map((item) => (
              <option key={item.city} value={item.city}>
                {item.city} — {item.state}
              </option>
            ))}
          </select>
        </div>

        {/* Center Omni-Search Command Trigger */}
        <div className="topbar-center">
          <button
            type="button"
            className="command-trigger-btn"
            onClick={() => setCommandOpen(true)}
            title="Omni-search views, cities, zones, layers (Ctrl+K)"
          >
            <Search size={14} className="command-trigger-icon" />
            <span className="command-trigger-text">
              Quick search or jump to view…
            </span>
            <kbd className="command-trigger-kbd">⌘K / Ctrl+K</kbd>
          </button>
        </div>

        {/* Right Actions */}
        <div className="topbar-actions">
          {isSynthetic && <SyntheticWarningBadge isSynthetic={isSynthetic} />}

          <button
            type="button"
            className="top-btn"
            onClick={onOpenData}
            title="Open Data Ingestion and Catalog"
          >
            <Database size={14} />
            <span>Data sources</span>
          </button>

          <span
            className={`status-pill ${
              databaseStatus.toLowerCase().includes("sqlite") ||
              databaseStatus.toLowerCase().includes("postgis") ||
              databaseStatus.toLowerCase().includes("ok")
                ? "ok"
                : "warn"
            }`}
            title={`Database backend: ${databaseStatus}`}
          >
            <span className="dot" />
            {databaseStatus || "offline"}
          </span>
        </div>
      </header>

      {/* Omni-Search Command Palette */}
      <CommandBar
        isOpen={commandOpen}
        onClose={() => setCommandOpen(false)}
        city={city as City}
        onCityChange={onCityChange}
        onNavigate={onNavigate || (() => {})}
        onSelectZone={onSelectZone}
        onSelectLayer={onSelectLayer}
        zones={zones}
      />
    </>
  );
}
