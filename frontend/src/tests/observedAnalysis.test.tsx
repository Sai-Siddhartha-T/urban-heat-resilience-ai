import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ObservedAnalysisPage } from '../pages/ObservedAnalysisPage';
import type { WorkspaceResponse } from '../types';

const response = vi.hoisted(() => ({ data: undefined as unknown }));
vi.mock('@tanstack/react-query', () => ({ useMutation: () => ({}), useQuery: (options: { queryKey: string[] }) => ({ data: options.queryKey[0] === 'observations' ? response.data : undefined, isLoading: false }) }));
vi.mock('../components/ObservedMap', () => ({ ObservedMap: () => <div>Geographic observation map</div> }));
vi.mock('../pages/EvidenceWorkspacePage', () => ({ EvidenceWorkspacePage: () => <div>Source provenance</div> }));

describe('observed analytical navigation', () => {
  it('keeps missing-city prediction explicit without demo or model results', () => {
    response.data = undefined;
    const workspace = { analysis: { status: 'unavailable', reason: 'No verified observations' } } as WorkspaceResponse;
    const html = renderToStaticMarkup(<ObservedAnalysisPage city="Hyderabad" page="prediction" workspace={workspace} onOpenData={vi.fn()} />);
    expect(html).toContain('Heat prediction');
    expect(html).toContain('No verified observations for Hyderabad');
    expect(html).not.toContain('Geographic observation map');
  });

  it('renders verified observations while keeping optimization blocked', () => {
    response.data = { product_id: 'cached', scope: 'Recorded core experiment AOI', period: ['2025-05-01', '2025-05-31'],
      statistics: { mean: 40, min: 30, max: 50, count: 8 }, coverage_pct: 80, hotspot_area_km2: 1,
      scene_count: 3, latest_valid_acquisition: '2025-05-15', history: [], layers: [], drivers: [],
      hotspots: { features: [] }, hotspot_threshold_c: 42, histogram: [], limitations: ['Not citywide'],
      blockers: { optimizer: 'Verified land availability and water inputs are missing.' } };
    const workspace = { analysis: { status: 'available' } } as WorkspaceResponse;
    const html = renderToStaticMarkup(<ObservedAnalysisPage city="Ahmedabad" page="optimizer" workspace={workspace} onOpenData={vi.fn()} />);
    expect(html).toContain('Geographic observation map');
    expect(html).toContain('Verified land availability and water inputs are missing.');
    expect(html).toContain('40.00 °C');
    expect(html).toContain('Download observed analysis JSON');
  });
});

import { PAGES, PAGE_MAP } from '../lib/constants';
import { StudyPanel } from '../components/StudyPanel';

it('resolves every sidebar title and slug to the same page', () => {
  for (const page of PAGES) {
    expect(PAGE_MAP[page.title]?.slug).toBe(page.slug);
    expect(PAGE_MAP[page.slug]?.slug).toBe(page.slug);
  }
});

it('withholds weaker seasonal forecasts', () => {
  const study = {residents:10,exposed:1,older:0,sites:[],model:{window:'March–May',train:800,test:200,mae:2,baseline:1,p90:3,forecast:null,shap:{}}};
  const html = renderToStaticMarkup(<StudyPanel study={study} page="prediction" product="sample" />);
  expect(html).toContain('estimate withheld');
  expect(html).not.toContain('temperature estimate ·');
});
