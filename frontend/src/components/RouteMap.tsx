import { useEffect, useRef } from 'react';
import L from 'leaflet';
import type { RouteBriefingResponse } from '../types/fogguard';
import { RISK_COLORS } from './RiskBadge';

export function RouteMap({
  briefing,
  height = 420,
}: {
  briefing: RouteBriefingResponse;
  height?: number;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [28.0, 77.5],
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

    briefing.segments.forEach((seg) => {
      const isUnavailable = seg.source === 'unavailable';
      const color = isUnavailable ? '#64748b' : RISK_COLORS[seg.risk_category] || '#4a9eff';
      const latlngs = seg.coordinates as L.LatLngExpression[];
      latlngs.forEach((pt) => boundsPoints.push(pt));

      // Subtle casing for legibility
      L.polyline(latlngs, {
        color: '#0b111b',
        weight: 9,
        opacity: 0.7,
        lineCap: 'round',
        lineJoin: 'round',
      }).addTo(group);

      const line = L.polyline(latlngs, {
        color,
        weight: 5,
        opacity: 0.95,
        lineCap: 'round',
        lineJoin: 'round',
        dashArray: briefing.geometry_source === 'straight_line_fallback' || isUnavailable ? '7 8' : undefined,
      }).addTo(group);

      const visText = seg.min_visibility_m != null ? `${seg.min_visibility_m.toFixed(0)} m` : 'Unavailable';
      line.bindTooltip(
        `<div style="font-family:IBM Plex Sans,sans-serif;font-size:12px;">
          <strong>${seg.label}</strong><br/>
          ${
            isUnavailable
              ? 'Weather unavailable for this stretch'
              : `Stretch risk: ${seg.risk_category.toUpperCase()} (${seg.risk_score.toFixed(0)}/100) · Min vis: ${visText}`
          }
        </div>`,
        { sticky: true }
      );
    });

    briefing.waypoints.forEach((wp) => {
      const isUnavailable = wp.assessment.source === 'unavailable';
      const color = isUnavailable ? '#64748b' : RISK_COLORS[wp.assessment.category] || '#4a9eff';
      const isEndpoint = wp.index === 0 || wp.index === briefing.waypoints.length - 1;
      const visText =
        wp.assessment.observation.visibility_m != null
          ? `${wp.assessment.observation.visibility_m.toFixed(0)} m`
          : 'Unavailable';

      const marker = L.circleMarker([wp.latitude, wp.longitude], {
        radius: isEndpoint ? 8 : 6,
        fillColor: color,
        color: '#f8fafc',
        weight: isEndpoint ? 2.5 : 1.75,
        fillOpacity: 1,
      }).addTo(group);

      marker.bindPopup(
        `<div style="min-width:190px;">
          <div style="font-weight:600;font-size:13px;color:#f1f5f9;">${wp.label}</div>
          <div style="font-size:11px;color:#94a3b8;margin-top:2px;">${wp.distance_from_origin_km.toFixed(0)} km from origin</div>
          <div style="margin-top:8px;display:flex;justify-content:space-between;font-size:12px;">
            <span style="color:#94a3b8;">Risk index</span>
            <span style="font-family:IBM Plex Mono,monospace;color:${color};font-weight:500;">${
              isUnavailable ? 'Unavailable' : `${wp.assessment.score.toFixed(0)}/100`
            }</span>
          </div>
          <div style="margin-top:3px;display:flex;justify-content:space-between;font-size:12px;">
            <span style="color:#94a3b8;">Visibility</span>
            <span style="font-family:IBM Plex Mono,monospace;color:#f1f5f9;">${visText}</span>
          </div>
          <div style="margin-top:3px;display:flex;justify-content:space-between;font-size:12px;">
            <span style="color:#94a3b8;">Humidity</span>
            <span style="font-family:IBM Plex Mono,monospace;color:#f1f5f9;">${
              wp.assessment.observation.relative_humidity_pct != null
                ? `${wp.assessment.observation.relative_humidity_pct.toFixed(0)}%`
                : '—'
            }</span>
          </div>
        </div>`
      );
    });

    if (boundsPoints.length > 0) {
      map.fitBounds(L.latLngBounds(boundsPoints), { padding: [36, 36] });
    }
  }, [briefing]);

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
