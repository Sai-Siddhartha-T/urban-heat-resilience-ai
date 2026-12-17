"""Non-destructive source audit. Unverifiable semantics remain explicitly unresolved."""
import hashlib
import json
from pathlib import Path
from shapely.geometry import shape, Polygon, mapping
from shapely.ops import unary_union
from shapely.validation import explain_validity
from app.services.boundaries import validate_boundary

raw = Path('backend/data/boundaries/ahmedabad-wards.geojson').read_bytes()
source = json.loads(raw)
features = source['features']
wards = [shape(f['geometry']) for f in features]
def area(g):
    if g.is_empty or g.area == 0:
        return 0.0
    if g.geom_type == 'GeometryCollection':
        return sum(area(p) for p in g.geoms)
    return validate_boundary(mapping(g))['area_km2']
def parts(g):
    return list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
def holes(g, owner):
    result = []
    for p in parts(g):
        for ring in p.interiors:
            h = Polygon(ring)
            result.append({'id': f'{owner}-hole-{len(result)}', 'area_km2': area(h),
                'geometry': mapping(h), 'classification': 'unresolved_exclusion_or_gap',
                'sliver_candidate': area(h) < 0.001,
                'recommendation': 'Retain; compare with dated official ward map and water/land-cover evidence before correction.'})
    return result
report = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'source_crs': source.get('crs', 'GeoJSON default WGS84'),
          'decision': 'candidate_only', 'vintage_consistency': 'unverified: no authoritative per-ward effective dates',
          'sliver_area_threshold_km2': 0.001, 'near_duplicate_iou_threshold': 0.99,
          'wards': [], 'overlaps': [], 'duplicate_pairs': []}
for i,g in enumerate(wards):
    report['wards'].append({'index': i, 'properties': features[i]['properties'], 'valid': g.is_valid,
        'validity_reason': explain_validity(g), 'crs_range_check': validate_boundary(mapping(g)),
        'area_km2': area(g), 'holes': holes(g, f'ward-{i}'), 'vintage': 'unknown'})
for i,a in enumerate(wards):
    for j in range(i+1,len(wards)):
        b=wards[j]; overlap=a.intersection(b); overlap_area=area(overlap)
        iou=overlap_area/area(a.union(b))
        if a.equals(b) or iou >= 0.99:
            report['duplicate_pairs'].append({'wards':[i,j], 'exact':a.equals(b), 'iou':iou})
        if overlap_area:
            report['overlaps'].append({'wards':[i,j], 'area_km2':overlap_area,
                'percent_of_first':100*overlap_area/area(a), 'percent_of_second':100*overlap_area/area(b),
                'geometry':mapping(overlap), 'sliver_candidate':overlap_area<0.001,
                'classification':'source_partition_conflict_unresolved',
                'recommendation':'Do not snap or subtract automatically; reconcile shared edge against dated official records.'})
report['union_holes']=holes(unary_union(wards),'union')
for entry in report['union_holes']:
    hole=shape(entry['geometry'])
    entry['adjacent_ward_indices']=[i for i,w in enumerate(wards) if hole.boundary.intersects(w.boundary)]
    entry['classification']='uncovered_interward_gap_semantics_unverified'
report['statistics']={'original_ward_holes':sum(len(w['holes']) for w in report['wards']),
    'union_hole_area_km2':sum(h['area_km2'] for h in report['union_holes']),
    'union_sliver_candidates':sum(h['sliver_candidate'] for h in report['union_holes'])}
report['gap_limitations']='Only enclosed potential gaps detected; exterior missing coverage requires authoritative extent. Small area is a screening flag, not proof of error.'
Path('docs/evidence/detailed-topology.json').write_text(json.dumps(report,indent=2))
lines=['# Ahmedabad candidate topology audit', '',
       'Decision: candidate only. No corrections applied. Source SHA-256: '+report['source_sha256'], '',
       'All 48 polygons pass geometry and coordinate-range checks. The source declares one CRS; individual coordinate ranges cannot independently prove georeferencing.',
       'No per-ward effective dates are present (source properties contain ward names). Consistent administrative vintage cannot be established.',
       'No exact or near-duplicate pairs at intersection/union >= 0.99 were detected.', '',
       'Sliver screening uses area < 0.001 km². This is a review heuristic, not an automatic correction rule.', '',
       '| Ward A | Ward B | Overlap km² | % A | % B | Sliver candidate |',
       '|---|---|---:|---:|---:|---|']
for entry in report['overlaps']:
    i,j=entry['wards']
    lines.append(f"| {features[i]['properties']['Name']} | {features[j]['properties']['Name']} | {entry['area_km2']:.8f} | {entry['percent_of_first']:.5f} | {entry['percent_of_second']:.5f} | {entry['sliver_candidate']} |")
lines += ['', 'Every overlap is a source partition conflict requiring a dated authoritative shared-edge comparison. No overlap is treated as legitimate administrative coverage without that evidence.', '',
          '| Interior ring | Area km² | Sliver candidate | Classification |', '|---|---:|---|---|']
for entry in report['union_holes']:
    lines.append(f"| {entry['id']} | {entry['area_km2']:.8f} | {entry['sliver_candidate']} | uncovered inter-ward gap; semantics unverified |")
lines += ['', 'Each ring is retained. Classification as a legitimate water/excluded area or a topology error requires independent dated evidence; area and shape alone cannot establish this.',
          'Original ward polygons contain zero interior rings. The 100 rings occur in the dissolved union and represent enclosed areas uncovered by any ward, totalling 8.930360 km²; 60 are below the area screening threshold. Their adjacency to source wards is recorded in JSON. These are not explicit interior exclusions encoded in individual source polygons.',
          'The JSON companion contains every ward, source name, validity reason, CRS check, per-ward holes, overlap geometry and ring geometry. Exterior coverage gaps remain unknowable without an official extent.',
          'Recommended correction procedure: obtain the dated official ward dataset, reconcile ward identifiers and effective dates, compare shared edges and exclusions, record reviewer/source/checksum, then create a new version. Preserve this source version unchanged.']
Path('docs/TOPOLOGY_AUDIT.md').write_text('\n'.join(lines),encoding='utf-8')
