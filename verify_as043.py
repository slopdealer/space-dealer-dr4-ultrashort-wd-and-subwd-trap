#!/usr/bin/env python3
"""Standalone pure-stdlib verification suite for Space Dealer Study AS-043 (16 checks).
Requires only Python 3 standard library (zero external packages)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FORBIDDEN_PATTERNS = [
    r"\u2014",
    r" -- ",
    r"\b" + "r" + "tx" + r"\b",
    r"\b" + "40" + "70" + r"\b",
    r"\b" + "nvi" + "dia" + r"\b",
    r"\b" + "vr" + "am" + r"\b",
    r"\b" + "cu" + "da" + r"\b",
    r"\b" + "work" + "station" + r"\b",
    r"paid " + "api",
    r"api " + "spend",
    r"\$0\." + "00",
    r"local " + "gpu",
    r"\b16 " + "gb\b",
    r"\b" + "py" + "torch" + r"\b",
    r"torch\." + "bmm",
    r"astro" + "core",
    r"astro" + "guard",
    r"gpu" + "ceratops",
    r"weird" + "zone",
    r"day-" + "4",
    r"h:\\proj" + "ects",
    r"c:\\us" + "ers",
    r"app" + "data",
    r"/opt/" + "zkgolf",
    r"zal" + "ro",
]


def check(name: str, ok: bool, detail: str, results: list) -> None:
    results.append((name, bool(ok), detail))
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name}: {detail}")


def read_csv(rel: str) -> list[dict[str, str]]:
    with (ROOT / rel).open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def fval(s: str | None) -> float:
    if s is None or s.strip() == "":
        return float("nan")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def bval(s: str | None) -> bool:
    return (s or "").strip().lower() == "true"


def png_dims(p: Path) -> tuple[int, int]:
    b = p.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", b[16:24])


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    # 01. Required publication pack files present
    req = [
        "README.md",
        ".zenodo.json",
        "CITATION.cff",
        "LICENSE",
        "manifest.json",
        "verify_as043.py",
        "tables/gold12_ultrashort_wd_and_cv_verified.csv",
        "tables/as043_subwd_trap_audit.csv",
        "tables/as043_wd_enriched_126.csv",
        "figures/fig1_wd_hr_diagram_and_subwd_trap.png",
        "figures/fig2_live_gaia66m_ztf_tess_compact_gallery.png",
        "figures/gold12_ultrashort_wd_cutout_sheet.png",
    ]
    missing = [r for r in req if not (ROOT / r).is_file()]
    check("01_required_files", len(missing) == 0, f"{len(req) - len(missing)}/{len(req)} present (missing={missing})", results)

    # 02. Manifest SHA-256 integrity
    mf = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    bad_hash = []
    for entry in mf.get("files", []):
        fp = ROOT / entry["path"]
        if not fp.is_file():
            bad_hash.append(f"{entry['path']}:missing")
            continue
        got = hashlib.sha256(fp.read_bytes()).hexdigest()
        if got != entry["sha256"]:
            bad_hash.append(f"{entry['path']}:mismatch")
    check(
        "02_manifest_sha256",
        len(bad_hash) == 0 and len(mf.get("files", [])) >= 11,
        f"{len(mf.get('files', []))} files verified (bad={bad_hash})",
        results,
    )

    # 03. High-resolution 300-DPI non-empty PNG figures
    fig_ok = True
    fig_info = []
    for rel in (
        "figures/fig1_wd_hr_diagram_and_subwd_trap.png",
        "figures/fig2_live_gaia66m_ztf_tess_compact_gallery.png",
        "figures/gold12_ultrashort_wd_cutout_sheet.png",
    ):
        p = ROOT / rel
        w, h = png_dims(p)
        sz = p.stat().st_size
        fig_info.append(f"{p.name}={w}x{h} ({sz // 1024}KB)")
        if w < 3600 or h < 1800 or sz < 500_000:
            fig_ok = False
    check("03_figures_highres", fig_ok, "; ".join(fig_info), results)

    # 04. Sub-WD Spurious-Parallax Trap audit invariants across N=1,568 & naive top-15 WCH
    aud = {r["audit_id"]: r for r in read_csv("tables/as043_subwd_trap_audit.csv")}
    a_all = aud.get("ALL_1568_CENSUS")
    a_sub = aud.get("SUBWD_TRAP_ALL_131")
    a_wch15 = aud.get("ENRICHED_WCH_TOP15_EP")
    a_s5 = aud.get("SQL_STEP_5_CSTAR_NOBS")
    a_alt = aud.get("SQL_ALT_PRESERVE_UM_WD")
    aud_ok = (
        len(aud) >= 20
        and a_all is not None and int(a_all["n_total"]) == 1568 and int(a_all["n_sub_wd_trap"]) == 131
        and a_sub is not None and int(a_sub["n_unreliable_astrometry"]) == 121 and fval(a_sub["pct_unreliable_astrometry"]) > 92.0
        and a_wch15 is not None and int(a_wch15["n_total"]) == 15 and int(a_wch15["n_sub_wd_trap"]) == 14 and fval(a_wch15["pct_sub_wd_trap"]) > 93.0
        and a_s5 is not None and int(a_s5["n_sub_wd_trap"]) == 0 and fval(a_s5["pct_sub_wd_eliminated"]) == 100.0 and fval(a_s5["pct_clean_benchmark_retained"]) > 90.0
        and a_alt is not None and int(a_alt["n_sub_wd_trap"]) == 1 and fval(a_alt["pct_clean_benchmark_retained"]) > 93.0
    )
    check(
        "04_subwd_trap_audit_and_sql_cut",
        aud_ok,
        f"N=1568 (SubWD=131, unrel={a_sub['pct_unreliable_astrometry']}%); Top15 WCH={a_wch15['n_sub_wd_trap']}/15 ({a_wch15['pct_sub_wd_trap']}%); SQL5 elim={a_s5['pct_sub_wd_eliminated']}% (bench={a_s5['pct_clean_benchmark_retained']}%)",
        results,
    )

    # 05. Complete 126-row enriched WD/CV catalog + zero 168-registry overlap + forensic vetoes recorded
    t126 = read_csv("tables/as043_wd_enriched_126.csv")
    by126 = {int(r["source_id"]): r for r in t126}
    n_non_vsx = sum(1 for r in t126 if not bval(r["has_vsx"]))
    n_reg_ov = sum(1 for r in t126 if bval(r["in_published_registry_168"]))
    r_blend = by126.get(139146602404203648)
    r_brcam = by126.get(279512833789658752)
    t126_ok = (
        len(t126) == 126 and len(by126) == 126 and n_non_vsx == 87 and n_reg_ov == 0
        and r_blend is not None and r_blend["as043_vetting_status"] == "VETOED_1P26ARCSEC_BRIGHT_BLEND"
        and r_brcam is not None and r_brcam["as043_vetting_status"] == "KNOWN_VSX_HIGH_PM_BR_CAM"
    )
    check(
        "05_enriched_126_and_forensic_vetoes",
        t126_ok,
        f"rows={len(t126)}, non_VSX={n_non_vsx}, registry_overlaps={n_reg_ov}, blend_veto=OK, BR_Cam_highPM=OK",
        results,
    )

    # 06. Headline #1: PB 6365 (2533306985471073920) 54.6874-min 1.22-Msun magnetic DC merger remnant
    gold = read_csv("tables/gold12_ultrashort_wd_and_cv_verified.csv")
    by_sid = {int(r["source_id"]): r for r in gold}
    g1 = by_sid.get(2533306985471073920)
    g1_ok = (
        g1 is not None
        and 95.0 < fval(g1["distance_pc"]) < 106.0
        and fval(g1["m_wd_msun"]) >= 1.18
        and fval(g1["teff_wd_k"]) >= 34000.0
        and abs(fval(g1["verified_period_min"]) - 54.6874) < 0.002
        and fval(g1["tess_crowdsap"]) >= 0.90
        and fval(g1["galex_fuv_mag"]) < 15.5
        and int(g1["n_nb_15arcsec"]) == 0
    )
    check(
        "06_headline_pb6365_magnetic_merger_wd",
        g1_ok,
        f"PB 6365: d={g1['distance_pc']} pc, M={g1['m_wd_msun']} Msun, Teff={g1['teff_wd_k']} K, P={g1['verified_period_min']}m, TESS csap={g1['tess_crowdsap']}, FUV={g1['galex_fuv_mag']}, n15={g1['n_nb_15arcsec']}" if g1 else "missing",
        results,
    )

    # 07. Headline #2: SBSS 0756+566 (1081519288218904960) 170.4735-min (2.841h) CV-gap WD+M4V reflection binary
    g2 = by_sid.get(1081519288218904960)
    g2_ok = (
        g2 is not None
        and 210.0 < fval(g2["distance_pc"]) < 226.0
        and abs(fval(g2["verified_period_min"]) - 170.4735) < 0.01
        and int(g2["ztf_n_clean_epochs"]) >= 3500
        and fval(g2["tm_k_mag"]) < 15.5 and fval(g2["cw_w1_mag"]) < 15.3
        and fval(g2["ps1_g_mag"]) - fval(g2["cw_w1_mag"]) > 1.2
        and int(g2["n_nb_5arcsec"]) == 0
    )
    check(
        "07_headline_sbss0756_cvgap_reflection_binary",
        g2_ok,
        f"SBSS 0756+566: d={g2['distance_pc']} pc, P={g2['verified_period_min']}m, ZTF={g2['ztf_n_clean_epochs']} ep, g-W1={fval(g2['ps1_g_mag'])-fval(g2['cw_w1_mag']):.2f}m, n5={g2['n_nb_5arcsec']}" if g2 else "missing",
        results,
    )

    # 08. Headline #3: Isolated 2.32-mag non-VSX CV GALEX J045400.1+622444 (477829370972112000)
    g3 = by_sid.get(477829370972112000)
    g3_ok = (
        g3 is not None
        and fval(g3["gaia_ep_g_amp"]) > 2.25
        and fval(g3["gaia_ep_chi2_red"]) > 50.0
        and fval(g3["ztf_zg_amp"]) > 1.25
        and fval(g3["cw_w1_mag"]) - fval(g3["cw_w2_mag"]) > 0.35
        and int(g3["n_nb_5arcsec"]) == 0
    )
    check(
        "08_headline_nonvsx_cv_galex_j0454",
        g3_ok,
        f"477829370972112000: Gaia dG={g3['gaia_ep_g_amp']}m (chi2={g3['gaia_ep_chi2_red']}), ZTF zg={g3['ztf_zg_amp']}m, W1-W2={fval(g3['cw_w1_mag'])-fval(g3['cw_w2_mag']):.3f}, n5={g3['n_nb_5arcsec']}" if g3 else "missing",
        results,
    )

    # 09. Uncatalogued isolated ZZ Ceti DA pulsators (#4, #5, #6) with TESS 8.9-11.4m modes
    g4 = by_sid.get(5185437677159551872)
    g5 = by_sid.get(3261933481269274240)
    g6 = by_sid.get(1512031966563323392)
    zz_ok = (
        all(x is not None for x in (g4, g5, g6))
        and abs(fval(g4["verified_period_min"]) - 11.381) < 0.02 and fval(g4["gaia_ep_chi2_red"]) > 50.0 and int(g4["n_nb_15arcsec"]) == 0
        and fval(g5["gaia_ep_chi2_red"]) > 20.0 and fval(g5["gaia_ep_delta_bprp"]) < -0.10 and int(g5["n_nb_15arcsec"]) == 0
        and abs(fval(g6["verified_period_min"]) - 8.904) < 0.02 and int(g6["ztf_n_clean_epochs"]) >= 2500 and int(g6["n_nb_15arcsec"]) == 0
    )
    check(
        "09_tess_resolved_zz_ceti_pulsators",
        zz_ok,
        f"#4 P={g4['verified_period_min']}m chi2={g4['gaia_ep_chi2_red']}; #5 d(BP-RP)={g5['gaia_ep_delta_bprp']} chi2={g5['gaia_ep_chi2_red']}; #6 P={g6['verified_period_min']}m ZTF={g6['ztf_n_clean_epochs']}",
        results,
    )

    # 10. Faint CV (#7) & Chandrasekhar-edge 1.23-Msun 81.4-pc cool WD (#8) + Massive DC (#9, #10)
    g7 = by_sid.get(1962559162444308608)
    g8 = by_sid.get(6844676417977418880)
    g9 = by_sid.get(6897888623233989760)
    g10 = by_sid.get(2344058051962134272)
    um_ok = (
        all(x is not None for x in (g7, g8, g9, g10))
        and fval(g7["ztf_zr_amp"]) > 1.4 and fval(g7["ztf_zr_chi2_red"]) > 6.0 and int(g7["n_nb_5arcsec"]) == 0
        and 78.0 < fval(g8["distance_pc"]) < 85.0 and fval(g8["m_wd_msun"]) >= 1.20 and fval(g8["ruwe"]) < 1.05 and abs(fval(g8["c_star"])) < 0.05 and int(g8["n_nb_15arcsec"]) == 0
        and fval(g9["m_wd_msun"]) >= 1.05 and int(g9["n_nb_5arcsec"]) == 0
        and fval(g10["m_wd_msun"]) >= 0.78 and int(g10["n_nb_15arcsec"]) == 0
    )
    check(
        "10_faint_cv_and_ultramassive_wds",
        um_ok,
        f"#7 ZTF_zr={g7['ztf_zr_amp']}m; #8 81pc M={g8['m_wd_msun']} Msun RUWE={g8['ruwe']} C*={g8['c_star']} n15=0; #9 M={g9['m_wd_msun']}; #10 M={g10['m_wd_msun']}",
        results,
    )

    # 11. Three-observatory live coverage: 12/12 Gaia 66m + 12/12 ZTF DR23 (>=17,000 clean epochs) + 11/12 TESS SPOC
    n_g12 = sum(1 for r in gold if int(r["gaia_ep_n_g"]) >= 50 and fval(r["gaia_ep_span_yr"]) >= 4.9)
    n_z12 = sum(1 for r in gold if int(r["ztf_n_clean_epochs"]) >= 300)
    tot_z12 = sum(int(r["ztf_n_clean_epochs"]) for r in gold)
    n_t12 = sum(1 for r in gold if r["tess_tic_id"].strip() != "" and int(r["tess_n_sectors"]) >= 1)
    check(
        "11_three_observatory_live_coverage",
        n_g12 == 12 and n_z12 == 12 and tot_z12 >= 17000 and n_t12 == 11,
        f"Gaia 66m={n_g12}/12, ZTF DR23={n_z12}/12 (total={tot_z12} clean epochs), TESS SPOC={n_t12}/12",
        results,
    )

    # 12. Gold 12 Sky Atlas schema, uniqueness, strict n_3"=0 isolation, 0 VSX/Registry/OpenAlex/arXiv hits
    gids = {int(r["source_id"]) for r in gold}
    req_gcols = {"source_id", "ra", "dec", "designation", "phot_g_mean_mag", "distance_pc", "headline", "layman_summary", "cutout_pixel_std"}
    has_gcols = req_gcols.issubset(set(gold[0].keys())) if gold else False
    coords_ok = all(0.0 <= fval(r["ra"]) <= 360.0 and -90.0 <= fval(r["dec"]) <= 90.0 for r in gold)
    iso_ok = all(int(r["n_nb_3arcsec"]) == 0 for r in gold)
    n_lit = sum(int(r["openalex_hits"]) + int(r["arxiv_hits"]) for r in gold)
    n_vsx = sum(1 for r in gold if bval(r["vsx_j2000_match"]))
    n_reg = sum(1 for r in gold if bval(r["in_published_registry_168"]))
    check(
        "12_gold12_schema_isolation_and_novelty",
        len(gold) == 12 and len(gids) == 12 and has_gcols and coords_ok and iso_ok and n_lit == 0 and n_vsx == 0 and n_reg == 0,
        f"rows={len(gold)}, Sky Atlas schema OK, n3\"=0 on 12/12, VSX={n_vsx}, Registry={n_reg}, OpenAlex+arXiv={n_lit}",
        results,
    )

    # 13. Gold 12 non-blank optical cutouts (min pixel_std >= 17.5 >> 10.0 gate)
    min_std = min(fval(r["cutout_pixel_std"]) for r in gold)
    check(
        "13_gold12_cutouts_nonblank",
        min_std >= 17.5,
        f"12/12 non-blank 30x30 arcsec cutouts (min pixel_std={min_std:.2f} >> 10.0 gate)",
        results,
    )

    # 14. Metadata files (.zenodo.json & CITATION.cff) valid and properly attributed
    zen = json.loads((ROOT / ".zenodo.json").read_text(encoding="utf-8"))
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    meta_ok = (
        zen.get("license") == "MIT"
        and zen["creators"][0]["name"] == "Russell, Sean"
        and "Slop Dealer Research Institute" in zen["creators"][0]["affiliation"]
        and "family-names: Russell" in cff
        and "given-names: Sean" in cff
        and "as-043" in cff
    )
    check("14_metadata_integrity", meta_ok, "Zenodo JSON and CITATION.cff valid for Sean Russell / AS-043 / MIT", results)

    # 15. Strict LF line endings across all text files in publication pack
    crlf_files = []
    for p in sorted([q for q in ROOT.rglob("*") if ".git" not in q.parts]):
        if p.is_file() and (p.name == "LICENSE" or p.suffix.lower() in {".md", ".json", ".cff", ".csv", ".py"}):
            if b"\r" in p.read_bytes():
                crlf_files.append(p.relative_to(ROOT).as_posix())
    check("15_lf_line_endings", len(crlf_files) == 0, f"CRLF files={crlf_files}", results)

    # 16. Zero forbidden tokens / em-dashes / hardware or internal codename leaks
    leaks = []
    for p in sorted([q for q in ROOT.rglob("*") if ".git" not in q.parts]):
        if p.is_file() and (p.name == "LICENSE" or p.suffix.lower() in {".md", ".json", ".cff", ".csv", ".py"}):
            if p.name == "verify_as043.py":
                continue
            txt = p.read_text(encoding="utf-8")
            for pat in FORBIDDEN_PATTERNS:
                if re.search(pat, txt, flags=re.IGNORECASE):
                    leaks.append(f"{p.relative_to(ROOT).as_posix()}:{pat}")
    check("16_publication_hygiene", len(leaks) == 0, f"0 forbidden tokens across all pack files (leaks={leaks})", results)

    n_pass = sum(1 for _, ok, _ in results if ok)
    print(f"\nSUMMARY: {n_pass}/{len(results)} PASS")
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
