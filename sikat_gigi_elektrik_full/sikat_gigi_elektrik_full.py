# -*- coding: utf-8 -*-
"""
===============================================================================
SIKAT GIGI ELEKTRIK - EDISI DETAIL & MODERN (ALL-IN-ONE)
Fusion 360 Python API Script
===============================================================================
Upgrade total:
  - Siluet oval mulus (spline tanpa garis patahan) terinspirasi Pepsodent PROVIBE
  - Bahu concave 3-seksi halus -> leher ramping menyatu ke shroud kepala sikat
  - Tombol power recessed dengan ring bezel metal + cap dome soft-touch
  - 5 LED indikator vertikal berpendar (Whitening, Clean, Sensitive, Baterai, Charge)
  - Grip karet kontur dengan rusuk anti-selip (anti-slip ridges)
  - Jendela transparan belakang dengan bezel modern + lubang lightening rangka
  - Detail tinggi elektronik:
      * 2x 18650 (kutub metal, ring isolator, tab nikel seri, label) + Box baterai
      * BMS 2S (IC, 2x MOSFET, resistor balance, solder pad)
      * Charger 2S USB-C (shell USB-C berongga, induktor, kapasitor, LED status)
      * Buck Converter 5V (induktor kubus, kapasitor SMD, trimpot kuningan)
      * ESP32-C3 Super Mini (RF shield, USB-C, tombol BOOT/RST, pad emas)
      * DRV8833 (IC QFN, pin header emas, kapasitor)
      * Motor DC N20 6V (bodi metal, end-cap, 2 terminal tembaga, collar kuningan)
      * Kabel berwarna rapi menghubungkan seluruh modul
  - Gear train involute 3 tingkat (modul 1, 20°, rasio 8:1) + Motion Links
    otomatis + Joint Limits (±24° pada kepala, ±2.0 mm pada batang penggerak)
  - Auto-export file Sikat_Gigi_Elektrik_Full.f3d
===============================================================================
"""

import adsk.core
import adsk.fusion
import traceback
import math
import time
import os

# =============================================================================
# PARAMETER UTAMA (Semua satuan dalam mm & derajat)
# =============================================================================
MM = 0.1  # mm -> cm (unit internal Fusion 360)

TOLERANCE = 0.25

# --- Casing Ergonomis Oval Halus ---
HANDLE_W = 44.0
HANDLE_D = 32.0
WALL_T = 2.2
CAP_H = 5.5
HANDLE_BODY_TOP_Z = 182.0
NECK_MID_Z = 197.0
NECK_BOT_Z = 212.0
NECK_TOP_Z = 256.0
NECK_OD = 15.2
NECK_ID = 11.2

# --- Gear Train Spur Involute (m=1, 20°, 8:1) ---
GEAR_MODULE = 1.0
PRESSURE_ANGLE_DEG = 20.0
Z_PINION = 12
Z_WHEEL = 24
GEAR_WIDTH = 3.5
STAGE_GAP = 0.6
BACKLASH = 0.20

CENTER_DIST = GEAR_MODULE * (Z_PINION + Z_WHEEL) / 2.0  # 18.0 mm
Z_G1 = 112.0
Z_G2 = Z_G1 + CENTER_DIST   # 130.0
Z_G3 = Z_G2 + CENTER_DIST   # 148.0
Z_G4 = Z_G3 + CENTER_DIST   # 166.0

Y_S1_START = -1.2
Y_S1_END = Y_S1_START + GEAR_WIDTH         # +2.3
Y_S2_START = Y_S1_END + STAGE_GAP          # +2.9
Y_S2_END = Y_S2_START + GEAR_WIDTH         # +6.4
Y_S3_START = Y_S2_END + STAGE_GAP          # +7.0
Y_S3_END = Y_S3_START + GEAR_WIDTH         # +10.5

# --- Poros & Bushing ---
SHAFT_DIA = 3.0
BUSHING_OD = 6.0
BUSHING_ID = SHAFT_DIA + 0.20
BUSHING_LEN = 2.4
BUSHING_FLANGE_OD = 7.8
BUSHING_FLANGE_T = 0.7

# --- Mekanisme Eksentrik, Batang & Kepala Sikat ---
ECCENTRIC_RADIUS = 2.0
ECCENTRIC_PIN_DIA = 3.0
ECCENTRIC_PIN_LEN = 3.2
LEVER_ARM = 5.0
Z_HEAD_PIVOT = 260.0
Y_ROD_CENTER = Y_S3_END + 1.8   # +12.3
ROD_WIDTH = 4.4
ROD_THICK = 2.2
YOKE_WIDTH = 11.2
YOKE_HEIGHT = 8.0

FRAME_THICK = 2.0
FRAME_Y_START = Y_S1_START - FRAME_THICK   # -3.2

# --- Tombol & LED (Proporsi Pepsodent PROVIBE di sisi depan -Y) ---
Z_BUTTON = 132.0
LED_Z_LIST = [
    ('LED_Whitening', 104.0, (240, 248, 255)),
    ('LED_Clean',      92.0, (80,  205, 255)),
    ('LED_Sensitive',  80.0, (65,  245, 180)),
    ('LED_Baterai',    66.0, (95,  235, 95)),
    ('LED_Charge',     54.0, (255, 165, 35)),
]

# --- Animasi ---
RUN_ANIMATION = True
ANIM_CYCLES = 2
ANIM_STEPS_PER_CYCLE = 48
ANIM_DELAY_SEC = 0.018
AUTO_EXPORT_F3D = True


# =============================================================================
# HELPER: APPEARANCE / COLOR
# =============================================================================
def _get_or_create_color_appr(app, design, rgb, glossy=True):
    tag = 'G' if glossy else 'M'
    name = f'SG_{tag}_{rgb[0]}_{rgb[1]}_{rgb[2]}'
    existing = design.appearances.itemByName(name)
    if existing:
        return existing
    base = None
    try:
        lib = app.materialLibraries.itemByName('Fusion 360 Appearance Library')
        if lib:
            target_kw = 'Plastic - Glossy (White)' if glossy else 'Plastic - Matte (White)'
            base = lib.appearances.itemByName(target_kw)
            if not base and lib.appearances.count > 0:
                base = lib.appearances.item(0)
    except Exception:
        pass
    if not base:
        for i in range(app.materialLibraries.count):
            ml = app.materialLibraries.item(i)
            if ml.appearances.count > 0:
                base = ml.appearances.item(0)
                break
    if not base:
        return None
    local = design.appearances.addByCopy(base, name)
    cprop = local.appearanceProperties.itemByName('Color')
    if cprop:
        cprop.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
    return local


def find_lib_appearance(app, keywords):
    try:
        lib = app.materialLibraries.itemByName('Fusion 360 Appearance Library')
        if not lib:
            lib = app.materialLibraries.item(0)
        for kw in keywords:
            for i in range(lib.appearances.count):
                a = lib.appearances.item(i)
                if kw.lower() in a.name.lower():
                    return a
    except Exception:
        pass
    return None


def set_body_appr(app, design, body, rgb, keywords=None, glossy=True):
    if keywords:
        try:
            a = find_lib_appearance(app, keywords)
            if a:
                loc = design.appearances.itemByName(a.name)
                if not loc:
                    loc = design.appearances.addByCopy(a, a.name)
                body.appearance = loc
                return
        except Exception:
            pass
    try:
        loc = _get_or_create_color_appr(app, design, rgb, glossy=glossy)
        if loc:
            body.appearance = loc
    except Exception:
        pass


def set_comp_appr(app, design, comp, rgb, keywords=None, glossy=True):
    for b in comp.bRepBodies:
        set_body_appr(app, design, b, rgb, keywords, glossy)


