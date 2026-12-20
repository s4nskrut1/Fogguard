import { useEffect, useRef } from 'react';
import L from 'leaflet';
import type { CorridorSnapshot } from '../types/fogguard';
import { RISK_COLORS } from './RiskBadge';

export function RiskMap({
  corridors,
  selectedId,
  onSelect,
  height = 420,
}: {
  corridors: CorridorSnapshot[];
  selectedId: string | null;
  onSelect: (corridorId: string) => void;
  height?: number;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const fitOnceRef = useRef(false);
  const lastCenteredIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [28.25, 77.65],
      zoom: 7,
      zoomControl: true,
      scrollWheelZoom: true,
    });

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();
    const boundsPoints: L.LatLngExpression[] = [];

    corridors.forEach((snap) => {
      const { corridor, assessment } = snap;
      const isUnavailable = assessment.source === 'unavailable';
      const color = isUnavailable ? '#64748b' : RISK_COLORS[assessment.category] || '#4a9eff';
      const isSelected = corridor.corridor_id === selectedId;
      const latlngs = corridor.coordinates as L.LatLngExpression[];
      latlngs.forEach((pt) => boundsPoints.push(pt));

      const isPointOnly = corridor.is_custom || latlngs.length === 1;
      if (!isPointOnly) {
        // Subtle under-stroke for contrast on dark basemap
        if (isSelected) {
          L.polyline(latlngs, {
            color: '#f8fafc',
            weight: 10,
            opacity: 0.28,
            lineCap: 'round',
            lineJoin: 'round',
          }).addTo(group);
        }

        const line = L.polyline(latlngs, {
          color,
          weight: isSelected ? 6 : 4,
          opacity: isSelected ? 1 : 0.9,
          lineCap: 'round',
          lineJoin: 'round',
          dashArray: isUnavailable ? '6 8' : undefined,
        }).addTo(group);

        const visTextLine =
          assessment.observation.visibility_m != null
            ? `${assessment.observation.visibility_m.toFixed(0)} m`
            : 'Unavailable';

        line.bindTooltip(
          `<div style="font-family:IBM Plex Sans,sans-serif;font-size:12px;">
            <strong>${corridor.highway_code}</strong> · ${corridor.name}<br/>
            ${
              isUnavailable
                ? 'No weather data yet (sync or load demo)'
                : `Risk: ${assessment.category.toUpperCase()} (${assessment.score.toFixed(0)}/100) · Vis: ${visTextLine}`
            }
          </div>`,
          { sticky: true }
        );
        line.on('click', () => onSelect(corridor.corridor_id));
      }

      const visText =
        assessment.observation.visibility_m != null
          ? `${assessment.observation.visibility_m.toFixed(0)} m`
          : 'Unavailable';

      const marker = L.circleMarker([corridor.center_lat, corridor.center_lon], {
        radius: isPointOnly ? (isSelected ? 10 : 8) : isSelected ? 8 : 6,
        fillColor: color,
        color: isSelected ? '#f8fafc' : '#0b111b',
        weight: isPointOnly ? 2.5 : 2,
        fillOpacity: 0.95,
      }).addTo(group);

      marker.bindPopup(
        `<div style="min-width:190px;">
          <div style="font-weight:600;font-size:13px;color:#f1f5f9;">${corridor.name}</div>
          <div style="font-size:11px;color:#94a3b8;margin-top:2px;">${corridor.region} · ${corridor.length_km} km</div>
          <div style="margin-top:8px;display:flex;justify-content:space-between;font-size:12px;">
            <span style="color:#94a3b8;">Risk index</span>
            <span style="font-family:IBM Plex Mono,monospace;color:${color};font-weight:500;">${assessment.score.toFixed(0)}/100 (${assessment.category})</span>
          </div>
          <div style="margin-top:3px;display:flex;justify-content:space-between;font-size:12px;">
            <span style="color:#94a3b8;">Visibility</span>
            <span style="font-family:IBM Plex Mono,monospace;color:#f1f5f9;">${visText}</span>
          </div>
          <div style="margin-top:3px;display:flex;justify-content:space-between;font-size:12px;">
            <span style="color:#94a3b8;">Source</span>
            <span style="font-family:IBM Plex Mono,monospace;color:#cbd5e1;">${assessment.source}</span>
          </div>
        </div>`
      );
      marker.on('click', () => onSelect(corridor.corridor_id));
    });

    if (boundsPoints.length > 0 && !fitOnceRef.current) {
      map.fitBounds(L.latLngBounds(boundsPoints), { padding: [36, 36] });
      fitOnceRef.current = true;
    }
  }, [corridors, selectedId, onSelect]);

  // Gently pan/zoom when the user switches to a custom pinned location
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedId || lastCenteredIdRef.current === selectedId) return;
    const snap = corridors.find((c) => c.corridor.corridor_id === selectedId);
    if (snap && snap.corridor.is_custom) {
      map.setView([snap.corridor.center_lat, snap.corridor.center_lon], Math.max(map.getZoom(), 9), {
        animate: true,
      });
      lastCenteredIdRef.current = selectedId;
    } else if (snap) {
      lastCenteredIdRef.current = selectedId;
    }
  }, [selectedId, corridors]);

  return (
    <div className="relative overflow-hidden rounded-xl border border-hairline bg-panel">
      <div ref={containerRef} style={{ height, width: '100%' }} className="z-0" />
      <div className="pointer-events-none absolute bottom-3 left-3 z-[400] flex flex-wrap items-center gap-3 rounded-lg border border-hairline bg-canvas/90 px-3 py-1.5 text-[11px] text-slate-300 backdrop-blur-sm">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-emerald-500" /> Low
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-yellow-400" /> Moderate
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-orange-500" /> High
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-red-500" /> Critical
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-slate-500" /> No data
        </span>
      </div>
    </div>
  );
}
