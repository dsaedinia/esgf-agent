def explain_branded_variable(branded_variable_name: str) -> dict:
    """Explain the structure and meaning of a CMIP7 branded variable name.

    Parses a branded variable name (e.g. "tas_tavg-h2m-hxy-u") into its
    four label components — temporal, vertical, horizontal, and area —
    using the label definitions from Taylor et al. Appendix F (Tables F1–F4),
    and returns a plain-language description of each. Use when the user asks
    what a branded variable name means or how to read one.

    Args:
        branded_variable_name: A CMIP7 branded variable name such as
            "tas_tavg-h2m-hxy-u" or "tos_tpt-u-hxy-sea".

    Returns:
        A dict with keys: out_name, temporal, vertical, horizontal, area,
        summary. If the name can't be parsed, returns {"error": ...} instead.
    """

    # Note: Data is gathered from this documentation: https://docs.google.com/document/d/19jzecgymgiiEsTDzaaqeLP6pTvLT-NzCMaq-wu-QoOc/edit?pli=1&tab=t.0

    TEMPORAL = {  # Table F1
        "tavg": "time mean",
        "tpt": "synoptic point (snapshot)",
        "tclm": "annual cycle climatology",
        "tclmdc": "diurnal cycle climatology",
        "tmax": "time maximum",
        "tmin": "time minimum",
        "tsum": "sum (accumulation/integral over the reporting interval)",
        "tmaxavg": "mean of daily maxima (time4 data)",
        "tminavg": "mean of daily minima (time4 data)",
        "ti": "time-independent",
        "tmaxstat": "time maximum/statistic (spec form; library emits 'tmax')",
    }
    VERTICAL = {  # Table F2
        "u": "unspecified (no vertical dimension)",
        "sl": "model soil levels",
        "al": "atmosphere model levels",
        "alh": "atmosphere model half-levels",
        "ol": "ocean model levels",
        "olh": "ocean model half-levels",
        "rho": "potential density surface",
        "h2m": "2 m height",
        "h10m": "10 m height",
        "h100m": "100 m height",
        "h16": "16 height levels",
        "h40": "40 height levels",
        "d10cm": "uppermost 10 cm of soil",
        "d100cm": "uppermost 100 cm of soil",
        "d0m": "surface (0 m depth)",
        "d100m": "100 m depth (or upper 100 m for ocean layers)",
        "d300m": "upper 300 m",
        "d700m": "upper 700 m",
        "d1000m": "1000 m depth",
        "d2000m": "upper 2000 m",
        "op20bar": "20 bar ocean pressure depth",
        "op4": "4 ocean pressure layers",
        "ols": "ocean surface layer (of unspecified depth)",
        "10hPa": "10 hPa",
        "100hPa": "100 hPa",
        "200hPa": "200 hPa",
        "220hPa": "220 hPa",
        "500hPa": "500 hPa",
        "560hPa": "560 hPa",
        "700hPa": "700 hPa",
        "840hPa": "840 hPa",
        "850hPa": "850 hPa",
        "925hPa": "925 hPa",
        "1000hPa": "1000 hPa",
        "p3": "3 pressure levels",
        "p4": "4 pressure levels",
        "p5u": "5 pressure levels",
        "p6": "6 pressure levels",
        "p7c": "7 pressure levels",
        "p7h": "7 pressure levels",
        "p8": "8 pressure levels",
        "p19": "19 pressure levels",
        "p27": "27 pressure levels",
        "p39": "39 pressure levels",
    }
    HORIZONTAL = {  # Table F3 — library shortens hxys→hs, hybs→hyb
        "hxy": "gridded (longitude x latitude)",
        "hy": "zonal mean (function of latitude, all longitudes)",
        "hs": "site values (selected sites)",
        "hxys": "site values (selected sites)",
        "hyb": "zonal mean or sum within ocean basin (function of latitude per basin)",
        "hybs": "zonal mean or sum within ocean basin (function of latitude per basin)",
        "ht": "transect; transport along a labeled line not coincident with a latitude circle",
        "hm": "horizontal mean over the entire domain",
    }
    AREA = {  # Table F4 — library shortens multilus→multi
        "u": "unmasked (no 'where' directive; all areas)",
        "air": "air",
        "cl": "cloud",
        "ccl": "convective cloud",
        "scl": "stratiform cloud",
        "crp": "crops",
        "fis": "floating ice shelf",
        "gis": "grounded ice sheet",
        "ifs": "ice-free sea",
        "is": "ice sheet",
        "lnd": "land",
        "li": "land ice",
        "lsi": "land and sea ice",
        "ng": "natural grasses",
        "pst": "pastures",
        "sea": "sea",
        "si": "sea ice",
        "simp": "sea-ice melt pond",
        "sir": "sea-ice ridges",
        "multi": "multiple sectors (land-use or vegetation area types)",
        "multilus": "multiple sectors (land-use or vegetation area types)",
        "shb": "shrubs",
        "sn": "snow",
        "tree": "trees",
        "ufs": "unfrozen soil",
        "veg": "vegetation",
        "wl": "wetland",
    }

    if "_" not in branded_variable_name:
        return {
            "error": f"No underscore in '{branded_variable_name}'; "
            f"expected <out_name>_<temporal>-<vertical>-<horizontal>-<area>."
        }

    out_name, suffix = branded_variable_name.split("_", 1)
    parts = suffix.split("-")
    if len(parts) != 4:
        return {
            "error": f"Expected 4 dash-separated label components after '_', "
            f"got {len(parts)}: {parts}"
        }

    t_lbl, v_lbl, h_lbl, a_lbl = parts
    t_desc = TEMPORAL.get(t_lbl, f"unknown temporal label '{t_lbl}'")
    v_desc = VERTICAL.get(v_lbl, f"unknown vertical label '{v_lbl}'")
    h_desc = HORIZONTAL.get(h_lbl, f"unknown horizontal label '{h_lbl}'")
    a_desc = AREA.get(a_lbl, f"unknown area label '{a_lbl}'")

    summary = (
        f"'{branded_variable_name}': variable '{out_name}'; "
        f"temporal = {t_desc}; vertical = {v_desc}; "
        f"horizontal = {h_desc}; area = {a_desc}."
    )

    return {
        "out_name": out_name,
        "temporal": f"{t_lbl} — {t_desc}",
        "vertical": f"{v_lbl} — {v_desc}",
        "horizontal": f"{h_lbl} — {h_desc}",
        "area": f"{a_lbl} — {a_desc}",
        "summary": summary,
    }
