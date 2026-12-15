#!/usr/bin/env python3
"""Generate ZeroOne OS ('0ne') 60fps Dynamic Monet Bootanimation (AMOLED Dark + Pure White).

Flagship choreography built around the slashed-zero '0ne' identity:
  - part0 (108f @ 60fps): Diagonal Monet light slash cuts cleanly through center -> sculpted '0'
                          ring emerges symmetrically with crisp negative-space gap -> slashed '0'
                          glides left as geometric 'ne' reveals beside it to form '0ne' ->
                          minimal shimmer bar fades in cleanly underneath.
  - part1 ( 96f @ 60fps): Seamless calm luxury loop: gentle micro-breath + diagonal specular
                          sheen along the Monet slash + subtle OLED ambient aura + quiet glide bar.
  - part2 ( 36f @ 60fps): Smooth scale-up & dissolve handoff into the lockscreen.

Outputs exact Android BootAnimationShaders.h Dynamic Monet RGBA channel masks:
  - R channel = color0 (Monet primary accent, start #7AA2FF)
  - G channel = color1 (Monet secondary accent, start #A78BFA)
  - B, A      = neutral luminance when all 4 channels >= 0.05 (useWhiteMask=1)
"""

import io
import math
import os
import sys
import zipfile
from multiprocessing import Pool, cpu_count

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 2160
FPS = 60

N_PART0 = 108
N_PART1 = 96
N_PART2 = 36

# Ice-blue / soft-indigo start palette matching Concept 2 before wallpaper Monet fades in
START_C0_HEX = "#7AA2FF"
START_C1_HEX = "#A78BFA"
START_C2_HEX = "#000000"
START_C3_HEX = "#000000"

# Active central ROI covering '0ne' wordmark, ambient aura, caption, and shimmer bar
ROI_X0, ROI_X1 = 80, 1000
ROI_Y0, ROI_Y1 = 620, 1520
RW = ROI_X1 - ROI_X0
RH = ROI_Y1 - ROI_Y0

_GX, _GY = np.meshgrid(
    np.arange(ROI_X0, ROI_X1, dtype=np.float32),
    np.arange(ROI_Y0, ROI_Y1, dtype=np.float32),
)

CX = 540.0
CY = 1030.0
TAU = 2.0 * math.pi

