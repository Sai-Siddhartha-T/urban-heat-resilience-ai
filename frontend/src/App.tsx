import React, { useState, useEffect } from "react";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import type { City, ZoneFeature, ZoneProperties } from "./types";
import { heatService, dataService } from "./services";
import { useHashRouter } from "./hooks/useHashRouter";
import { Sidebar, Topbar } from "./components/layout";
import { EarthBackground3D } from "./components/background/EarthBackground3D";
import { SystemStatusDrawer } from "./components/layout/SystemStatusDrawer";
import { Pending } from "./components/common/Pending";
import { NoAnalysisState } from "./components/common/NoAnalysisState";
import { DataDialog } from "./components/modals/DataDialog";
import { evidenceService } from "./services/evidenceService";
import { ObservedAnalysisPage } from "./pages/ObservedAnalysisPage";
import { StateCityWorkspacePage } from "./pages/StateCityWorkspacePage";
import {
  OverviewPage, MapPage, PredictionsPage, EnvironmentalPage, ExplainPage, RiskPage,
  SimulatorPage, OptimizerPage, AssistantPage, ReportsPage, ZoneComparePage,
} from "./pages";

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } },
});

function isDemoModeStored(): boolean {
  try {
    return typeof window !== "undefined" &&
      window.sessionStorage.getItem("heatwise-mode") === "demo";
  } catch {
    return false;
  }
}