# =============================================================================
# HELPER: GEOMETRI & COMPONENT
# =============================================================================
def create_component(root_comp, name):
    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = name
    return occ, comp


def plane_xz(comp, y_mm):
    inp = comp.constructionPlanes.createInput()
    inp.setByOffset(comp.xZConstructionPlane, adsk.core.ValueInput.createByReal(y_mm * MM))
    return comp.constructionPlanes.add(inp)


def plane_xy(comp, z_mm):
    inp = comp.constructionPlanes.createInput()
    inp.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(z_mm * MM))
    return comp.constructionPlanes.add(inp)


def pt_xz(sk, x_mm, z_mm):
    lp = sk.modelToSketchSpace(adsk.core.Point3D.create(x_mm * MM, 0.0, z_mm * MM))
    return adsk.core.Point3D.create(lp.x, lp.y, 0.0)


def pt_xy(sk, x_mm, y_mm):
    lp = sk.modelToSketchSpace(adsk.core.Point3D.create(x_mm * MM, y_mm * MM, 0.0))
    return adsk.core.Point3D.create(lp.x, lp.y, 0.0)


def extrude_prof(comp, prof, dist_mm, op=None, target=None):
    if op is None:
        op = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    inp = comp.features.extrudeFeatures.createInput(prof, op)
    inp.setDistanceExtent(False, adsk.core.ValueInput.createByReal(dist_mm * MM))
    if target is not None and op in (
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
        adsk.fusion.FeatureOperations.CutFeatureOperation
    ):
        inp.participantBodies = [target]
    ext = comp.features.extrudeFeatures.add(inp)
    return ext.bodies.item(0) if ext.bodies.count > 0 else target


def add_box(comp, x1, y1, z1, x2, y2, z2, op=None, target=None):
    pl = plane_xz(comp, y1)
    sk = comp.sketches.add(pl)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(pt_xz(sk, x1, z1), pt_xz(sk, x2, z2))
    return extrude_prof(comp, sk.profiles.item(0), y2 - y1, op, target)


def add_cyl_y(comp, cx, cz, y_start, length, dia, op=None, target=None):
    pl = plane_xz(comp, y_start)
    sk = comp.sketches.add(pl)
    sk.sketchCurves.sketchCircles.addByCenterRadius(pt_xz(sk, cx, cz), (dia / 2.0) * MM)
    return extrude_prof(comp, sk.profiles.item(0), length, op, target)


def cut_cyl_y(comp, body, cx, cz, y_start, length, dia):
    return add_cyl_y(comp, cx, cz, y_start, length, dia,
                     adsk.fusion.FeatureOperations.CutFeatureOperation, body)


def add_cyl_z(comp, cx, cy, z_start, height, dia, op=None, target=None):
    pl = plane_xy(comp, z_start)
    sk = comp.sketches.add(pl)
    sk.sketchCurves.sketchCircles.addByCenterRadius(pt_xy(sk, cx, cy), (dia / 2.0) * MM)
    return extrude_prof(comp, sk.profiles.item(0), height, op, target)


def add_smooth_oval_sketch(sk, w_mm, d_mm, n_pts=36, power=2.35):
    """
    Menggambar profil super-ellipse (oval ergonomis modern TANPA garis lipatan vertikal)
    untuk siluet gagang flagship seperti Pepsodent PROVIBE / Oral-B iO.
    """
    a = w_mm / 2.0
    b = d_mm / 2.0
    pts = adsk.core.ObjectCollection.create()
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        ca = math.cos(ang)
        sa = math.sin(ang)
        x = a * (1.0 if ca >= 0 else -1.0) * (abs(ca) ** (2.0 / power))
        y = b * (1.0 if sa >= 0 else -1.0) * (abs(sa) ** (2.0 / power))
        pts.add(pt_xy(sk, x, y))
    spl = sk.sketchCurves.sketchFittedSplines.add(pts)
    spl.isClosed = True
    return spl


def fillet_z_caps(comp, body, z_vals, radius_mm, tol=0.2):
    """Fillet halus pada edge horizontal di ketinggian Z tertentu."""
    try:
        ec = adsk.core.ObjectCollection.create()
        for e in body.edges:
            bb = e.boundingBox
            z_min = bb.minPoint.z / MM
            z_max = bb.maxPoint.z / MM
            if abs(z_max - z_min) < tol:
                for zv in z_vals:
                    if abs(z_min - zv) < tol:
                        ec.add(e)
                        break
        if ec.count > 0:
            fi = comp.features.filletFeatures.createInput()
            fi.addConstantRadiusEdgeSet(ec, adsk.core.ValueInput.createByReal(radius_mm * MM), True)
            comp.features.filletFeatures.add(fi)
    except Exception:
        pass