# Final '0ne' wordmark layout (visually balanced around CX = 540)
# '0' ring: outer w=144 (centerline hw=57, stroke half=15 -> 30px crisp stroke), outer h=212 (hh=91)
ZERO_FINAL_X = 356.0
ZERO_HW = 57.0
ZERO_HH = 91.0
ZERO_STROKE_H = 15.0
SLASH_HALF_V = 18.0
GAP_HALF_V = 30.5
SLASH_DX = 96.0  # extends cleanly beyond the '0' ring horizontally (-96..+96)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out_cubic(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = clamp(t)
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_quint(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 5


def spring_out(t, omega=8.8, zeta=0.74):
    t = clamp(t)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    wd = omega * math.sqrt(max(1e-6, 1.0 - zeta * zeta))
    val = 1.0 - math.exp(-zeta * omega * t) * (
        math.cos(wd * t) + (zeta * omega / wd) * math.sin(wd * t)
    )
    end_val = 1.0 - math.exp(-zeta * omega) * (
        math.cos(wd) + (zeta * omega / wd) * math.sin(wd)
    )
    return val / end_val


def sd_stadium(px, py, cx, cy, half_w, half_h):
    if half_h >= half_w:
        r = half_w
        seg_half = max(0.0, half_h - r)
        dx = px - cx
        dy = np.clip(py - cy, -seg_half, seg_half)
        return np.hypot(dx, (py - cy) - dy) - r
    r = half_h
    seg_half = max(0.0, half_w - r)
    dx = np.clip(px - cx, -seg_half, seg_half)
    dy = py - cy
    return np.hypot((px - cx) - dx, dy) - r


def sd_box(px, py, cx, cy, hw, hh, r=0.0):
    qx = np.abs(px - cx) - (hw - r)
    qy = np.abs(py - cy) - (hh - r)
    outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
    inside = np.minimum(np.maximum(qx, qy), 0.0)
    return outside + inside - r


def aa_fill(sd, feather=1.35):
    return np.clip(0.5 - sd / feather, 0.0, 1.0)


def aa_stroke(sd, half_thickness, feather=1.35):
    return aa_fill(np.abs(sd) - half_thickness, feather)


def glow(px, py, cx, cy, sigma, amount):
    return np.exp(-((px - cx) ** 2 + (py - cy) ** 2) / (sigma * sigma)) * amount


def slash_sdf(px, py, cx, cy, x_min, x_max, half_v):
    """Exact beveled-vertical parallelogram SDF along 45-deg line (py-cy) = -(px-cx)."""
    dx_l = x_min - px
    dx_r = px - x_max
    sd_diag = (np.abs((py - cy) + (px - cx)) - half_v) / math.sqrt(2.0)
    return np.maximum(np.maximum(dx_l, dx_r), sd_diag)


def _load_font(size_px, weight=720):
    candidates = [
        os.environ.get("ZEROONE_FONT_PATH", ""),
        os.path.expanduser("~/zeroone-os-17/external/google-fonts/google-sans-flex/GoogleSansFlex-Regular.ttf"),
        "/serverhive5/fxrds15/zeroone-os-17/external/google-fonts/google-sans-flex/GoogleSansFlex-Regular.ttf",
        os.path.expanduser("~/zeroone-os-17/external/roboto-flex-fonts/RobotoFlex-Regular.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            try:
                font = ImageFont.truetype(path, size_px)
                try:
                    axes = font.get_variation_axes()
                    vals = []
                    for ax in axes:
                        name = ax.get("name", b"").decode("utf-8", "ignore").lower()
                        if "weight" in name or name == "wght":
                            vals.append(max(ax["minimum"], min(ax["maximum"], weight)))
                        else:
                            vals.append(ax["default"])
                    if vals:
                        font.set_variation_by_axes(vals)
                except Exception:
                    pass
                return font
            except Exception:
                continue
    return ImageFont.load_default()


def _render_text_mask(text, size_px, weight=720, tracking_px=0.0):
    scale = 2
    font = _load_font(int(size_px * scale), weight=weight)
    dummy = Image.new("L", (16, 16), 0)
    d = ImageDraw.Draw(dummy)
    chars = list(text)
    advances = []
    for ch in chars:
        w_c = max(1, int(round(d.textlength(ch, font=font))))
        advances.append((ch, w_c))
    pad = 28
    track_s = tracking_px * scale
    total_w = int(round(sum(a[1] for a in advances) + track_s * max(0, len(chars) - 1))) + pad * 2
    total_h = int(size_px * scale * 1.6) + pad * 2
    img = Image.new("L", (total_w, total_h), 0)
    draw = ImageDraw.Draw(img)
    x = float(pad)
    y = float(pad)
    for ch, w_c in advances:
        draw.text((x, y), ch, fill=255, font=font)
        x += w_c + track_s
    bbox = img.getbbox()
    if not bbox:
        return np.zeros((1, 1), dtype=np.float32)
    cropped = img.crop((
        max(0, bbox[0] - 4),
        max(0, bbox[1] - 4),
        min(total_w, bbox[2] + 4),
        min(total_h, bbox[3] + 4),
    ))
    out_w = max(1, cropped.width // scale)
    out_h = max(1, cropped.height // scale)
    resized = cropped.resize((out_w, out_h), Image.Resampling.LANCZOS)
    return np.asarray(resized, dtype=np.float32) / 255.0


# Pre-rendered crisp geometric 'ne' (matched to ZERO_HH + ZERO_STROKE_H = 106px bottom)
_NE_MASK = _render_text_mask("ne", size_px=258, weight=720, tracking_px=-2.0)
_OS_CAPTION = _render_text_mask("ZEROONE OS", size_px=22, weight=600, tracking_px=6.5)


def sample_mask_scaled(mask, px, py, cx, cy):
    """Bilinear-free crisp nearest/interpolated sampling of a pre-rendered mask in (px, py) space."""
    mh, mw = mask.shape
    u = (px - (cx - mw * 0.5))
    v = (py - (cy - mh * 0.5))
    valid = (u >= 0.0) & (u < mw - 1.001) & (v >= 0.0) & (v < mh - 1.001)
    out = np.zeros_like(px, dtype=np.float32)
    if not np.any(valid):
        return out
    uv = u[valid]
    vv = v[valid]
    x0 = np.floor(uv).astype(np.int32)
    y0 = np.floor(vv).astype(np.int32)
    fx = uv - x0
    fy = vv - y0
    val = (
        mask[y0, x0] * (1.0 - fx) * (1.0 - fy)
        + mask[y0, x0 + 1] * fx * (1.0 - fy)
        + mask[y0 + 1, x0] * (1.0 - fx) * fy
        + mask[y0 + 1, x0 + 1] * fx * fy
    )
    out[valid] = val
    return out


def scaled_grid(scale, cx=CX, cy=CY):
    if abs(scale - 1.0) < 1e-4:
        return _GX, _GY
    return cx + (_GX - cx) / scale, cy + (_GY - cy) / scale


def draw_0ne_logo(
    neutral,
    c0,
    c1,
    glow0,
    glow1,
    scale=1.0,
    alpha=1.0,
    zero_x=ZERO_FINAL_X,
    slash_progress=1.0,
    ring_progress=1.0,
    ne_reveal=1.0,
    ne_dx=0.0,
    glow_strength=0.22,
    slash_sheen=-1.0,
    word_sheen=-1.0,
):
    if alpha <= 0.004:
        return neutral, c0, c1, glow0, glow1

    px, py = scaled_grid(scale)
    feather = 1.35 * max(0.75, scale)

    # Soft Monet ambient aura behind the slashed '0' (AMOLED dark mode only)
    if glow_strength > 0.005:
        glow0 = np.maximum(glow0, glow(px, py, zero_x - 16.0, CY + 12.0, 175.0, glow_strength * alpha))
        glow1 = np.maximum(glow1, glow(px, py, zero_x + 28.0, CY - 18.0, 170.0, glow_strength * 0.72 * alpha))

    # 1. Sculpted '0' ring with precision negative-space gap around the diagonal slash
    ring_cut = np.zeros_like(neutral)
    if ring_progress > 0.01:
        d_zero = sd_stadium(px, py, zero_x, CY, ZERO_HW, ZERO_HH)
        ring_m = aa_stroke(d_zero, ZERO_STROKE_H, feather)

        if ring_progress < 0.995:
            # Symmetrical trace outward from the diagonal axis (elegantly blooms from behind the slash)
            # Distance along the perpendicular axis (px - zero_x) - (py - CY)
            perp = np.abs((px - zero_x) - (py - CY)) / math.sqrt(2.0)
            max_perp = 148.0
            reveal_r = lerp(0.0, max_perp + 24.0, ease_out_cubic(ring_progress))
            trace_m = np.clip((reveal_r - perp) / 18.0, 0.0, 1.0)
            ring_m = ring_m * trace_m

        # Negative-space gap carved along the slash path (grows proportionally with slash)
        gap_scale = clamp(slash_progress * 1.4)
        if gap_scale > 0.01:
            d_cut = slash_sdf(
                px, py, zero_x, CY,
                zero_x - SLASH_DX - 24.0,
                zero_x + SLASH_DX + 24.0,
                GAP_HALF_V * gap_scale,
            )
            cut_m = aa_fill(d_cut, feather)
            ring_m = ring_m * (1.0 - cut_m)

        ring_cut = ring_m * alpha
        neutral = np.maximum(neutral, ring_cut)

    # 2. Iconic 45-degree beveled diagonal Monet slash (bottom-left -> top-right)
    if slash_progress > 0.01:
        sp = ease_out_quint(slash_progress)
        x_start = zero_x - SLASH_DX
        x_end = lerp(x_start + 4.0, zero_x + SLASH_DX, sp)
        d_slash = slash_sdf(px, py, zero_x, CY, x_start, x_end, SLASH_HALF_V)
        sl_m = aa_fill(d_slash, feather) * alpha

        # Smooth Monet gradient along the slash (c0 ice-blue bottom-left -> c1 indigo top-right)
        t_grad = np.clip((px - (zero_x - SLASH_DX)) / (2.0 * SLASH_DX + 1e-6), 0.0, 1.0)
        sc0 = sl_m * (1.0 - t_grad * 0.42)
        sc1 = sl_m * (0.18 + t_grad * 0.62)

        # Optional luminous glint sweeping cleanly up the diagonal slash
        if 0.0 <= slash_sheen <= 1.0:
            sx = lerp(zero_x - SLASH_DX - 36.0, zero_x + SLASH_DX + 36.0, slash_sheen)
            band = np.exp(-(((px - sx) / 34.0) ** 2)) * sl_m
            # Boost pure bright highlight cleanly along the slash
            neutral = np.maximum(neutral, band * 0.72)
            glow0 = np.maximum(glow0, glow(px, py, sx, CY - (sx - zero_x), 68.0, 0.42 * alpha))

        # Ignition leading tip flare during part0 intro draw
        if slash_progress < 0.96:
            tip_y = CY - (x_end - zero_x)
            tip_fade = math.sin(clamp(slash_progress) * math.pi)
            glow0 = np.maximum(glow0, glow(px, py, x_end, tip_y, 52.0, 0.55 * tip_fade * alpha))

        c0 = np.maximum(c0, sc0)
        c1 = np.maximum(c1, sc1)

    # 3. Crisp geometric 'ne' aligned optically to baseline of '0'
    ne_m = np.zeros_like(neutral)
    if ne_reveal > 0.01:
        ne_h, ne_w = _NE_MASK.shape
        # Align bottom of 'ne' cleanly to bottom of '0' (CY + ZERO_HH + ZERO_STROKE_H = CY + 106)
        ne_cx = ZERO_FINAL_X + ZERO_HW + ZERO_STROKE_H + 34.0 + ne_w * 0.5 + ne_dx
        ne_cy = (CY + ZERO_HH + ZERO_STROKE_H) - ne_h * 0.5 - 1.0
        raw_ne = sample_mask_scaled(_NE_MASK, px, py, ne_cx, ne_cy)
        # Soft horizontal clip mask so 'ne' emerges cleanly from behind '0' without overlapping
        clip_edge = zero_x + ZERO_HW + ZERO_STROKE_H + 8.0
        clip_m = np.clip((px - clip_edge) / 14.0, 0.0, 1.0)
        ne_m = raw_ne * clip_m * ease_out_cubic(ne_reveal) * alpha
        neutral = np.maximum(neutral, ne_m)

    # 4. Subtle Monet specular sheen gliding gently across '0ne' during loop
    if 0.0 <= word_sheen <= 1.0:
        sx = lerp(CX - 340.0, CX + 340.0, word_sheen)
        diag = (px - sx) * 0.88 + (py - CY) * 0.48
        band = np.exp(-((diag / 46.0) ** 2))
        word_body = np.maximum(ring_cut, ne_m)
        c0 = np.maximum(c0, word_body * band * 0.78)
        c1 = np.maximum(c1, word_body * band * 0.42)

    return neutral, c0, c1, glow0, glow1


def draw_footer(neutral, c0, c1, t_reveal, alpha, loop_phase):
    """Minimal 'ZEROONE OS' micro-caption + ultra-sleek Monet shimmer line below '0ne'."""
    if t_reveal <= 0.01 or alpha <= 0.01:
        return neutral, c0, c1

    ease = ease_out_cubic(t_reveal)
    eff = ease * alpha
    dy = (1.0 - ease) * 20.0

    # Quiet micro-caption
    cap_y = CY + 184.0 + dy
    cap_m = sample_mask_scaled(_OS_CAPTION, _GX, _GY, CX, cap_y)
    neutral = np.maximum(neutral, cap_m * 0.44 * eff)

    # Ultra-slim breathing shimmer line (168px x 5px)
    bar_hw = 84.0
    bar_hh = 2.6
    bar_y = CY + 230.0 + dy
    d_track = sd_box(_GX, _GY, CX, bar_y, bar_hw, bar_hh, bar_hh)
    track_m = aa_fill(d_track, 1.15)
    neutral = np.maximum(neutral, track_m * 0.14 * eff)

    travel = ease_in_out_cubic(loop_phase % 1.0)
    pill_hw = 32.0
    pill_cx = lerp(CX - bar_hw - pill_hw * 0.7, CX + bar_hw + pill_hw * 0.7, travel)
    d_pill = sd_box(_GX, _GY, pill_cx, bar_y, pill_hw, bar_hh, bar_hh)
    pill_m = aa_fill(d_pill, 1.15) * track_m * eff
    bx = np.clip((_GX - (pill_cx - pill_hw)) / (2.0 * pill_hw + 1e-6), 0.0, 1.0)
    c0 = np.maximum(c0, pill_m * (1.0 - bx * 0.45) * 0.95)
    c1 = np.maximum(c1, pill_m * (0.25 + bx * 0.65) * 0.95)

    return neutral, c0, c1


def compose_monet_rgba(neutral, c0, c1, glow0=None, glow1=None, light=False):
    """Encode neutral [0..1] + crisp Monet c0/c1 + OLED glow0/glow1 into BootAnimationShaders.h RGBA."""
    neutral = np.clip(neutral, 0.0, 1.0)
    if not light:
        if glow0 is not None:
            c0 = np.maximum(c0, glow0)
        if glow1 is not None:
            c1 = np.maximum(c1, glow1)
        c0 = np.clip(c0, 0.0, 1.0)
        c1 = np.clip(c1, 0.0, 1.0)
        c_strength = np.maximum(c0, c1)
        w = np.where(neutral >= 0.055, neutral, 0.0)
        use_color = (w == 0.0) | (c_strength > w * 0.58)
        r = np.where(use_color, c0, w)
        g = np.where(use_color, c1, w)
        b = np.where(use_color, 0.0, w)
        a = np.where(use_color, 0.0, w)
    else:
        c0 = np.clip(c0, 0.0, 1.0)
        c1 = np.clip(c1, 0.0, 1.0)
        c_strength = np.maximum(c0, c1)
        ink = 1.0 - 0.92 * neutral
        use_color = c_strength > 0.34
        c_norm = np.maximum(c_strength, 1e-6)
        r = np.where(use_color, np.clip(c0 / np.maximum(c_norm, 0.62), 0.0, 1.0), ink)
        g = np.where(use_color, np.clip(c1 / np.maximum(c_norm, 0.62), 0.0, 1.0), ink)
        b = np.where(use_color, 0.0, ink)
        a = np.where(use_color, 0.0, ink)

    rgba = np.empty((RH, RW, 4), dtype=np.uint8)
    rgba[:, :, 0] = np.clip(r * 255.0 + 0.5, 0, 255).astype(np.uint8)
    rgba[:, :, 1] = np.clip(g * 255.0 + 0.5, 0, 255).astype(np.uint8)
    rgba[:, :, 2] = np.clip(b * 255.0 + 0.5, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return rgba


def embed_roi(roi_rgba, light=False):
    fill_val = 255 if light else 0
    full = np.full((H, W, 4), fill_val, dtype=np.uint8)
    full[ROI_Y0:ROI_Y1, ROI_X0:ROI_X1, :] = roi_rgba
    return full


def render_scene(part, idx):
    neutral = np.zeros((RH, RW), dtype=np.float32)
    c0 = np.zeros((RH, RW), dtype=np.float32)
    c1 = np.zeros((RH, RW), dtype=np.float32)
    glow0 = np.zeros((RH, RW), dtype=np.float32)
    glow1 = np.zeros((RH, RW), dtype=np.float32)

    if part == 0:
        p = clamp(idx / float(N_PART0 - 1))

        # Phase 1: Diagonal Monet slash draws cleanly through screen center
        slash_t = clamp(p / 0.30)
        # Phase 2: Sculpted '0' ring traces symmetrically from behind the slash
        ring_t = clamp((p - 0.16) / 0.40)
        # Phase 3: Slashed '0' glides smoothly from center (CX) -> wordmark left (ZERO_FINAL_X)
        slide_t = spring_out(clamp((p - 0.44) / 0.38), omega=8.4, zeta=0.78)
        zero_x = lerp(CX, ZERO_FINAL_X, slide_t)
        # Phase 4: 'ne' emerges beside '0' with soft horizontal settle
        ne_t = clamp((p - 0.52) / 0.32)
        ne_dx = lerp(-34.0, 0.0, ease_out_cubic(ne_t))
        # Subtle initial scale settle
        sc = lerp(0.92, 1.0, ease_out_cubic(clamp(p / 0.45)))
        # Intro diagonal sheen once '0ne' locks into place
        intro_sheen = (p - 0.76) / 0.24 if p >= 0.76 else -1.0

        neutral, c0, c1, glow0, glow1 = draw_0ne_logo(
            neutral, c0, c1, glow0, glow1,
            scale=sc,
            alpha=clamp(p / 0.08),
            zero_x=zero_x,
            slash_progress=slash_t,
            ring_progress=ring_t,
            ne_reveal=ne_t,
            ne_dx=ne_dx,
            glow_strength=0.22 * ease_out_cubic(clamp(p / 0.45)),
            slash_sheen=intro_sheen,
        )
        neutral, c0, c1 = draw_footer(
            neutral, c0, c1,
            t_reveal=clamp((p - 0.68) / 0.28),
            alpha=1.0,
            loop_phase=clamp((p - 0.68) / 0.32) * 0.35,
        )

    elif part == 1:
        lp = idx / float(N_PART1)
        breath = math.sin(lp * TAU)
        slash_sheen = lp / 0.44 if lp < 0.44 else -1.0
        word_sheen = (lp - 0.14) / 0.52 if 0.14 <= lp <= 0.66 else -1.0

        neutral, c0, c1, glow0, glow1 = draw_0ne_logo(
            neutral, c0, c1, glow0, glow1,
            scale=1.0 + breath * 0.008,
            alpha=1.0,
            zero_x=ZERO_FINAL_X,
            slash_progress=1.0,
            ring_progress=1.0,
            ne_reveal=1.0,
            ne_dx=0.0,
            glow_strength=0.22 + breath * 0.05,
            slash_sheen=slash_sheen,
            word_sheen=word_sheen,
        )
        neutral, c0, c1 = draw_footer(
            neutral, c0, c1,
            t_reveal=1.0,
            alpha=1.0,
            loop_phase=lp,
        )

    else:
        ep = clamp(idx / float(N_PART2 - 1))
        fade = 1.0 - ease_in_out_cubic(ep)
        neutral, c0, c1, glow0, glow1 = draw_0ne_logo(
            neutral, c0, c1, glow0, glow1,
            scale=1.0 + ep * 0.08,
            alpha=fade,
            zero_x=ZERO_FINAL_X,
            slash_progress=1.0,
            ring_progress=1.0,
            ne_reveal=1.0,
            ne_dx=0.0,
            glow_strength=0.28 * fade,
        )
        neutral, c0, c1 = draw_footer(
            neutral, c0, c1,
            t_reveal=1.0,
            alpha=fade,
            loop_phase=0.8 + ep * 0.2,
        )

    return neutral, c0, c1, glow0, glow1


def simulate_shader(rgba_bytes, c0_rgb, c1_rgb):
    """Simulate exact Android BootAnimationShaders.h dynamic color GLSL output."""
    arr = np.array(Image.open(io.BytesIO(rgba_bytes)).convert("RGBA"), dtype=np.float32) / 255.0
    r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    use_white = (r >= 0.05) & (g >= 0.05) & (b >= 0.05) & (a >= 0.05)
    c0 = np.array(c0_rgb, dtype=np.float32) / 255.0
    c1 = np.array(c1_rgb, dtype=np.float32) / 255.0
    col = r[:, :, None] * c0 + g[:, :, None] * c1
    w = ((r + g + b + a) * 0.25)[:, :, None]
    out = np.where(use_white[:, :, None], w, col)
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")


def _render_job(args):
    part, idx = args
    neutral, c0, c1, glow0, glow1 = render_scene(part, idx)
    dark_full = embed_roi(compose_monet_rgba(neutral, c0, c1, glow0, glow1, light=False), light=False)
    light_full = embed_roi(compose_monet_rgba(neutral, c0, c1, glow0, glow1, light=True), light=True)

    buf_d = io.BytesIO()
    Image.fromarray(dark_full, "RGBA").save(buf_d, format="PNG", optimize=True, compress_level=6)
    buf_l = io.BytesIO()
    Image.fromarray(light_full, "RGBA").save(buf_l, format="PNG", optimize=True, compress_level=6)

    return part, idx, f"part{part}/zeroone_{idx:03d}.png", buf_d.getvalue(), buf_l.getvalue()


def write_bootanim_zips(out_dir, results):
    desc_dark = (
        f"{W} {H} {FPS}\n"
        f"dynamic_colors part0 {START_C0_HEX} {START_C1_HEX} {START_C2_HEX} {START_C3_HEX} 0 {N_PART0 - 1}\n"
        f"c 1 0 part0 #000000\n"
        f"c 0 0 part1 #000000\n"
        f"c 1 0 part2 #000000\n"
    )
    desc_light = (
        f"{W} {H} {FPS}\n"
        f"dynamic_colors part0 {START_C0_HEX} {START_C1_HEX} {START_C2_HEX} {START_C3_HEX} 0 {N_PART0 - 1}\n"
        f"c 1 0 part0 #FFFFFF\n"
        f"c 0 0 part1 #FFFFFF\n"
        f"c 1 0 part2 #FFFFFF\n"
    )
    dark_zip = os.path.join(out_dir, "bootanimation-dark.zip")
    light_zip = os.path.join(out_dir, "bootanimation.zip")
    with zipfile.ZipFile(dark_zip, "w") as zd, zipfile.ZipFile(light_zip, "w") as zl:
        zd.writestr("desc.txt", desc_dark.encode("utf-8"), compress_type=zipfile.ZIP_STORED)
        zl.writestr("desc.txt", desc_light.encode("utf-8"), compress_type=zipfile.ZIP_STORED)
        for _, _, fname, bd, bl in results:
            zd.writestr(fname, bd, compress_type=zipfile.ZIP_STORED)
            zl.writestr(fname, bl, compress_type=zipfile.ZIP_STORED)
    print(f"Wrote {dark_zip} ({os.path.getsize(dark_zip) / 1e6:.2f} MB)", flush=True)
    print(f"Wrote {light_zip} ({os.path.getsize(light_zip) / 1e6:.2f} MB)", flush=True)


def write_previews(out_dir, results):
    """Write storyboard contact sheet + preview frame sequence (540x1080) for ffmpeg MP4/GIF."""
    by_key = {(p, i): (bd, bl) for p, i, _, bd, bl in results}
    picks = [(0, 14), (0, 38), (0, 62), (0, 88), (1, 24), (1, 60)]
    tw, th = 270, 540
    sheet = Image.new("RGB", (tw * len(picks), th * 2), (16, 18, 24))
    palettes = [
        ("dark", (122, 162, 255), (167, 139, 250)),
        ("light", (57, 89, 214), (124, 77, 255)),
    ]
    for row, (mode, c0, c1) in enumerate(palettes):
        for col, key in enumerate(picks):
            raw = by_key[key][0] if mode == "dark" else by_key[key][1]
            img = simulate_shader(raw, c0, c1).resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(img, (col * tw, row * th))
    sheet_path = os.path.join(out_dir, "preview_0ne_storyboard.png")
    sheet.save(sheet_path, optimize=True)
    print(f"Wrote storyboard: {sheet_path}", flush=True)

    # Export side-by-side Dark + Light preview frames (intro + 2 full loops + outro = 336 frames)
    seq = (
        [(0, i) for i in range(N_PART0)]
        + [(1, i) for i in range(N_PART1)]
        + [(1, i) for i in range(N_PART1)]
        + [(2, i) for i in range(N_PART2)]
    )
    frames_dir = os.path.join(out_dir, "preview_frames")
    os.makedirs(frames_dir, exist_ok=True)
    pw, ph = 432, 864
    for fidx, key in enumerate(seq):
        im_d = simulate_shader(by_key[key][0], (122, 162, 255), (167, 139, 250)).resize((pw, ph), Image.Resampling.LANCZOS)
        im_l = simulate_shader(by_key[key][1], (57, 89, 214), (124, 77, 255)).resize((pw, ph), Image.Resampling.LANCZOS)
        dual = Image.new("RGB", (pw * 2 + 24, ph + 24), (18, 20, 26))
        dual.paste(im_d, (8, 12))
        dual.paste(im_l, (pw + 16, 12))
        dual.save(os.path.join(frames_dir, f"frame_{fidx:04d}.png"), compress_level=1)
    print(f"Wrote {len(seq)} dual preview frames to {frames_dir}", flush=True)


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "/tmp/zeroone_0ne_bootanim"
    os.makedirs(out_dir, exist_ok=True)
    jobs = (
        [(0, i) for i in range(N_PART0)]
        + [(1, i) for i in range(N_PART1)]
        + [(2, i) for i in range(N_PART2)]
    )
    workers = min(cpu_count(), 32)
    print(f"Rendering ZeroOne '0ne' bootanimation ({len(jobs)} frames x2) across {workers} workers...", flush=True)
    with Pool(workers) as pool:
        results = pool.map(_render_job, jobs, chunksize=4)
    results.sort(key=lambda x: (x[0], x[1]))
    write_bootanim_zips(out_dir, results)
    write_previews(out_dir, results)


if __name__ == "__main__":
    main()