function HeatwiseApp() {
  const { page, city, zoneId, layer, navigate, setCity, setLayer } = useHashRouter();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' });
  }, [page, city]);
  const [showData, setShowData] = useState(false);
  const [notification, setNotification] = useState<string | null>(null);
  const [selectedZone, setSelectedZone] = useState<ZoneProperties | null>(null);
  const [isDemoMode, setIsDemoMode] = useState(isDemoModeStored);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileOpen, setIsMobileOpen] = useState(false);

  const notify = (msg: string) => {
    setNotification(msg);
    setTimeout(() => setNotification(null), 4000);
  };

  const health = useQuery({ queryKey: ["health"], queryFn: heatService.getHealth });
  const status = useQuery({ queryKey: ["status"], queryFn: dataService.getDataStatus, enabled: isDemoMode });
  const isCoreLandsatCity = city === "Ahmedabad" || city === "Delhi" || city === "Hyderabad";
  const evidenceWorkspace = useQuery({
    queryKey: ["evidence-workspace", city],
    queryFn: () => evidenceService.getWorkspace(city),
    enabled: !isDemoMode && isCoreLandsatCity,
  });
  const analysisEnabled = isDemoMode;
  const overview = useQuery({
    queryKey: ["overview", city],
    queryFn: () => heatService.getOverview(city),
    enabled: analysisEnabled,
  });
  const data = useQuery({
    queryKey: ["map", city],
    queryFn: () => heatService.getHeatMap(city),
    enabled: analysisEnabled,
  });

  // Synchronize selectedZone whenever features load, city changes, or route.zoneId changes
  useEffect(() => {
    if (data.data?.features?.length) {
      const targetId = zoneId || selectedZone?.id;
      const match = data.data.features.find(
        (f: ZoneFeature) => f.properties.id === targetId,
      );
      setSelectedZone(match ? match.properties : data.data.features[0].properties);
    }
  }, [data.data, city, zoneId]);

  // Ensure activeZone always belongs to the currently active city's feature set
  const activeZone =
    (selectedZone && data.data?.features?.some((f: ZoneFeature) => f.properties.id === selectedZone.id))
      ? selectedZone
      : data.data?.features?.[0]?.properties;
  const handleSelectZone = (zone: ZoneProperties) => {
    setSelectedZone(zone);
    if (zone.id !== zoneId) {
      navigate({ zoneId: zone.id });
    }
  };

  const exitDemoMode = () => {
    try {
      if (typeof window !== "undefined") {
        window.sessionStorage.removeItem("heatwise-mode");
      }
    } catch {
      // Session storage may be unavailable in restricted browser contexts.
    }
    setIsDemoMode(false);
    void queryClient.invalidateQueries();
  };

  return (
    <>
      <EarthBackground3D />
      <div className="layout" style={{ position: "relative", zIndex: 1 }}>
      <Sidebar
        currentPage={page}
        onNavigate={navigate}
        city={city}
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        isMobileOpen={isMobileOpen}
        onCloseMobile={() => setIsMobileOpen(false)}
      />
      <div className={`main ${isSidebarCollapsed ? "sidebar-collapsed" : "sidebar-expanded"}`}>
        <Topbar
          city={city}
          onCityChange={(c: City) => setCity(c)}
          onOpenData={() => setShowData(true)}
          databaseStatus={health.data?.database}
          isSynthetic={Boolean(data.data?.metadata?.isSynthetic ?? data.data?.metadata?.synthetic)}
          onNavigate={navigate}
          onSelectZone={(zId) => navigate({ zoneId: zId })}
          onSelectLayer={(l) => setLayer(l)}
          zones={data.data?.features}
          onToggleSidebar={() => {
            if (typeof window !== "undefined" && window.innerWidth < 768) {
              setIsMobileOpen((prev) => !prev);
            } else {
              setIsSidebarCollapsed((prev) => !prev);
            }
          }}
          isSidebarCollapsed={isSidebarCollapsed}
        />
        {isDemoMode && (
          <div
            role="status"
            aria-live="polite"
            style={{
              alignItems: "center",
              background: "rgba(199, 107, 61, 0.14)",
              border: "1px solid rgba(199, 107, 61, 0.45)",
              borderRadius: 6,
              color: "#FCF4EA",
              display: "flex",
              gap: 12,
              justifyContent: "space-between",
              margin: "12px 24px 0",
              padding: "10px 14px",
              fontSize: "12.5px",
            }}
          >
            <span>
              <strong style={{ color: "#C76B3D", letterSpacing: "0.04em", textTransform: "uppercase", marginRight: 8 }}>
                Demo Mode Active
              </strong>
              Analysis uses synthetic demonstration data — not live or observed satellite acquisitions.
            </span>
            <button
              type="button"
              onClick={exitDemoMode}
              style={{
                background: "#202A34",
                border: "1px solid rgba(146, 155, 166, 0.3)",
                borderRadius: 4,
                color: "#FCF4EA",
                flexShrink: 0,
                fontWeight: 600,
                padding: "6px 12px",
                fontSize: "12px",
              }}
            >
              Exit demo mode
            </button>
          </div>
        )}
        {notification && <div className="toast-notification">{notification}</div>}

        <main className="content">
          {isDemoMode ? (
            overview.isError || data.isError ? (
              <NoAnalysisState
                onOpenData={() => setShowData(true)}
                message={
                  overview.error instanceof Error
                    ? overview.error.message
                    : data.error instanceof Error
                      ? data.error.message
                      : undefined
                }
              />
            ) : !overview.data || !data.data || !activeZone ? (
              <Pending message={`Loading spatial intelligence for ${city}…`} />
            ) : (
              <>
                {page === "overview" && <OverviewPage city={city} overview={overview.data} data={data.data} selected={activeZone} onSelect={handleSelectZone} layer={layer} onLayer={setLayer} navigate={navigate} />}
                {page === "map" && <MapPage city={city} data={data.data} overview={overview.data} selected={activeZone} onSelect={handleSelectZone} layer={layer} onLayer={setLayer} navigate={navigate} />}
                {page === "compare" && <ZoneComparePage key={city} city={city} data={data.data} selected={activeZone} onSelect={handleSelectZone} navigate={navigate} notify={notify} />}
                {(page === "prediction" || page === "heat") && <PredictionsPage city={city} data={data.data} overview={overview.data} notify={notify} onOpenDataDialog={() => setShowData(true)} />}
                {page === "environmental" && <EnvironmentalPage city={city} onOpenDataDialog={() => setShowData(true)} />}
                {page === "explain" && <ExplainPage city={city} data={data.data} selected={activeZone} onSelect={handleSelectZone} overview={overview.data} />}
                {page === "risk" && <RiskPage city={city} data={data.data} selected={activeZone} onSelect={handleSelectZone} />}
                {page === "simulator" && <SimulatorPage city={city} data={data.data} selected={activeZone} onSelect={handleSelectZone} notify={notify} />}
                {page === "optimizer" && <OptimizerPage city={city} overview={overview.data} notify={notify} />}
                {page === "assistant" && <AssistantPage city={city} data={data.data} selected={activeZone} onSelect={handleSelectZone} navigate={navigate} />}
                {page === "reports" && <ReportsPage city={city} overview={overview.data} status={status.data} notify={notify} />}
              </>
            )
          ) : (
            <>
              <StateCityWorkspacePage key={city} city={city} page={page} />
              {isCoreLandsatCity && page !== "simulator" && page !== "explain" && page !== "prediction" && page !== "heat" && (
                <section style={{ marginTop: 18 }}>
                  <h3 style={{ margin: "0 0 10px", fontWeight: 700, padding: "10px 14px", background: "rgba(16, 48, 96, 0.34)", borderRadius: 10, border: "1px solid rgba(96, 165, 250, 0.28)" }}>
                    {city} · Cached 30m Landsat 8/9 Observed Raster &amp; Ward Reference Study
                  </h3>
                  <div style={{ marginTop: 12 }}>
                    {evidenceWorkspace.isError ? (
                      <NoAnalysisState onOpenData={() => setShowData(true)} message={evidenceWorkspace.error.message} />
                    ) : (
                      <ObservedAnalysisPage
                        key={`${city}-landsat`}
                        city={city}
                        page={page}
                        workspace={evidenceWorkspace.data}
                        onOpenData={() => setShowData(true)}
                        onSelectCity={(c: City) => setCity(c)}
                      />
                    )}
                  </div>
                </section>
              )}
            </>
          )}
        </main>
      </div>

      {showData && (
        <DataDialog
          city={city}
          close={() => setShowData(false)}
          notify={notify}
          onDemoMode={() => setIsDemoMode(true)}
        />
      )}
      <SystemStatusDrawer />
    </div>
    </>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <HeatwiseApp />
    </QueryClientProvider>
  );
}