# =============================================================================
# 1. GEAR SPUR INVOLUTE & MEKANISME
# =============================================================================
def build_spur_gear_body(comp, cx, cz, y_start, width, teeth, module_mm,
                         pressure_deg, phase_rad=0.0, backlash_mm=0.20,
                         hole_dia_mm=0.0, join_with_existing=False, hub_dia_mm=0.0):
    alpha = math.radians(pressure_deg)
    r_p = (module_mm * teeth) / 2.0
    r_b = r_p * math.cos(alpha)
    r_a = r_p + module_mm
    r_f = r_p - 1.25 * module_mm
    r_overlap = max(r_f - 0.35, 0.5)

    half_tooth_pitch = (math.pi / (2.0 * teeth)) - (backlash_mm / (2.0 * r_p))
    inv_alpha = math.tan(alpha) - alpha
    half_base_angle = half_tooth_pitch + inv_alpha

    t_max = math.sqrt(max((r_a / r_b) ** 2 - 1.0, 0.0))
    t_min = math.sqrt((r_f / r_b) ** 2 - 1.0) if r_f > r_b else 0.0

    n_pts = 8
    right_pts, left_pts = [], []
    for i in range(n_pts + 1):
        t = t_min + (t_max - t_min) * (i / n_pts)
        r = r_b * math.sqrt(1.0 + t * t)
        theta_inv = t - math.atan(t)
        ang_off = half_base_angle - theta_inv
        right_pts.append((r, +ang_off))
        left_pts.append((r, -ang_off))

    base_angle = (math.pi / 2.0) + phase_rad

    def p_sk(sk, r_mm, rel_ang):
        wa = base_angle + rel_ang
        return pt_xz(sk, cx + r_mm * math.cos(wa), cz + r_mm * math.sin(wa))

    pl = plane_xz(comp, y_start)
    extrudes = comp.features.extrudeFeatures
    dist_val = adsk.core.ValueInput.createByReal(width * MM)

    sk_root = comp.sketches.add(pl)
    c_pt = pt_xz(sk_root, cx, cz)
    sk_root.sketchCurves.sketchCircles.addByCenterRadius(c_pt, r_f * MM)
    op_root = (adsk.fusion.FeatureOperations.JoinFeatureOperation
               if (join_with_existing and comp.bRepBodies.count > 0)
               else adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    target_body = extrude_prof(comp, sk_root.profiles.item(0), width, op_root)

    # 1 Gigi involute
    sk_t = comp.sketches.add(pl)
    lines = sk_t.sketchCurves.sketchLines
    spls = sk_t.sketchCurves.sketchFittedSplines
    r_foot_start = min(r_overlap, r_b) if r_f < r_b else r_overlap

    p_r0 = p_sk(sk_t, r_foot_start, right_pts[0][1])
    p_l0 = p_sk(sk_t, r_foot_start, left_pts[0][1])

    rc = adsk.core.ObjectCollection.create()
    for (r_mm, ra) in right_pts:
        rc.add(p_sk(sk_t, r_mm, ra))
    sr = spls.add(rc)

    lc = adsk.core.ObjectCollection.create()
    for (r_mm, ra) in left_pts:
        lc.add(p_sk(sk_t, r_mm, ra))
    sl = spls.add(lc)

    lines.addByTwoPoints(p_r0, sr.startSketchPoint)
    lines.addByTwoPoints(p_l0, sl.startSketchPoint)
    lines.addByTwoPoints(sr.endSketchPoint, sl.endSketchPoint)
    lines.addByTwoPoints(p_r0, p_l0)

    best_prof = sk_t.profiles.item(0)
    if sk_t.profiles.count > 1:
        max_a = -1.0
        for i in range(sk_t.profiles.count):
            p = sk_t.profiles.item(i)
            a = p.areaProperties().area
            if a > max_a:
                max_a = a
                best_prof = p

    t_inp = extrudes.createInput(best_prof, adsk.fusion.FeatureOperations.JoinFeatureOperation)
    t_inp.setDistanceExtent(False, dist_val)
    t_inp.participantBodies = [target_body]
    t_ext = extrudes.add(t_inp)

    try:
        p_end = plane_xz(comp, y_start + width)
        sp1 = sk_root.sketchPoints.add(c_pt)
        sk_e = comp.sketches.add(p_end)
        sp2 = sk_e.sketchPoints.add(pt_xz(sk_e, cx, cz))
        ai = comp.constructionAxes.createInput()
        ai.setByTwoPoints(sp1, sp2)
        rot_axis = comp.constructionAxes.add(ai)
    except Exception:
        rot_axis = comp.yConstructionAxis

    pc = adsk.core.ObjectCollection.create()
    pc.add(t_ext)
    pi = comp.features.circularPatternFeatures.createInput(pc, rot_axis)
    pi.quantity = adsk.core.ValueInput.createByReal(teeth)
    pi.totalAngle = adsk.core.ValueInput.createByString('360 deg')
    pi.isSymmetric = False
    comp.features.circularPatternFeatures.add(pi)

    # Hub aksen tengah untuk tampilan gear presisi/modern
    if hub_dia_mm > 0.0:
        add_cyl_y(comp, cx, cz, y_start - 0.15, width + 0.3, hub_dia_mm,
                  adsk.fusion.FeatureOperations.JoinFeatureOperation, target_body)

    if hole_dia_mm > 0.0:
        cut_cyl_y(comp, target_body, cx, cz, y_start - 0.4, width + 0.8, hole_dia_mm)

    return target_body


def build_mechanism(root, app, design):
    # --- Rangka internal dengan lubang lightening agar gear terlihat dari 2 sisi ---
    frame_occ, frame = create_component(root, 'Rangka_Mekanisme')
    f_body = add_box(frame, -15.5, FRAME_Y_START, Z_G1 - 10.0,
                     +15.5, FRAME_Y_START + FRAME_THICK, Z_G4 + 13.0)
    for zp in (Z_G1, Z_G2, Z_G3, Z_G4):
        cut_cyl_y(frame, f_body, 0.0, zp, FRAME_Y_START - 0.5, FRAME_THICK + 1.0, BUSHING_OD + 0.15)
    # Lubang inspeksi / pengurangan berat pada sisi kiri & kanan pelat rangka
    for z_win in (121.0, 139.0, 157.0):
        cut_cyl_y(frame, f_body, -9.5, z_win, FRAME_Y_START - 0.5, FRAME_THICK + 1.0, 6.2)
        cut_cyl_y(frame, f_body, +9.5, z_win, FRAME_Y_START - 0.5, FRAME_THICK + 1.0, 6.2)
    # Panduan slider batang penggerak
    add_box(frame, -5.2, Y_ROD_CENTER - 2.2, 180.0, -2.45, Y_ROD_CENTER + 1.4, 188.0,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, f_body)
    add_box(frame, +2.45, Y_ROD_CENTER - 2.2, 180.0, +5.2, Y_ROD_CENTER + 1.4, 188.0,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, f_body)
    # Penyangga pivot kepala sikat
    add_box(frame, -4.2, Y_ROD_CENTER - 7.5, Z_HEAD_PIVOT - 4.2,
            +4.2, Y_ROD_CENTER - 5.2, Z_HEAD_PIVOT + 4.2,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, f_body)
    set_comp_appr(app, design, frame, (150, 160, 172), ['Aluminum - Satin'])
    frame_occ.isGrounded = True

    # --- 4 Bushing Kuningan Flanged ---
    y_b = FRAME_Y_START + FRAME_THICK - BUSHING_LEN + BUSHING_FLANGE_T
    for name, zp in [('Bushing_1', Z_G1), ('Bushing_2', Z_G2),
                     ('Bushing_3', Z_G3), ('Bushing_4', Z_G4)]:
        _, bc = create_component(root, name)
        bb = add_cyl_y(bc, 0.0, zp, y_b, BUSHING_LEN, BUSHING_OD)
        add_cyl_y(bc, 0.0, zp, y_b + BUSHING_LEN - BUSHING_FLANGE_T,
                  BUSHING_FLANGE_T, BUSHING_FLANGE_OD,
                  adsk.fusion.FeatureOperations.JoinFeatureOperation, bb)
        cut_cyl_y(bc, bb, 0.0, zp, y_b - 0.5, BUSHING_LEN + 1.0, BUSHING_ID)
        set_comp_appr(app, design, bc, (212, 165, 68), ['Brass - Polished'])

    # --- 5 Poros Logam Presisi ---
    for name, zp, ys, ln in [
        ('Poros_1_Motor',  Z_G1, Y_S1_START - 2.0, (Y_S1_END - Y_S1_START) + 3.0),
        ('Poros_2_Ganda',  Z_G2, FRAME_Y_START - 0.8, (Y_S2_END - FRAME_Y_START) + 1.6),
        ('Poros_3_Ganda',  Z_G3, FRAME_Y_START - 0.8, (Y_S3_END - FRAME_Y_START) + 1.6),
        ('Poros_4_Output', Z_G4, FRAME_Y_START - 0.8, (Y_S3_END - FRAME_Y_START) + 1.4),
        ('Poros_5_Pivot',  Z_HEAD_PIVOT, Y_ROD_CENTER - 7.5, 11.2),
    ]:
        _, sc = create_component(root, name)
        add_cyl_y(sc, 0.0, zp, ys, ln, SHAFT_DIA)
        set_comp_appr(app, design, sc, (210, 215, 224), ['Chrome', 'Steel - Satin'])

    # --- 4 Gear Spur Involute (kuning cerah realistis dengan hub) ---
    ph_p, ph_w = 0.0, math.pi / Z_WHEEL

    g1_occ, g1 = create_component(root, 'Gear1_Pinion_12T')
    build_spur_gear_body(g1, 0.0, Z_G1, Y_S1_START, GEAR_WIDTH,
                         Z_PINION, GEAR_MODULE, PRESSURE_ANGLE_DEG,
                         phase_rad=ph_p, backlash_mm=BACKLASH,
                         hole_dia_mm=SHAFT_DIA + 0.05, hub_dia_mm=6.2)
    set_comp_appr(app, design, g1, (250, 196, 22), glossy=True)

    g2_occ, g2 = create_component(root, 'Gear2_Ganda_24T_12T')
    g2_b = build_spur_gear_body(g2, 0.0, Z_G2, Y_S1_START, GEAR_WIDTH,
                                Z_WHEEL, GEAR_MODULE, PRESSURE_ANGLE_DEG,
                                phase_rad=ph_w, backlash_mm=BACKLASH)
    # Aksen 4 lubang lightening pada Gear 2 (tampilan mekanik presisi!)
    for i in range(4):
        a = math.radians(45 + i * 90)
        cut_cyl_y(g2, g2_b, 7.2 * math.cos(a), Z_G2 + 7.2 * math.sin(a),
                  Y_S1_START - 0.3, GEAR_WIDTH + 0.6, 3.6)
    add_cyl_y(g2, 0.0, Z_G2, Y_S1_END, STAGE_GAP, 7.6,
              adsk.fusion.FeatureOperations.JoinFeatureOperation, g2_b)
    build_spur_gear_body(g2, 0.0, Z_G2, Y_S2_START, GEAR_WIDTH,
                         Z_PINION, GEAR_MODULE, PRESSURE_ANGLE_DEG,
                         phase_rad=ph_p, backlash_mm=BACKLASH, join_with_existing=True)
    cut_cyl_y(g2, g2.bRepBodies.item(0), 0.0, Z_G2, Y_S1_START - 0.5,
              (Y_S2_END - Y_S1_START) + 1.0, SHAFT_DIA + 0.20)
    set_comp_appr(app, design, g2, (250, 196, 22), glossy=True)

    g3_occ, g3 = create_component(root, 'Gear3_Ganda_24T_12T')
    g3_b = build_spur_gear_body(g3, 0.0, Z_G3, Y_S2_START, GEAR_WIDTH,
                                Z_WHEEL, GEAR_MODULE, PRESSURE_ANGLE_DEG,
                                phase_rad=ph_w, backlash_mm=BACKLASH)
    for i in range(4):
        a = math.radians(45 + i * 90)
        cut_cyl_y(g3, g3_b, 7.2 * math.cos(a), Z_G3 + 7.2 * math.sin(a),
                  Y_S2_START - 0.3, GEAR_WIDTH + 0.6, 3.6)
    add_cyl_y(g3, 0.0, Z_G3, Y_S2_END, STAGE_GAP, 7.6,
              adsk.fusion.FeatureOperations.JoinFeatureOperation, g3_b)
    build_spur_gear_body(g3, 0.0, Z_G3, Y_S3_START, GEAR_WIDTH,
                         Z_PINION, GEAR_MODULE, PRESSURE_ANGLE_DEG,
                         phase_rad=ph_p, backlash_mm=BACKLASH, join_with_existing=True)
    cut_cyl_y(g3, g3.bRepBodies.item(0), 0.0, Z_G3, Y_S2_START - 0.5,
              (Y_S3_END - Y_S2_START) + 1.0, SHAFT_DIA + 0.20)
    set_comp_appr(app, design, g3, (250, 196, 22), glossy=True)

    g4_occ, g4 = create_component(root, 'Gear4_Output_24T')
    g4_b = build_spur_gear_body(g4, 0.0, Z_G4, Y_S3_START, GEAR_WIDTH,
                                Z_WHEEL, GEAR_MODULE, PRESSURE_ANGLE_DEG,
                                phase_rad=ph_w, backlash_mm=BACKLASH,
                                hole_dia_mm=SHAFT_DIA + 0.05, hub_dia_mm=7.4)
    # 3 lubang lightening (jauhi area pin eksentrik di X = +2.0)
    for ang_deg in (120, 180, 240):
        a = math.radians(ang_deg)
        cut_cyl_y(g4, g4_b, 7.6 * math.cos(a), Z_G4 + 7.6 * math.sin(a),
                  Y_S3_START - 0.3, GEAR_WIDTH + 0.6, 3.8)
    # Pin eksentrik R = 2.0 mm (warna logam kontras!)
    ep = add_cyl_y(g4, ECCENTRIC_RADIUS, Z_G4, Y_S3_END - 0.1, ECCENTRIC_PIN_LEN + 0.1,
                   ECCENTRIC_PIN_DIA)
    set_body_appr(app, design, g4_b, (250, 178, 18), glossy=True)
    set_body_appr(app, design, ep, (215, 220, 228), ['Chrome', 'Steel - Satin'])

    # --- Batang Penggerak (Scotch-yoke bawah + fork atas) ---
    rod_occ, rod = create_component(root, 'Batang_Penggerak')
    ry = Y_ROD_CENTER - ROD_THICK / 2.0
    rb = add_box(rod, -YOKE_WIDTH / 2.0, ry, Z_G4 - YOKE_HEIGHT / 2.0,
                 +YOKE_WIDTH / 2.0, ry + ROD_THICK, Z_G4 + YOKE_HEIGHT / 2.0)
    add_box(rod, -ROD_WIDTH / 2.0, ry, Z_G4 + YOKE_HEIGHT / 2.0 - 0.5,
            +ROD_WIDTH / 2.0, ry + ROD_THICK, Z_HEAD_PIVOT - 4.0,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, rb)
    add_box(rod, -ROD_WIDTH / 2.0, ry, Z_HEAD_PIVOT - 4.2,
            LEVER_ARM + 4.0, ry + ROD_THICK, Z_HEAD_PIVOT + 4.2,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, rb)
    sw_b = 2.0 * ECCENTRIC_RADIUS + ECCENTRIC_PIN_DIA + 1.0
    sh_b = ECCENTRIC_PIN_DIA + TOLERANCE
    add_box(rod, -sw_b / 2.0, ry - 0.5, Z_G4 - sh_b / 2.0,
            +sw_b / 2.0, ry + ROD_THICK + 0.5, Z_G4 + sh_b / 2.0,
            adsk.fusion.FeatureOperations.CutFeatureOperation, rb)
    sh_t = 2.5 + TOLERANCE
    add_box(rod, LEVER_ARM - 2.4, ry - 0.5, Z_HEAD_PIVOT - sh_t / 2.0,
            LEVER_ARM + 2.4, ry + ROD_THICK + 0.5, Z_HEAD_PIVOT + sh_t / 2.0,
            adsk.fusion.FeatureOperations.CutFeatureOperation, rb)
    set_comp_appr(app, design, rod, (215, 222, 232), ['Steel - Satin'])

    # --- Kepala Sikat Bulat + Tuas (L = 5.0 mm) + Bulu Putih-Biru Realistis ---
    head_occ, head = create_component(root, 'Kepala_Sikat_Bulat')
    yh = Y_ROD_CENTER - 4.8
    hb = add_cyl_y(head, 0.0, Z_HEAD_PIVOT, yh, 3.0, 6.8)
    add_box(head, 0.0, yh, Z_HEAD_PIVOT - 1.9, LEVER_ARM + 1.6, yh + 3.0, Z_HEAD_PIVOT + 1.9,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, hb)
    add_cyl_y(head, LEVER_ARM, Z_HEAD_PIVOT, yh + 2.8, (ry + ROD_THICK + 0.4) - (yh + 2.8),
              2.5, adsk.fusion.FeatureOperations.JoinFeatureOperation, hb)
    cut_cyl_y(head, hb, 0.0, Z_HEAD_PIVOT, yh - 0.5, 4.0, SHAFT_DIA + 0.15)
    # Cakram bulat pembawa bulu + ring aksen biru muda
    cup = add_cyl_y(head, 0.0, Z_HEAD_PIVOT, -5.2, 4.6, 14.8)
    add_cyl_y(head, 0.0, Z_HEAD_PIVOT, -0.8, yh + 1.0, 5.4,
              adsk.fusion.FeatureOperations.JoinFeatureOperation, cup)
    ring = add_cyl_y(head, 0.0, Z_HEAD_PIVOT, -5.6, 0.5, 13.8)
    cut_cyl_y(head, ring, 0.0, Z_HEAD_PIVOT, -6.0, 1.4, 12.2)

    set_body_appr(app, design, hb, (240, 244, 249), glossy=True)
    set_body_appr(app, design, cup, (248, 250, 253), glossy=True)
    set_body_appr(app, design, ring, (38, 142, 232), glossy=True)

    # Bulu sikat 3 lapis (putih luar + biru tengah + putih pusat)
    br_len = 9.0
    yb = -5.2 - br_len
    for i in range(14):
        ang = 2.0 * math.pi * i / 14.0
        tb = add_cyl_y(head, 5.3 * math.cos(ang), Z_HEAD_PIVOT + 5.3 * math.sin(ang),
                       yb, br_len + 0.5, 1.65)
        set_body_appr(app, design, tb, (250, 252, 255), glossy=False)
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        tb = add_cyl_y(head, 3.0 * math.cos(ang), Z_HEAD_PIVOT + 3.0 * math.sin(ang),
                       yb - 0.5, br_len + 1.0, 1.65)
        set_body_appr(app, design, tb, (28, 128, 232), glossy=False)
    cb = add_cyl_y(head, 0.0, Z_HEAD_PIVOT, yb - 0.3, br_len + 0.8, 2.0)
    set_body_appr(app, design, cb, (250, 252, 255), glossy=False)

    return frame_occ, g1_occ, g2_occ, g3_occ, g4_occ, rod_occ, head_occ


# =============================================================================
# 2. KOMPONEN ELEKTRONIK DETAIL TINGGI
# =============================================================================
def build_electronics(root, app, design):
    # --- Box Baterai 2-slot + rib penguat ---
    _, holder = create_component(root, 'Box_Baterai_2Slot')
    hb = add_box(holder, -19.5, -10.5, 6.0, +19.5, +10.5, 76.0)
    add_box(holder, -18.2, -10.8, 8.8, +18.2, +5.2, 73.2,
            adsk.fusion.FeatureOperations.CutFeatureOperation, hb)
    # Sekat pemisah tengah antar sel
    add_box(holder, -0.5, -5.0, 8.8, +0.5, +10.2, 73.2,
            adsk.fusion.FeatureOperations.JoinFeatureOperation, hb)
    # Dudukan pegas bawah
    for xc in (-9.5, +9.5):
        add_cyl_z(holder, xc, -1.0, 7.6, 1.6, 8.0,
                  adsk.fusion.FeatureOperations.JoinFeatureOperation, hb)
    set_comp_appr(app, design, holder, (34, 38, 44), glossy=False)

    # --- 2x 18650 (kutub metal + ring isolator + sabuk label + tab nikel seri) ---
    for idx, xc in enumerate((-9.5, +9.5), start=1):
        _, bat = create_component(root, f'Baterai_18650_{idx}')
        cell = add_cyl_z(bat, xc, -1.0, 9.5, 62.8, 18.2)
        set_body_appr(app, design, cell, (28, 118, 215), glossy=True)
        # Label band putih
        lbl = add_cyl_z(bat, xc, -1.0, 34.0, 14.0, 18.35)
        set_body_appr(app, design, lbl, (238, 242, 248), glossy=True)
        # Ring isolator hitam
        ins = add_cyl_z(bat, xc, -1.0, 72.1, 0.8, 16.5)
        set_body_appr(app, design, ins, (25, 28, 32), glossy=False)
        # Kutub positif & negatif metal
        z_pos = 72.5 if idx == 1 else 8.4
        cap_m = add_cyl_z(bat, xc, -1.0, z_pos, 1.4, 7.2)
        set_body_appr(app, design, cap_m, (212, 216, 224), ['Chrome', 'Steel - Satin'])
    # Tab nikel penghubung seri di atas/bawah
    _, tab = create_component(root, 'Tab_Nikel_Seri')
    t1 = add_box(tab, -12.0, -3.2, 74.0, +12.0, +1.2, 74.6)
    set_body_appr(app, design, t1, (205, 210, 216), ['Steel - Satin'])

    # --- BMS 2S (PCB + IC proteksi + 2 MOSFET + resistor + pad emas) ---
    _, bms = create_component(root, 'BMS_2S')
    bp = add_box(bms, -18.5, -4.5, 78.0, -3.5, -2.7, 102.0)
    set_body_appr(app, design, bp, (16, 118, 56), glossy=False)
    ic1 = add_box(bms, -13.5, -6.0, 90.0, -8.5, -4.5, 95.0)
    set_body_appr(app, design, ic1, (26, 28, 32), glossy=False)
    for zm in (82.0, 86.0):
        mf = add_box(bms, -14.5, -5.8, zm, -10.5, -4.5, zm + 2.6)
        set_body_appr(app, design, mf, (30, 32, 36), glossy=False)
    for zp in (80.0, 88.0, 96.0, 100.0):
        pd = add_box(bms, -18.0, -4.7, zp, -15.8, -2.5, zp + 1.4)
        set_body_appr(app, design, pd, (218, 178, 62), ['Brass - Polished'])

    # --- Modul Charger 2S USB-C (shell logam + rongga + induktor + kapasitor + LED) ---
    _, chg = create_component(root, 'Charger_2S_USBC')
    cp = add_box(chg, +3.5, -4.5, 78.0, +18.5, -2.7, 98.0)
    set_body_appr(app, design, cp, (18, 124, 60), glossy=False)
    shell = add_box(chg, +6.5, -8.2, 77.6, +15.5, -4.5, 81.2)
    add_box(chg, +7.2, -8.5, 78.3, +14.8, -6.0, 80.5,
            adsk.fusion.FeatureOperations.CutFeatureOperation, shell)
    set_body_appr(app, design, shell, (205, 210, 218), ['Chrome', 'Steel - Satin'])
    ci = add_box(chg, +7.5, -6.8, 86.0, +12.5, -4.5, 91.0)
    set_body_appr(app, design, ci, (52, 56, 62), glossy=False)
    c_cap = add_cyl_y(chg, +15.5, 92.0, -6.8, 2.3, 3.6)
    set_body_appr(app, design, c_cap, (195, 200, 208), ['Aluminum - Satin'])
    led_c = add_box(chg, +5.5, -5.2, 95.5, +6.8, -4.5, 96.8)
    set_body_appr(app, design, led_c, (255, 65, 45), glossy=True)

    # --- Buck Converter Mini (induktor kubus + kapasitor + trimpot kuningan) ---
    _, buck = create_component(root, 'Buck_Converter_5V')
    bkp = add_box(buck, -17.5, +2.0, 79.0, -1.0, +3.6, 94.0)
    set_body_appr(app, design, bkp, (18, 114, 54), glossy=False)
    ind = add_box(buck, -13.0, +3.6, 83.0, -6.0, +7.6, 90.0)
    set_body_appr(app, design, ind, (55, 60, 68), glossy=False)
    pot = add_box(buck, -16.8, +3.6, 80.5, -14.0, +5.6, 84.5)
    set_body_appr(app, design, pot, (30, 95, 205), glossy=True)
    pscr = add_cyl_y(buck, -15.4, 82.5, +5.4, 0.8, 1.5)
    set_body_appr(app, design, pscr, (220, 180, 60), ['Brass - Polished'])
    bcap = add_cyl_y(buck, -3.5, 89.5, +3.6, 3.6, 3.8)
    set_body_appr(app, design, bcap, (35, 40, 46), glossy=True)

    # --- ESP32-C3 Super Mini (RF shield, USB-C, tombol BOOT/RST, castellated pads) ---
    _, esp = create_component(root, 'ESP32_C3_SuperMini')
    ep = add_box(esp, -9.0, -9.5, 82.0, +9.0, -7.9, 104.5)
    set_body_appr(app, design, ep, (16, 130, 62), glossy=False)
    rf = add_box(esp, -5.6, -11.5, 88.5, +5.6, -9.5, 99.5)
    set_body_appr(app, design, rf, (212, 218, 224), ['Chrome', 'Steel - Satin'])
    eusb = add_box(esp, -4.4, -10.8, 81.2, +4.4, -7.9, 84.4)
    set_body_appr(app, design, eusb, (195, 200, 208), ['Steel - Satin'])
    for bx in (-5.5, +5.5):
        bt = add_box(esp, bx - 1.1, -10.3, 84.8, bx + 1.1, -9.5, 86.8)
        set_body_appr(app, design, bt, (225, 228, 232), ['Chrome'])
    # Baris pad emas di kiri & kanan PCB
    for i in range(7):
        zp = 84.0 + i * 2.8
        for sx in (-8.8, +7.6):
            pd = add_box(esp, sx, -9.6, zp, sx + 1.2, -7.8, zp + 1.1)
            set_body_appr(app, design, pd, (220, 180, 60), ['Brass - Polished'])

    # --- Driver Motor DRV8833 (IC QFN + pin header emas) ---
    _, drv = create_component(root, 'Driver_Motor_DRV8833')
    dp = add_box(drv, +2.0, +2.0, 82.0, +18.0, +3.6, 100.5)
    set_body_appr(app, design, dp, (18, 122, 58), glossy=False)
    dic = add_box(drv, +7.2, +3.6, 88.2, +12.8, +5.0, 93.8)
    set_body_appr(app, design, dic, (26, 28, 32), glossy=False)
    for i in range(6):
        zp = 84.2 + i * 2.54
        for sx in (+2.6, +16.4):
            pin = add_box(drv, sx, +3.6, zp, sx + 0.9, +6.6, zp + 0.9)
            set_body_appr(app, design, pin, (220, 180, 60), ['Brass - Polished'])

    # --- Motor DC N20 6V (~3000 RPM) ---
    _, mot = create_component(root, 'Motor_DC_N20')
    mb = add_box(mot, -6.0, -14.0, Z_G1 - 5.0, +6.0, -2.0, Z_G1 + 5.0)
    set_body_appr(app, design, mb, (198, 204, 212), ['Chrome', 'Steel - Satin'])
    ec = add_box(mot, -5.6, -15.2, Z_G1 - 4.6, +5.6, -14.0, Z_G1 + 4.6)
    set_body_appr(app, design, ec, (32, 35, 40), glossy=False)
    # 2 terminal tembaga motor
    for tx in (-2.8, +2.8):
        tr = add_box(mot, tx - 0.8, -16.4, Z_G1 - 0.6, tx + 0.8, -15.2, Z_G1 + 0.6)
        set_body_appr(app, design, tr, (215, 130, 58), ['Brass - Polished'])
    # Collar kuningan depan motor
    col = add_cyl_y(mot, 0.0, Z_G1, -2.0, 0.8, 5.4)
    set_body_appr(app, design, col, (212, 168, 65), ['Brass - Polished'])

    # --- Jalur Kabel Berwarna ---
    _, wires = create_component(root, 'Jalur_Kabel')
    for xw, yw, zw, hw, dw, rgb in [
        (-16.2, -0.5, 73.0, 27.0, 1.5, (225, 36, 36)),   # + Baterai -> BMS
        (+16.2, -0.5, 73.0, 27.0, 1.5, (26, 28, 32)),    # - Baterai -> BMS
        (-4.5,  +0.2, 85.0, 20.0, 1.2, (240, 185, 25)),  # 5V Buck -> ESP32
        (+4.8,  +1.0, 95.0, 15.0, 1.2, (32, 128, 232)),  # PWM ESP32 -> DRV8833
        (-2.6, -12.0, 96.0, 14.0, 1.2, (235, 135, 25)),  # DRV -> Motor +
        (+2.6, -12.0, 96.0, 14.0, 1.2, (95, 65, 45)),    # DRV -> Motor -
    ]:
        wb = add_cyl_z(wires, xw, yw, zw, hw, dw)
        set_body_appr(app, design, wb, rgb, glossy=True)


# =============================================================================
# 3. CASING MODERN HALUS, GRIP KARET BERUSUK, JENDELA BERBEZEL, LEHER MENYATU
# =============================================================================
def build_casing(root, app, design):
    ow, od = HANDLE_W, HANDLE_D
    iw, id_ = HANDLE_W - 2.0 * WALL_T, HANDLE_D - 2.0 * WALL_T

    # --- Casing Depan (putih mutiara mulus tanpa garis lipatan!) ---
    _, c_front = create_component(root, 'Casing_Depan')
    sk_fo = c_front.sketches.add(plane_xy(c_front, CAP_H))
    add_smooth_oval_sketch(sk_fo, ow, od)
    bf = extrude_prof(c_front, sk_fo.profiles.item(0), HANDLE_BODY_TOP_Z - CAP_H)
    add_box(c_front, -ow, 0.0, CAP_H - 1.0, +ow, +od, HANDLE_BODY_TOP_Z + 1.0,
            adsk.fusion.FeatureOperations.CutFeatureOperation, bf)
    sk_fi = c_front.sketches.add(plane_xy(c_front, CAP_H - 0.5))
    add_smooth_oval_sketch(sk_fi, iw, id_)
    extrude_prof(c_front, sk_fi.profiles.item(0), HANDLE_BODY_TOP_Z - CAP_H - 2.0,
                 adsk.fusion.FeatureOperations.CutFeatureOperation, bf)
    cut_cyl_y(c_front, bf, 0.0, Z_BUTTON, -od / 2.0 - 1.5, 6.0, 14.6)
    for _, lz, _ in LED_Z_LIST:
        cut_cyl_y(c_front, bf, 0.0, lz, -od / 2.0 - 1.5, 6.0, 2.5)
    fillet_z_caps(c_front, bf, [CAP_H, HANDLE_BODY_TOP_Z], 0.8)
    set_comp_appr(app, design, c_front, (248, 249, 252), glossy=True)

    # --- Casing Belakang (putih mutiara + jendela transparan lebar) ---
    _, c_back = create_component(root, 'Casing_Belakang')
    sk_bo = c_back.sketches.add(plane_xy(c_back, CAP_H))
    add_smooth_oval_sketch(sk_bo, ow, od)
    bb = extrude_prof(c_back, sk_bo.profiles.item(0), HANDLE_BODY_TOP_Z - CAP_H)
    add_box(c_back, -ow, -od, CAP_H - 1.0, +ow, 0.0, HANDLE_BODY_TOP_Z + 1.0,
            adsk.fusion.FeatureOperations.CutFeatureOperation, bb)
    sk_bi = c_back.sketches.add(plane_xy(c_back, CAP_H - 0.5))
    add_smooth_oval_sketch(sk_bi, iw, id_)
    extrude_prof(c_back, sk_bi.profiles.item(0), HANDLE_BODY_TOP_Z - CAP_H - 2.0,
                 adsk.fusion.FeatureOperations.CutFeatureOperation, bb)
    # Bukaan jendela gear belakang
    add_box(c_back, -14.2, id_ / 2.0 - 3.0, 104.0, +14.2, od / 2.0 + 2.0, 178.0,
            adsk.fusion.FeatureOperations.CutFeatureOperation, bb)
    screw_pts = [(-17.2, 22.0), (+17.2, 22.0), (-17.2, 162.0), (+17.2, 162.0)]
    for sx, sz in screw_pts:
        cut_cyl_y(c_back, bb, sx, sz, od / 2.0 - 5.0, 7.0, 2.4)
    fillet_z_caps(c_back, bb, [CAP_H, HANDLE_BODY_TOP_Z], 0.8)
    set_comp_appr(app, design, c_back, (246, 248, 252), glossy=True)

    # --- 4 Sekrup M2 Chrome ---
    for i, (sx, sz) in enumerate(screw_pts, start=1):
        _, sc = create_component(root, f'Sekrup_M2_{i}')
        sb = add_cyl_y(sc, sx, sz, od / 2.0 - 5.5, 5.5, 2.0)
        add_cyl_y(sc, sx, sz, od / 2.0 - 1.0, 1.5, 3.8,
                  adsk.fusion.FeatureOperations.JoinFeatureOperation, sb)
        set_comp_appr(app, design, sc, (210, 215, 222), ['Chrome', 'Steel - Satin'])

    # --- Bezel + Jendela Transparan Gear ---
    _, win = create_component(root, 'Jendela_Transparan_Gear')
    bz = add_box(win, -15.2, od / 2.0 - 2.0, 103.0, +15.2, od / 2.0 - 0.1, 179.0)
    add_box(win, -13.6, od / 2.0 - 2.5, 104.6, +13.6, od / 2.0 + 0.5, 177.4,
            adsk.fusion.FeatureOperations.CutFeatureOperation, bz)
    set_body_appr(app, design, bz, (48, 54, 64), glossy=False)
    glass = add_box(win, -13.7, od / 2.0 - 1.8, 104.5, +13.7, od / 2.0 - 0.4, 177.5)
    set_body_appr(app, design, glass, (210, 236, 252), ['Acrylic (Clear)', 'Glass - Clear'])

    # --- Grip Karet Ergonomis dengan Rusuk Anti-Selip ---
    for side, sgn in (('Kiri', -1.0), ('Kanan', +1.0)):
        _, grip = create_component(root, f'Grip_Karet_{side}')
        x1 = sgn * (ow / 2.0 - 0.8)
        x2 = sgn * (ow / 2.0 + 0.9)
        gb = add_box(grip, min(x1, x2), -6.5, 24.0, max(x1, x2), +6.5, 156.0)
        # Rusuk horizontal anti-selip
        rx1 = sgn * (ow / 2.0 + 0.7)
        rx2 = sgn * (ow / 2.0 + 1.45)
        for z_r in range(30, 152, 8):
            add_box(grip, min(rx1, rx2), -5.2, z_r, max(rx1, rx2), +5.2, z_r + 2.6,
                    adsk.fusion.FeatureOperations.JoinFeatureOperation, gb)
        set_comp_appr(app, design, grip, (46, 54, 66), ['Rubber - Soft', 'Silicone'])

    # --- Tutup Baterai Bawah (oval mulus + ring aksen chrome) ---
    _, cap = create_component(root, 'Tutup_Baterai')
    sk_c = cap.sketches.add(plane_xy(cap, 0.0))
    add_smooth_oval_sketch(sk_c, ow, od)
    cb = extrude_prof(cap, sk_c.profiles.item(0), CAP_H)
    sk_lip = cap.sketches.add(plane_xy(cap, CAP_H))
    add_smooth_oval_sketch(sk_lip, iw - TOLERANCE, id_ - TOLERANCE)
    extrude_prof(cap, sk_lip.profiles.item(0), 2.8,
                 adsk.fusion.FeatureOperations.JoinFeatureOperation, cb)
    fillet_z_caps(cap, cb, [0.0], 2.0)
    set_comp_appr(app, design, cap, (240, 243, 248), glossy=True)

    # --- Bahu Concave 3-Seksi + Leher Ramping + Shroud Kepala Sikat ---
    _, neck = create_component(root, 'Leher_Sikat')
    sk_n1 = neck.sketches.add(plane_xy(neck, HANDLE_BODY_TOP_Z))
    add_smooth_oval_sketch(sk_n1, ow, od)
    sk_n2 = neck.sketches.add(plane_xy(neck, NECK_MID_Z))
    add_smooth_oval_sketch(sk_n2, 24.5, 20.5)
    sk_n3 = neck.sketches.add(plane_xy(neck, NECK_BOT_Z))
    sk_n3.sketchCurves.sketchCircles.addByCenterRadius(pt_xy(sk_n3, 0.0, 0.0), (NECK_OD / 2.0) * MM)
    li = neck.features.loftFeatures.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    li.loftSections.add(sk_n1.profiles.item(0))
    li.loftSections.add(sk_n2.profiles.item(0))
    li.loftSections.add(sk_n3.profiles.item(0))
    nb = neck.features.loftFeatures.add(li).bodies.item(0)
    # Tabung leher vertikal menyatu hingga ke belakang kepala sikat
    add_cyl_z(neck, 0.0, 0.0, NECK_BOT_Z, NECK_TOP_Z - NECK_BOT_Z, NECK_OD,
              adsk.fusion.FeatureOperations.JoinFeatureOperation, nb)
    # Shroud pelindung belakang kepala sikat agar tidak terlihat mengambang!
    add_cyl_y(neck, 0.0, Z_HEAD_PIVOT, 0.2, 12.2, 16.4,
              adsk.fusion.FeatureOperations.JoinFeatureOperation, nb)
    # Rongga dalam leher untuk batang penggerak
    add_cyl_z(neck, 0.0, 0.0, HANDLE_BODY_TOP_Z - 1.0, (NECK_TOP_Z - HANDLE_BODY_TOP_Z) + 1.5,
              NECK_ID, adsk.fusion.FeatureOperations.CutFeatureOperation, nb)
    set_comp_appr(app, design, neck, (248, 250, 253), glossy=True)

    # --- Tombol Power Recessed (Bezel Chrome + Cap Karet Dome) ---
    _, btn = create_component(root, 'Tombol_Power')
    ring_b = add_cyl_y(btn, 0.0, Z_BUTTON, -od / 2.0 - 0.5, 2.0, 15.6)
    cut_cyl_y(btn, ring_b, 0.0, Z_BUTTON, -od / 2.0 - 1.0, 3.0, 13.0)
    set_body_appr(app, design, ring_b, (210, 215, 224), ['Chrome'])
    cap_b = add_cyl_y(btn, 0.0, Z_BUTTON, -od / 2.0 - 0.9, 3.2, 12.6)
    set_body_appr(app, design, cap_b, (42, 48, 58), ['Rubber - Soft'])

    # --- 5 LED Indikator Vertikal ---
    for lname, lz, lrgb in LED_Z_LIST:
        _, lc = create_component(root, lname)
        add_cyl_y(lc, 0.0, lz, -od / 2.0 - 0.3, 2.2, 2.2)
        set_comp_appr(app, design, lc, lrgb, glossy=True)


# =============================================================================
# 4. JOINTS + JOINT LIMITS + MOTION LINKS (SEMUA GEAR BERKORELASI!)
# =============================================================================
def create_revolute_joint(root_comp, moving_occ, fixed_occ, x_mm, y_mm, z_mm, name,
                          min_deg=None, max_deg=None):
    pt_world = adsk.core.Point3D.create(x_mm * MM, y_mm * MM, z_mm * MM)
    sk0 = moving_occ.component.sketches.add(moving_occ.component.xZConstructionPlane)
    g0 = adsk.fusion.JointGeometry.createByPoint(sk0.sketchPoints.add(sk0.modelToSketchSpace(pt_world)))
    sk1 = fixed_occ.component.sketches.add(fixed_occ.component.xZConstructionPlane)
    g1 = adsk.fusion.JointGeometry.createByPoint(sk1.sketchPoints.add(sk1.modelToSketchSpace(pt_world)))
    ji = root_comp.joints.createInput(g0, g1)
    ji.setAsRevoluteJointMotion(adsk.fusion.JointDirections.ZAxisJointDirection)
    j = root_comp.joints.add(ji)
    j.name = name
    if min_deg is not None and max_deg is not None:
        try:
            lim = j.jointMotion.rotationLimits
            lim.isMinimumValueEnabled = True
            lim.minimumValue = math.radians(min_deg)
            lim.isMaximumValueEnabled = True
            lim.maximumValue = math.radians(max_deg)
        except Exception:
            pass
    return j


def create_slider_joint(root_comp, moving_occ, fixed_occ, x_mm, y_mm, z_mm, name,
                        min_mm=None, max_mm=None):
    pt_world = adsk.core.Point3D.create(x_mm * MM, y_mm * MM, z_mm * MM)
    sk0 = moving_occ.component.sketches.add(moving_occ.component.xZConstructionPlane)
    g0 = adsk.fusion.JointGeometry.createByPoint(sk0.sketchPoints.add(sk0.modelToSketchSpace(pt_world)))
    sk1 = fixed_occ.component.sketches.add(fixed_occ.component.xZConstructionPlane)
    g1 = adsk.fusion.JointGeometry.createByPoint(sk1.sketchPoints.add(sk1.modelToSketchSpace(pt_world)))
    ji = root_comp.joints.createInput(g0, g1)
    ji.setAsSliderJointMotion(adsk.fusion.JointDirections.YAxisJointDirection)
    j = root_comp.joints.add(ji)
    j.name = name
    if min_mm is not None and max_mm is not None:
        try:
            lim = j.jointMotion.slideLimits
            lim.isMinimumValueEnabled = True
            lim.minimumValue = min_mm * MM
            lim.isMaximumValueEnabled = True
            lim.maximumValue = max_mm * MM
        except Exception:
            pass
    return j


def try_add_motion_links(root_comp, jd):
    """Mencoba memasang Motion Links otomatis lewat Fusion 360 API agar semua gear berkorelasi."""
    if not hasattr(root_comp, 'motionLinks'):
        return 0
    created = 0
    pairs = [
        ('g1', 'g2', '360 deg', '180 deg', True),
        ('g2', 'g3', '360 deg', '180 deg', True),
        ('g3', 'g4', '360 deg', '180 deg', True),
    ]
    for k1, k2, v1, v2, rev in pairs:
        try:
            j1, j2 = jd.get(k1), jd.get(k2)
            if not j1 or not j2:
                continue
            inp = root_comp.motionLinks.createInput(j1, j2)
            inp.valueOne = adsk.core.ValueInput.createByString(v1)
            inp.valueTwo = adsk.core.ValueInput.createByString(v2)
            inp.isReversed = rev
            root_comp.motionLinks.add(inp)
            created += 1
        except Exception:
            pass
    return created


def animate_mechanism(app, jd, cycles=2, steps_per_cycle=48, delay_sec=0.018):
    if not all(k in jd for k in ('g1', 'g2', 'g3', 'g4', 'rod', 'head')):
        return
    total = cycles * steps_per_cycle
    for step in range(total + 1):
        theta4 = (2.0 * math.pi) * (step / steps_per_cycle)
        jd['g4'].jointMotion.rotationValue = theta4
        jd['g3'].jointMotion.rotationValue = -2.0 * theta4
        jd['g2'].jointMotion.rotationValue = +4.0 * theta4
        jd['g1'].jointMotion.rotationValue = -8.0 * theta4

        stroke_mm = ECCENTRIC_RADIUS * math.sin(theta4)
        jd['rod'].jointMotion.slideValue = stroke_mm * MM
        jd['head'].jointMotion.rotationValue = math.asin(max(-1.0, min(1.0, stroke_mm / LEVER_ARM)))

        app.activeViewport.refresh()
        adsk.doEvents()
        if delay_sec > 0:
            time.sleep(delay_sec)

    for k in ('g1', 'g2', 'g3', 'g4', 'head'):
        jd[k].jointMotion.rotationValue = 0.0
    jd['rod'].jointMotion.slideValue = 0.0
    app.activeViewport.refresh()


# =============================================================================
# MAIN
# =============================================================================
def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            ui.messageBox('Tidak ada dokumen Fusion 360 aktif.')
            return

        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        if hasattr(design, 'designIntent') and hasattr(adsk.fusion, 'DesignIntentTypes'):
            if design.designIntent == adsk.fusion.DesignIntentTypes.PartDesignIntentType:
                switched = False
                for nm in ('HybridDesignIntentType', 'AssemblyDesignIntentType'):
                    try:
                        design.designIntent = getattr(adsk.fusion.DesignIntentTypes, nm)
                        switched = True
                        break
                    except Exception:
                        pass
                if not switched:
                    ui.messageBox('Buka dokumen baru tipe Hybrid / Assembly terlebih dahulu.')
                    return

        root = design.rootComponent

        frame_occ, g1_occ, g2_occ, g3_occ, g4_occ, rod_occ, head_occ = build_mechanism(root, app, design)
        build_electronics(root, app, design)
        build_casing(root, app, design)

        jd = {}
        links_made = 0
        try:
            max_deg = math.degrees(math.asin(ECCENTRIC_RADIUS / LEVER_ARM))
            jd['g1'] = create_revolute_joint(root, g1_occ, frame_occ, 0.0, 0.0, Z_G1, 'Rev_Gear1_Pinion')
            jd['g2'] = create_revolute_joint(root, g2_occ, frame_occ, 0.0, 0.0, Z_G2, 'Rev_Gear2_Ganda')
            jd['g3'] = create_revolute_joint(root, g3_occ, frame_occ, 0.0, 0.0, Z_G3, 'Rev_Gear3_Ganda')
            jd['g4'] = create_revolute_joint(root, g4_occ, frame_occ, 0.0, 0.0, Z_G4, 'Rev_Gear4_Output')
            jd['rod'] = create_slider_joint(root, rod_occ, frame_occ, 0.0, Y_ROD_CENTER, Z_G4,
                                            'Slide_Batang_Penggerak', -ECCENTRIC_RADIUS, +ECCENTRIC_RADIUS)
            jd['head'] = create_revolute_joint(root, head_occ, frame_occ, 0.0, Y_ROD_CENTER, Z_HEAD_PIVOT,
                                               'Rev_Kepala_Sikat', -max_deg, +max_deg)
            links_made = try_add_motion_links(root, jd)
        except Exception as je:
            ui.messageBox(f'Peringatan joint:\n{je}')

        app.activeViewport.fit()
        adsk.doEvents()

        if RUN_ANIMATION and len(jd) == 6:
            animate_mechanism(app, jd, ANIM_CYCLES, ANIM_STEPS_PER_CYCLE, ANIM_DELAY_SEC)

        export_msg = ''
        if AUTO_EXPORT_F3D:
            try:
                out_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                f3d_path = os.path.join(out_dir, 'Sikat_Gigi_Elektrik_Full.f3d')
                opts = design.exportManager.createFusionArchiveExportOptions(f3d_path)
                design.exportManager.execute(opts)
                export_msg = f'\n\nFile .f3d tersimpan di:\n{f3d_path}'
            except Exception as ee:
                export_msg = f'\n\n(Info export .f3d: {ee})'

        ml_info = (f'{links_made} Motion Link otomatis terpasang (semua gear berkorelasi!).'
                   if links_made > 0
                   else 'Pasang Motion Link manual di Assemble → Motion Link:\n'
                        '  Rev_Gear1 ↔ Rev_Gear2 (360° : 180°, Reverse)\n'
                        '  Rev_Gear2 ↔ Rev_Gear3 (360° : 180°, Reverse)\n'
                        '  Rev_Gear3 ↔ Rev_Gear4 (360° : 180°, Reverse)')

        ui.messageBox(
            'MODEL SIKAT GIGI ELEKTRIK (EDISI DETAIL & MODERN) SELESAI!\n\n'
            f'• Motion Link: {ml_info}\n'
            '• Joint Limit: Kepala sikat terkunci ±23.58°, batang ±2.0 mm\n'
            '• Casing oval halus putih mutiara + grip berusuk + bezel jendela transparan\n'
            '• Semua komponen elektronik detail tinggi (ESP32, DRV8833, BMS, Charger, Buck, N20, 2x 18650)'
            + export_msg
        )
    except Exception:
        if ui:
            ui.messageBox(f'Error:\n{traceback.format_exc()}')
