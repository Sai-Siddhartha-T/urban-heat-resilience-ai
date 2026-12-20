"""Product-bound explanations. Natural language can select facts but cannot supply values."""

from functools import lru_cache
import json
from app.services.boundaries import ROOT as BOUNDARIES

import hashlib
import re

import numpy as np
import rasterio
from fastapi import HTTPException
from scipy import ndimage
from rasterio.warp import transform


from app.services import observations as obs, study
from app.services.india_regions import find_india_region

NAMES = [
    "Northwest",
    "North",
    "Northeast",
    "West",
    "Centre",
    "East",
    "Southwest",
    "South",
    "Southeast",
]


def selected(city, product):
    region = find_india_region(city)
    if not region:
        raise HTTPException(404, "Unknown city")
    _, key, (payload, _, source) = obs._select(region["city"], product)
    path = obs._cache_dir() / f"{key}.tif"
    return region["city"], key, path, payload, source


@lru_cache(maxsize=6)
def aggregate(
    path, signature, aoi_text, ward_file=None, ward_field=None, ward_hash=None
):

    with rasterio.open(path) as src:
        bands, inside = obs._read(src, {"aoi": json.loads(aoi_text)})
        lst = bands["lst"]
        valid = np.isfinite(lst)
        if not valid.any():
            raise HTTPException(409, "No usable temperatures")
        med = float(np.median(lst[valid]))
        labels, n = ndimage.label(valid & (lst >= med + 2))
        regions = []
        drivers = []
        for k in ("ndvi", "ndbi"):
            if k not in bands:
                continue
            v = bands[k]
            v[~valid | (abs(v) > 1)] = np.nan
            ok = np.isfinite(v)
            x, y = v[ok], lst[ok]
            r = (
                float(np.corrcoef(x, y)[0, 1])
                if len(x) > 2 and x.std() > 0 and y.std() > 0
                else None
            )
            drivers.append(
                dict(key=k, r=r, n=len(x), mean=float(x.mean()) if len(x) else None)
            )

        def area(name, window, mask=None):
            values = lst[window]
            keep = np.isfinite(values)
            if mask is not None:
                keep &= mask
            if not keep.any():
                return
            yy, xx = np.where(keep)
            p = int(np.argmax(values[keep]))
            x, y = src.xy(yy[p] + window[0].start, xx[p] + window[1].start)
            lon, lat = transform(src.crs, "EPSG:4326", [x], [y])
            item = dict(
                name=name,
                lst=float(values[keep].mean()),
                maximum=float(values[keep].max()),
                count=int(keep.sum()),
                total=int(inside[window].sum()) if mask is None else int(mask.sum()),
                lat=lat[0],
                lon=lon[0],
            )
            for d in drivers:
                a = bands[d["key"]][window][keep]
                item[d["key"]] = float(np.nanmean(a)) if np.isfinite(a).any() else None
            regions.append(item)

        for idx, name in enumerate(NAMES):
            i, j = divmod(idx, 3)
            area(
                name,
                (
                    slice(i * src.height // 3, (i + 1) * src.height // 3),
                    slice(j * src.width // 3, (j + 1) * src.width // 3),
                ),
            )
        if n:
            boxes = ndimage.find_objects(labels)
            mx = ndimage.maximum(lst, labels, np.arange(1, n + 1))
            counts = np.bincount(labels.ravel())
            for rank, k in enumerate(
                sorted(range(n), key=lambda k: (-mx[k], -counts[k + 1]))[:25], 1
            ):
                window = boxes[k]
                area(f"Hotspot {rank}", window, labels[window] == k + 1)
        if ward_file and ward_file.is_file():
            from rasterio.features import geometry_window, geometry_mask
            from rasterio.errors import WindowError
            from rasterio.warp import transform_geom

            raw = ward_file.read_bytes()
            if hashlib.sha256(raw).hexdigest() == ward_hash:
                for feature in json.loads(raw)["features"]:
                    props = feature["properties"]
                    code = str(props[ward_field])
                    label = (
                        props.get("wardname")
                        or props.get("name")
                        or props.get("Ward_Name")
                    )
                    name = f"Ward {code}" + (
                        f" · {label}" if label and str(label) != code else ""
                    )
                    geom = transform_geom("EPSG:4326", src.crs, feature["geometry"])
                    try:
                        box = geometry_window(src, [geom])
                    except WindowError:
                        continue
                    mask = geometry_mask(
                        [geom],
                        (int(box.height), int(box.width)),
                        src.window_transform(box),
                        invert=True,
                    )
                    area(name, box.toslices(), mask & inside[box.toslices()])
        return dict(
            areas=regions,
            drivers=drivers,
            median=med,
            mean=float(lst[valid].mean()),
            coverage=100 * int(valid.sum()) / int(inside.sum()),
        )


def summary(city, product=None):

    city, key, path, payload, source = selected(city, product)
    registry = json.loads((BOUNDARIES / "municipal-sources.json").read_bytes())
    record = registry.get(city, {})
    data = aggregate(
        path,
        path.stat().st_mtime_ns,
        json.dumps(payload["aoi"]),
        BOUNDARIES / record["file"] if record else None,
        record.get("field"),
        record.get("sha256"),
    )
    latest = payload.get("latest_valid_acquisition")
    if isinstance(latest, dict):
        latest = latest.get("acquisition_date")
    with rasterio.open(path) as src:
        from app.services.lst_overlay import layout

        _, overlay = layout(src)
    return dict(
        **data,
        city=city,
        product=key,
        source=source.get("source") or payload.get("source"),
        period=payload.get("requested_period"),
        latest=latest,
        ward_source=(
            record.get("url")
            if any(x["name"].startswith("Ward ") for x in data["areas"])
            else None
        ),
        overlay=overlay["bounds"],
        stops=overlay["stops"],
        scenes=payload.get("scene_count"),
    )


def model_for(city, product):
    city, key, path, payload, _ = selected(city, product)
    if city not in {"Ahmedabad", "Hyderabad", "Delhi"}:
        return None
    context = study.context(city, key, payload, summary(city, key)["median"] + 2)
    model = context and context.get("model")
    if not model or model["forecast"] is None or model["mae"] >= model["baseline"]:
        return None
    import sklearn, shap

    src = study.ROOT / (
        city + ("-extended.tif" if city == "Hyderabad" else "-summer.tif")
    )
    return dict(
        **model,
        version=f"RF seasonal v1 · sklearn {sklearn.__version__} · SHAP {shap.__version__}",
        dataset=hashlib.sha256(src.read_bytes()).hexdigest(),
    )


def describe(data, a, b):
    delta = a["lst"] - data["mean"]
    text = f"{a['name']} averaged {a['lst']:.2f} °C at the surface, {abs(delta):.2f} °C {'above' if delta>=0 else 'below'} the study mean."
    compare = f"{a['name']} averaged {a['lst']:.2f} °C and {b['name']} {b['lst']:.2f} °C. The difference is {a['lst']-b['lst']:+.2f} °C."
    actions = []
    for d in sorted(data["drivers"], key=lambda d: abs(d["r"] or 0), reverse=True):
        k = d["key"]
        x, y = a.get(k), b.get(k)
        if x is None or d["mean"] is None:
            continue
        label = "vegetation (NDVI)" if k == "ndvi" else "built surface signal (NDBI)"
        text += (
            f" Its {label} index is {x:.3f} versus {d['mean']:.3f} across the study."
        )
        if d["r"] is not None:
            r = d["r"]
            text += (
                f" Higher values tended to coincide with {'warmer' if r>0 else 'cooler'} surfaces (r = {r:.2f})."
                if abs(r) >= 0.1
                else " The study-wide relationship is weak."
            )
        if y is not None:
            compare += f" For {label}, the values are {x:.3f} and {y:.3f} respectively."
            if (
                d["r"] is not None
                and abs(d["r"]) >= 0.1
                and (x - y) * d["r"] * (a["lst"] - b["lst"]) > 0
            ):
                compare += (
                    " This difference follows the study-wide temperature pattern."
                )
        if k == "ndvi" and x < d["mean"]:
            actions.append(
                "Vegetation is below the study average. Check shade gaps along walking routes and consider trees where soil, water and maintenance allow."
            )
        if k == "ndbi" and x > d["mean"]:
            actions.append(
                "The built surface signal is above average. Verify roofs on site before evaluating reflective cool roofs or green roofs. Check glare, structural load, drainage and irrigation. Bare soil can also raise NDBI."
            )
    if not actions:
        actions.append(
            "No clear index-based intervention stands out. Survey street shade and roof materials before choosing sites."
        )
    actions.append(
        "Protect existing water bodies where confirmed by local maps. Check water quality and humidity effects. These indices do not establish water access or a cooling benefit."
    )
    missing = [k.upper() for k in ("ndvi", "ndbi") if a.get(k) is None]
    if missing:
        text += " Missing indicators here include " + ", ".join(missing) + "."
    return dict(
        drivers=text + " These patterns cannot establish a cause.",
        compare=compare + " The indices cannot prove why the temperatures differ.",
        optimizer=" ".join(actions),
    )


def point(city, key, lat, lon):
    item = obs.inspect(city, key, lat, lon)["values"]
    if item.get("lst") is None:
        raise HTTPException(
            422, "No valid surface observation here. Choose another point."
        )
    return dict(
        name=f"Point {lat:.5f}, {lon:.5f}",
        lat=lat,
        lon=lon,
        count=1,
        total=1,
        lst=item["lst"],
        maximum=item["lst"],
        **{
            k: v
            for k, v in item.items()
            if k in ("ndvi", "ndbi") and v is not None and abs(v) <= 1
        },
    )


def explain(city, product, first, second, question):
    from app.services.india_regions import INDIA_REGIONS, get_india_city_workspace

    d = summary(city, product)
    city = d["city"]
    areas = {a["name"].lower(): a for a in d["areas"]}

    def resolve(ref):
        if ref.coords:
            return point(city, product, *ref.coords)
        if ref.name.lower() not in areas:
            raise HTTPException(422, "Choose an area from this observation.")
        return areas[ref.name.lower()]

    a, b = resolve(first), resolve(second)
    q = question.lower()
    if any(
        re.search(r"\b" + re.escape(r["city"].lower()) + r"\b", q)
        for r in INDIA_REGIONS
        if r["city"] != city
    ):
        raise HTTPException(422, "Switch city first to use that location's evidence.")
    mentions = re.findall(
        r"\b(?:hotspot\s+\d+|northwest|northeast|southwest|southeast|north|south|east|west|centre)\b",
        q,
    )
    ward_refs = re.findall(r"\bward\s+(\d+)\b", q)
    named = {}
    for key in areas:
        if key.startswith("ward ") and " · " in key:
            label = key.split(" · ", 1)[1]
            if (
                len(label) >= 4
                and not label.startswith("ward")
                and re.search(r"\b" + re.escape(label) + r"\b", q)
            ):
                named.setdefault(label, []).append(key)
    if named and not ward_refs:
        if any(len(v) > 1 for v in named.values()):
            raise HTTPException(422, "Multiple matches. Choose a ward by number.")
        mentions = [named[k][0] for k in sorted(named, key=q.index)]
    if ward_refs:
        by_code = {
            name.split(" · ")[0].split(" ")[1]: name
            for name in areas
            if name.startswith("ward ")
        }
        mentions = [
            by_code.get(code)
            or next(
                (
                    v
                    for k, v in by_code.items()
                    if k.isdigit() and k.lstrip("0") == code.lstrip("0")
                ),
                "",
            )
            for code in ward_refs
        ]
    if mentions:
        if any(k not in areas for k in mentions):
            raise HTTPException(422, "That area is unavailable for this product.")
        a = areas[mentions[0]]
        if len(mentions) > 1:
            b = areas[mentions[1]]
        elif a == b:
            b = resolve(first)
    facts = describe(d, a, b)
    if "why" in q and "cooler" in q:
        q = q.replace("cooler", "colder")
    facts["unknown"] = (
        "I can answer questions about the selected areas, vegetation, buildings, heat exposure, evidence, actions and seasonal predictions. Choose a point on the map for a specific address."
    )
    facts["sources"] = (
        f"{d['source']} · {d['period']} · {d['coverage']:.1f}% valid study coverage. Clouds and missing pixels limit comparisons. Confidence in a causal explanation is low."
    )
    facts["hotspots"] = (
        f"Hotspots are connected pixels at least 2 °C above the study median of {d['median']:.2f} °C. "
    )
    top = next((x for x in d["areas"] if x["name"].startswith("Hotspot")), None)
    facts["hotspots"] += (
        f"The hottest patch peaks at {top['maximum']:.2f} °C."
        if top
        else "None qualified."
    )
    facts["prediction"] = (
        "No seasonal model passed the validation and availability checks for this footprint. SHAP is unavailable."
    )
    facts["risk"] = "Forecast exposure is unavailable for this selection."
    result = dict(first=a, second=b, **facts)
    if question:
        from app.services.assistant_graph import assistant

        labels = {
            "sources": [
                "source",
                "evidence",
                "reliable",
                "accuracy",
                "how sure",
                "confidence",
                "date",
                "trust",
            ],
            "prediction": ["shap", "predict", "machine learning", "model"],
            "risk": [
                "people",
                "resident",
                "risk",
                "expos",
                "forecast",
                "today",
                "tomorrow",
                "right now",
                "vulnerab",
            ],
            "optimizer": [
                "cool",
                "recommend",
                "action",
                "plant",
                "roof",
                "mitigat",
                "reduce",
                "what can",
                "should we",
                "intervention",
                "water",
            ],
            "compare": ["compare", "than", "difference", " vs ", "versus"],
            "drivers": [
                "why",
                "vegetation",
                "built",
                "ndvi",
                "ndbi",
                "temperature",
                "explain",
                "hot here",
                "heat",
                "surface",
                "how hot",
                "hotter",
                "greener",
                "tree cover",
            ],
            "hotspots": ["hotspot", "hottest", "warmest"],
        }
        if len(mentions) > 1 and not any(w in q for w in labels["risk"]):
            labels = {
                "compare": [q],
                **{k: v for k, v in labels.items() if k != "compare"},
            }
        if any(w in q for w in ("hottest", "warmest", "heat clusters")):
            labels = {
                "hotspots": [q],
                **{k: v for k, v in labels.items() if k != "hotspots"},
            }
        if (
            ward_refs
            and len(ward_refs) == 1
            and not any(word in q for words in labels.values() for word in words)
        ):
            labels["drivers"].append("area")
        if re.search(r"\bnow\b", q):
            labels["risk"].append("now")
        if any(w in q for w in labels["prediction"]):
            m = model_for(city, product)
            if m:
                factors = ", ".join(
                    f"{k} {v:.3f} °C"
                    for k, v in sorted(m["shap"].items(), key=lambda i: -i[1])
                )
                facts["prediction"] = (
                    f"{m['version']} estimates a 2027 {m['window']} study mean of {m['forecast']:.2f} °C. Mean absolute error on the 2026 holdout was {m['mae']:.2f} °C. Mean absolute SHAP contributions across sampled test pixels are {factors}. This shows model influence, not causation."
                )
        if any(w in q for w in labels["risk"]):
            grid = get_india_city_workspace(city)["people_risk"]

            def risk(x):
                c = next(
                    (
                        c
                        for c in grid["cells"]
                        if abs(x["lat"] - c["lat"]) < 0.0225
                        and abs(x["lon"] - c["lon"]) < 0.0225
                    ),
                    None,
                )
                if not c or c["peak"] is None:
                    return f"{x['name']} has no matching forecast."
                n = f"{c['pop']:,.0f}" if c["pop"] else "unavailable"
                return f"{x['name']} reference pixel falls in the {c['name']} grid cell. Peak apparent heat {c['peak']:.1f} °C ({c['level']}). Estimated residents in that entire cell: {n}."

            facts["risk"] = (
                f"Open-Meteo next 24 hours from {grid['time']} IST and WorldPop 2020. "
                + risk(a)
                + " "
                + risk(b)
                + " The reference is the hottest pixel in each selection. Cells can overlap both selections. Individual exposure is unknown."
            )
        if ("ward" in q and not ward_refs) or "district" in q or "municipal" in q:
            result.update(
                answer="These are raster sectors and observed patches. Select the location on the map. I cannot verify an administrative boundary from its name.",
                agent="Geography",
            )
        else:

            import asyncio

            if (
                ward_refs
                and len(ward_refs) > 1
                and not any(w in q for w in labels["risk"])
            ):
                labels = {
                    "compare": ["area"],
                    **{k: v for k, v in labels.items() if k != "compare"},
                }
            reply = asyncio.run(
                assistant.ainvoke(
                    dict(
                        city=city,
                        product=product,
                        question=q.replace("ward", "area"),
                        topics=facts,
                        labels=labels,
                        provider="local",
                    )
                )
            )
            answer = reply["answer"]
            if reply["topic"] == "unknown" and mentions:
                answer = facts["drivers"]
            if reply["topic"] == "optimizer" and "why" in q:
                answer = facts["drivers"] + " " + answer
            result.update(answer=answer, agent=reply["agent"])
    return result
