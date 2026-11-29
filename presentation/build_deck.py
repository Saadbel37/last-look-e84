"""Build the official Infineon-branded 3-minute Final Pitch Deck for Last Look E84.

Usage: python presentation/build_deck.py <infineon-template.pptx>
Then add animations: presentation/apply_animations.ps1 -Path <deck.pptx>
"""
import sys
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt
from pptx.oxml.ns import qn

HERE = Path(__file__).resolve().parent
TEMPLATE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "template.pptx"
ASSET_DIR = HERE / "assets"
OUT_PATH = HERE / "Last_Look_E84_Final_3min_Presentation.pptx"

# Official Infineon 2023 corporate palette
C_TEAL       = RGBColor(0x0A, 0x82, 0x76)  # accent1 Ocean Green
C_TEAL_DARK  = RGBColor(0x06, 0x5A, 0x52)
C_TEAL_BG    = RGBColor(0xEE, 0xF7, 0xF6)
C_TEAL_LINE  = RGBColor(0xC5, 0xE2, 0xDE)
C_DARK       = RGBColor(0x1D, 0x1D, 0x1D)  # dk1 Charcoal
C_SLATE      = RGBColor(0x57, 0x53, 0x52)  # accent2
C_MUTED      = RGBColor(0x6E, 0x76, 0x81)
C_WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
C_SURFACE    = RGBColor(0xF6, 0xF8, 0xF8)
C_BORDER     = RGBColor(0xD8, 0xE2, 0xE1)
C_ORANGE     = RGBColor(0xF9, 0x74, 0x14)  # accent3 Infineon Orange
C_ORANGE_BG  = RGBColor(0xFF, 0xF5, 0xEC)
C_ORANGE_LN  = RGBColor(0xF7, 0xC9, 0xA6)
C_BLUE       = RGBColor(0x1D, 0x5F, 0xD6)  # Check-in / Room Laptop blue
C_BLUE_BG    = RGBColor(0xEE, 0xF4, 0xFF)
C_BLUE_LN    = RGBColor(0xC2, 0xD6, 0xFA)
C_LIME       = RGBColor(0x74, 0x99, 0x26)  # accent4 deeper lime for crisp contrast
C_BANNER     = RGBColor(0x0D, 0x22, 0x29)  # Deep technical charcoal-teal
C_BEZEL      = RGBColor(0x0B, 0x13, 0x20)  # E84 LVGL display dark canvas
C_BEZEL_CARD = RGBColor(0x13, 0x1F, 0x30)
C_BEZEL_CELL = RGBColor(0x1E, 0x29, 0x3B)
C_GREEN_LIVE = RGBColor(0x10, 0xB9, 0x81)
C_RED_LED    = RGBColor(0xDC, 0x26, 0x26)
C_GOLD       = RGBColor(0xFC, 0xD4, 0x42)

FONT = "Arial"


def delete_slide(prs: Presentation, index: int) -> None:
    sldIdLst = prs.slides._sldIdLst
    sldId = sldIdLst[index]
    rId = sldId.rId
    prs.part.drop_rel(rId)
    sldIdLst.remove(sldId)


def clean_layout_footers(prs: Presentation) -> None:
    """Update leftover Infineon template defaults ('restricted', '18 Mrz 2023') cleanly."""
    for layout in prs.slide_masters[0].slide_layouts:
        for shape in layout.shapes:
            if not shape.has_text_frame:
                continue
            name = (shape.name or "").lower()
            if name == "empower_classification_placeholder":
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        r.text = "public"
            elif name == "empower_date_placeholder":
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        r.text = "Nov 2026"
            elif name == "empower_footer_placeholder":
                for p in shape.text_frame.paragraphs:
                    if p.runs:
                        p.runs[0].text = "Last Look E84  |  Smart Campus Room Assistant  |  challenge_01 · infineon"
                        for extra in p.runs[1:]:
                            extra.text = ""


def tag_shapes(shapes, group: int, effect: str = "fade") -> None:
    """Name shapes so apply_animations.ps1 can add staggered auto-play entrance effects."""
    for k, sh in enumerate(shapes):
        sh.name = f"ANIM|{group:02d}|{effect}|{k:03d}"


def mark(slide) -> int:
    return len(slide.shapes)


def anim(slide, start: int, group: int, effect: str = "fade") -> None:
    tag_shapes(list(slide.shapes)[start:], group, effect)


def set_transition(slide, kind: str = "push") -> None:
    from lxml import etree
    sld = slide._element
    for old in sld.findall(qn("p:transition")):
        sld.remove(old)
    tr = etree.SubElement(sld, qn("p:transition"))
    tr.set("spd", "slow" if kind == "fade" else "med")
    if kind == "push":
        etree.SubElement(tr, qn("p:push")).set("dir", "u")
    elif kind == "wipe":
        etree.SubElement(tr, qn("p:wipe")).set("dir", "r")
    else:
        etree.SubElement(tr, qn("p:fade"))
    clr = sld.find(qn("p:clrMapOvr"))
    if clr is not None:
        clr.addnext(tr)


def set_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text.strip()


def set_slide_title(slide, title_text: str) -> None:
    title = slide.shapes.title
    title.text = ""
    tf = title.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = title_text
    run.font.name = FONT
    run.font.size = Pt(22.5)
    run.font.bold = True
    run.font.color.rgb = C_DARK


def add_rect(slide, x, y, w, h, fill, border=None, border_pt=1.0, rounded=True, radius=0.06):
    stype = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(stype, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and sh.adjustments:
        sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def add_pill(slide, x, y, w, h, text, bg, fg=C_WHITE, size=10.5, bold=True):
    sh = add_rect(slide, x, y, w, h, fill=bg, border=None, rounded=True, radius=0.45)
    tf = sh.text_frame
    tf.word_wrap = False
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = fg
    return sh


def add_text(slide, x, y, w, h, text, size=14, color=C_DARK, bold=False,
             align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.15):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = valign
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_rich_bullets(slide, x, y, w, h, items, bullet_color=C_TEAL, title_color=C_DARK,
                     body_color=C_SLATE, size=13, space_after=8):
    """Add clean bold-lead + body bullet paragraphs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        r_dot = p.add_run()
        r_dot.text = "▸ "
        r_dot.font.name = FONT
        r_dot.font.size = Pt(size)
        r_dot.font.bold = True
        r_dot.font.color.rgb = bullet_color

        r_lead = p.add_run()
        r_lead.text = lead
        r_lead.font.name = FONT
        r_lead.font.size = Pt(size)
        r_lead.font.bold = True
        r_lead.font.color.rgb = title_color

        if body:
            r_body = p.add_run()
            r_body.text = " — " + body
            r_body.font.name = FONT
            r_body.font.size = Pt(size)
            r_body.font.bold = False
            r_body.font.color.rgb = body_color
    return tb


def add_picture_fit(slide, img_path: Path, x, y, max_w, max_h):
    """Insert image aspect-ratio fitted and centered inside (x, y, max_w, max_h)."""
    from PIL import Image
    with Image.open(img_path) as im:
        iw, ih = im.size
    box_ratio = max_w / max_h
    img_ratio = iw / ih
    if img_ratio >= box_ratio:
        w = max_w
        h = max_w / img_ratio
    else:
        h = max_h
        w = max_h * img_ratio
    cx = x + (max_w - w) / 2.0
    cy = y + (max_h - h) / 2.0
    return slide.shapes.add_picture(str(img_path), Inches(cx), Inches(cy), Inches(w), Inches(h))


def build_deck() -> None:
    prs = Presentation(str(TEMPLATE_PATH))
    clean_layout_footers(prs)

    # Keep starter Slide 1 (Presentation title 1); remove starter Slides 2..4
    for idx in reversed(range(1, len(prs.slides))):
        delete_slide(prs, idx)

    layout_title_only = prs.slide_masters[0].slide_layouts[3]  # Title Only
    layout_final = prs.slide_masters[0].slide_layouts[17]      # Final

    # =========================================================================
    # SLIDE 1 — COVER (0:00–0:15 · 15 s)
    # =========================================================================
    s1 = prs.slides[0]
    add_pill(s1, 0.68, 4.10, 4.45, 0.34, "CHALLENGE_01 · INFINEON   |   >CAMPUS_COMPILE", C_TEAL, C_WHITE, size=10.5)

    # Use existing Title & Subtitle placeholders cleanly
    title_ph = None
    sub_ph = None
    for sh in s1.shapes:
        if sh.is_placeholder:
            pt = sh.placeholder_format.idx
            if pt == 0:
                title_ph = sh
            elif pt == 1:
                sub_ph = sh

    if title_ph is not None:
        title_ph.left = Inches(0.68)
        title_ph.top = Inches(4.52)
        title_ph.width = Inches(9.35)
        title_ph.height = Inches(1.38)
        tf = title_ph.text_frame
        tf.clear()
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = "Last Look E84"
        r1.font.name = FONT
        r1.font.size = Pt(44)
        r1.font.bold = True
        r1.font.color.rgb = C_DARK

        p2 = tf.add_paragraph()
        p2.space_before = Pt(4)
        r2 = p2.add_run()
        r2.text = "Privacy-First Smart Campus Room Assistant"
        r2.font.name = FONT
        r2.font.size = Pt(22)
        r2.font.bold = False
        r2.font.color.rgb = C_TEAL

    if sub_ph is not None:
        sub_ph.left = Inches(0.68)
        sub_ph.top = Inches(6.02)
        sub_ph.width = Inches(9.35)
        sub_ph.height = Inches(0.85)
        tf = sub_ph.text_frame
        tf.clear()
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = "Built & Verified on Infineon KIT_PSE84_EVAL_EPC2 (PSOC™ Edge E84)"
        r1.font.name = FONT
        r1.font.size = Pt(14)
        r1.font.bold = True
        r1.font.color.rgb = C_SLATE

        p2 = tf.add_paragraph()
        p2.space_before = Pt(3)
        r2 = p2.add_run()
        r2.text = "github.com/Saadbel37/last-look-e84   ·   Mic OFF  ·  Camera-Optional  ·  0 B Media"
        r2.font.name = FONT
        r2.font.size = Pt(12.5)
        r2.font.color.rgb = C_MUTED

    tag_shapes([s1.shapes[i] for i in range(len(s1.shapes)) if s1.shapes[i].shape_type == 1 and not s1.shapes[i].is_placeholder][-1:], 1, "zoom")
    if title_ph is not None:
        tag_shapes([title_ph], 2, "rise")
    if sub_ph is not None:
        tag_shapes([sub_ph], 3, "fade")
    set_transition(s1, "fade")

    set_notes(s1, """[0:00 - 0:10 | 10 sec]
Hi! We are Last Look E84 — a privacy-first room assistant running on Infineon's PSOC Edge E84.
In three minutes: ghost bookings and forgotten items, solved with zero microphones and no mandatory camera.""")

    # =========================================================================
    # SLIDE 2 — PROBLEM (0:15–0:40 · 25 s)
    # =========================================================================
    s2 = prs.slides.add_slide(layout_title_only)
    set_slide_title(s2, "Who suffers: students & staff lose rooms and items daily")
    set_transition(s2, "push")

    cards = [
        ("01 · GHOST BOOKINGS", "30–120 min", "Empty rooms stay locked",
         "Students book slots and never show up. Others walk the library looking for space while booked rooms sit idle.",
         "Hits: students hunting rooms · ≤2 h lost",
         C_TEAL, C_TEAL_BG, C_TEAL_LINE),
        ("02 · EARLY FINISHES", "No Checkout", "Freed rooms look busy",
         "Groups often finish 30–45 minutes early, yet the booking stays blocked until the calendar slot expires.",
         "Hits: waiting groups & library staff",
         C_BLUE, C_BLUE_BG, C_BLUE_LN),
        ("03 · FORGOTTEN GEAR", "Chargers & Bags", "Noticed too late",
         "Laptops, chargers, and bottles are left behind — causing stress for students and friction for the next group.",
         "Hits: item owner & the next group",
         C_ORANGE, C_ORANGE_BG, C_ORANGE_LN),
    ]
    cw = 4.00
    gap = 0.295
    for i, (tag, big, subh, desc, impact, accent, bg, ln) in enumerate(cards):
        cx = 0.37 + i * (cw + gap)
        m = mark(s2)
        add_rect(s2, cx, 1.38, cw, 4.05, fill=bg, border=ln, border_pt=1.2, rounded=False)
        add_rect(s2, cx, 1.38, cw, 0.10, fill=accent, border=None, rounded=False)
        add_pill(s2, cx + 0.22, 1.68, 2.35, 0.32, tag, accent, C_WHITE, size=10)
        add_text(s2, cx + 0.22, 2.18, cw - 0.44, 0.62, big, size=30, color=C_DARK, bold=True)
        add_text(s2, cx + 0.22, 2.84, cw - 0.44, 0.40, subh, size=16, color=accent, bold=True)
        add_text(s2, cx + 0.22, 3.30, cw - 0.44, 1.35, desc, size=14, color=C_SLATE, line_spacing=1.28)
        add_rect(s2, cx + 0.22, 4.76, cw - 0.44, 0.46, fill=C_WHITE, border=ln, border_pt=1.0, rounded=True, radius=0.14)
        add_text(s2, cx + 0.34, 4.82, cw - 0.68, 0.34, impact, size=11.5, color=accent, bold=True, valign=MSO_ANCHOR.MIDDLE)
        anim(s2, m, 1 + i, "rise")

    # Bottom privacy wall callout
    m = mark(s2)
    add_rect(s2, 0.37, 5.66, 12.59, 1.12, fill=C_BANNER, border=None, rounded=True, radius=0.10)
    add_pill(s2, 0.62, 6.02, 1.85, 0.38, "THE PRIVACY WALL", C_ORANGE, C_WHITE, size=10.5)
    add_text(s2, 2.66, 5.83, 6.55, 0.80,
             "Universities reject always-on cameras and microphones in study rooms.\nA real campus solution must work under strict GDPR & student-trust rules.",
             size=13.5, color=C_WHITE, bold=False, line_spacing=1.25)
    add_pill(s2, 9.38, 5.96, 3.35, 0.50, "MIC OFF · CAMERA-OPTIONAL · 0 B MEDIA", C_TEAL, C_WHITE, size=10.5)
    anim(s2, m, 4, "wipe")

    set_notes(s2, """[0:10 - 0:32 | 22 sec]
Who suffers? Students hunting for a free room, and library staff handling the complaints.
Three failures every day: ghost bookings lock empty rooms for up to two hours, groups that leave early still look busy, and forgotten chargers stress the owner and the next group.
Cameras could solve it — but GDPR and student trust rule them out.""")

    # =========================================================================
    # SLIDE 3 — DYNAMIC 5% CHECK-IN + ON-CHIP QR (0:40–1:05 · 25 s)
    # =========================================================================
    s3 = prs.slides.add_slide(layout_title_only)
    set_slide_title(s3, "Dynamic 5% check-in + on-chip QR eliminates ghost bookings")
    set_transition(s3, "push")
    m = mark(s3)

    # Top-left: 3 proportional 5% tiles
    grace_tiles = [
        ("30 min slot", "1m 30s", "5% check-in"),
        ("60 min slot", "3 min", "5% check-in"),
        ("120 min slot", "6 min", "5% check-in"),
    ]
    tw = 1.96
    tgap = 0.15
    for i, (slot, win, cap) in enumerate(grace_tiles):
        tx = 0.37 + i * (tw + tgap)
        hi = (i == 2)
        add_rect(s3, tx, 1.38, tw, 1.24, fill=C_TEAL if hi else C_TEAL_BG,
                 border=None if hi else C_TEAL_LINE, border_pt=1.0, rounded=True, radius=0.08)
        add_text(s3, tx + 0.12, 1.48, tw - 0.24, 0.28, slot, size=11.5,
                 color=C_WHITE if hi else C_SLATE, bold=True, align=PP_ALIGN.CENTER)
        add_text(s3, tx + 0.12, 1.76, tw - 0.24, 0.48, win, size=23,
                 color=C_WHITE if hi else C_TEAL_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_text(s3, tx + 0.12, 2.27, tw - 0.24, 0.26, cap, size=10.5,
                 color=RGBColor(0xD5, 0xF5, 0xF0) if hi else C_MUTED, align=PP_ALIGN.CENTER)
    anim(s3, m, 1, "fadezoom")

    # Left: 3 crisp flow cards
    steps = [
        ("1", "Rotating On-Chip ISO 18004 QR",
         "E84 renders a scannable QR code + 6-digit token on its 4.3\" display, rotating every 30 s (MXCRYPTO TRNG seeded).",
         C_BLUE),
        ("2", "Physical Presence Required (Anti-Fake)",
         "Confirm by scanning at the door or tapping CAPSENSE / SW2. Remote guesses or expired tokens return INVALID_CHECKIN_TOKEN.",
         C_TEAL),
        ("3", "Auto-Release + One-Tap Early Checkout",
         "Miss the 5% window → room auto-releases to FREE. Leave early → one tap frees the room immediately for waiting students.",
         C_LIME),
    ]
    for i, (num, head, desc, col) in enumerate(steps):
        sy = 2.82 + i * 1.34
        m = mark(s3)
        add_rect(s3, 0.37, sy, 6.18, 1.18, fill=C_SURFACE, border=C_BORDER, border_pt=1.0, rounded=True, radius=0.08)
        add_pill(s3, 0.55, sy + 0.34, 0.48, 0.48, num, col, C_WHITE, size=15)
        add_text(s3, 1.18, sy + 0.14, 5.20, 0.34, head, size=14.5, color=C_DARK, bold=True)
        add_text(s3, 1.18, sy + 0.48, 5.20, 0.62, desc, size=12.5, color=C_SLATE, line_spacing=1.18)
        anim(s3, m, 3 + i, "rise")

    # Right: Real live hardware 4.3" QR display photo!
    m = mark(s3)
    add_rect(s3, 6.82, 1.38, 6.14, 5.40, fill=C_BEZEL, border=C_TEAL, border_pt=1.8, rounded=True, radius=0.04)
    add_pill(s3, 7.04, 1.58, 2.85, 0.32, "LIVE SILICON · REAL 4.3\" DISPLAY", C_BLUE, C_WHITE, size=10)
    add_pill(s3, 10.05, 1.58, 2.68, 0.32, "KIT_PSE84_EVAL_EPC2", C_TEAL_DARK, C_WHITE, size=10)
    add_picture_fit(s3, ASSET_DIR / "real_e84_qr_screen.png", 7.02, 2.02, 5.74, 3.80)
    add_text(s3, 7.04, 5.92, 5.70, 0.72,
             "Native LVGL v9.5 lv_qrcode running on Cortex-M55.\nCode 690 321 + live 5% countdown bar + one-tap check-in button.",
             size=12, color=RGBColor(0xCB, 0xD5, 0xE1), align=PP_ALIGN.CENTER, line_spacing=1.25)
    anim(s3, m, 2, "zoom")

    set_notes(s3, """[0:32 - 0:55 | 23 sec]
So check-in is 5% of the slot: 90 seconds for 30 minutes, 6 minutes for two hours.
The E84 draws a QR code on its own screen — this is a real photo — rotating every 30 seconds.
Scan it or tap CAPSENSE. A wrong or expired code is rejected, a no-show auto-releases the room, and one tap ends a session early.""")

    # =========================================================================
    # SLIDE 4 — CAMERA-OPTIONAL BY HARDWARE (1:05–1:30 · 25 s)
    # =========================================================================
    s4 = prs.slides.add_slide(layout_title_only)
    set_slide_title(s4, "Camera-optional by hardware: campuses choose the privacy mode")
    set_transition(s4, "push")

    # Left Card: PRIVACY_STRICT
    m = mark(s4)
    add_rect(s4, 0.37, 1.38, 6.12, 4.18, fill=C_TEAL_BG, border=C_TEAL_LINE, border_pt=1.3, rounded=False)
    add_rect(s4, 0.37, 1.38, 6.12, 0.72, fill=C_TEAL, border=None, rounded=False)
    add_text(s4, 0.60, 1.48, 3.55, 0.48, "PRIVACY_STRICT  (Default)", size=18, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_pill(s4, 4.35, 1.56, 1.94, 0.34, "NO CAMERA CONNECTED", C_TEAL_DARK, C_WHITE, size=9.5)
    add_rich_bullets(s4, 0.58, 2.30, 5.70, 3.05, [
        ("8×8 Desk Depth Diff Only", "Compares 64 mm zones before vs. after each session. Zero optical pixels captured."),
        ("Room Stays FREE Immediately", "Amber desk alert helps the departing group without blocking the next booking."),
        ("Anonymous Next-Group Handoff", "Incoming students tap 'Report Found Item' to log floor/under-table finds (Ticket #0001)."),
        ("Zero Identity Stored", "Tracks anonymous slot numbers only — never names, student IDs, or photos."),
    ], bullet_color=C_TEAL, size=13.5, space_after=11)
    anim(s4, m, 1, "rise")

    # Right Card: EMPTY_ROOM_AI
    m = mark(s4)
    add_rect(s4, 6.84, 1.38, 6.12, 4.18, fill=C_BLUE_BG, border=C_BLUE_LN, border_pt=1.3, rounded=False)
    add_rect(s4, 6.84, 1.38, 6.12, 0.72, fill=C_BLUE, border=None, rounded=False)
    add_text(s4, 7.07, 1.48, 3.55, 0.48, "EMPTY_ROOM_AI  (Opt-In)", size=18, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_pill(s4, 10.68, 1.56, 2.08, 0.34, "CAMERA MODULE PLUGGED", RGBColor(0x13, 0x3D, 0x91), C_WHITE, size=9.5)
    add_rich_bullets(s4, 7.05, 2.30, 5.70, 3.05, [
        ("Physical Opt-In Boundary", "Unlocked only when campus IT physically attaches the camera module to the kit."),
        ("Fail-Closed Empty-Room Gate", "Never runs while occupied and never triggers from manual checkout alone."),
        ("On-Device Ethos-U55 Target", "Designed to run local floor/chair forgotten-item checks after independent empty verification."),
        ("Zero Media Transmission", "Frames stay ephemeral in RAM; only a boolean status flag reaches the UI."),
    ], bullet_color=C_BLUE, size=13.5, space_after=11)
    anim(s4, m, 2, "rise")

    # Bottom Hard Invariant Bar
    m = mark(s4)
    add_rect(s4, 0.37, 5.78, 12.59, 0.98, fill=C_BANNER, border=None, rounded=True, radius=0.10)
    invariants = [
        ("MIC OFF", "Permanently disabled"),
        ("0 B MEDIA", "Never leaves the board"),
        ("FAIL-CLOSED", "Never runs if uncertain"),
        ("ROOM FREE", "Alerts never block bookings"),
    ]
    iw = 2.94
    igap = 0.18
    for i, (k, v) in enumerate(invariants):
        ix = 0.56 + i * (iw + igap)
        add_rect(s4, ix, 5.93, iw, 0.68, fill=RGBColor(0x16, 0x33, 0x3C), border=C_TEAL_DARK, border_pt=1.0, rounded=True, radius=0.12)
        add_text(s4, ix + 0.14, 5.99, iw - 0.28, 0.28, k, size=12, color=C_GREEN_LIVE, bold=True, align=PP_ALIGN.CENTER)
        add_text(s4, ix + 0.14, 6.28, iw - 0.28, 0.26, v, size=11, color=C_WHITE, align=PP_ALIGN.CENTER)
    anim(s4, m, 3, "fadezoom")

    set_notes(s4, """[0:55 - 1:15 | 20 sec]
Privacy is set by hardware, not policy. With no camera attached, the board only compares an 8-by-8 desk depth map — zero pixels.
Only if campus IT physically plugs in a camera does the opt-in empty-room AI unlock, and it fails closed.
Mic off, zero bytes of media, and alerts never block the room.""")

    # =========================================================================
    # SLIDE 5 — STRESS TEST: EXISTING LAPTOP VS. SECOND ITEM (1:30–1:55 · 25 s)
    # =========================================================================
    s5 = prs.slides.add_slide(layout_title_only)
    set_slide_title(s5, "Stress test: pre-existing room laptop vs. forgotten charger")
    set_transition(s5, "push")

    # Question callout strip
    m = mark(s5)
    add_rect(s5, 0.37, 1.14, 12.59, 0.50, fill=C_TEAL_BG, border=C_TEAL_LINE, border_pt=1.0, rounded=False)
    add_rect(s5, 0.37, 1.14, 0.12, 0.50, fill=C_TEAL, border=None, rounded=False)
    add_text(s5, 0.58, 1.19, 12.26, 0.40,
             "\"A laptop was on the desk before the meeting; a second item was left during it. What is detected, and what does the student see?\"",
             size=11.8, color=C_DARK, bold=True, valign=MSO_ANCHOR.MIDDLE)
    anim(s5, m, 1, "wipe")

    # Left: Razor-sharp Vector 4.3" E84 Display Mockup showing the exact 8x8 diff map!
    m = mark(s5)
    bx, by, bw, bh = 0.37, 1.82, 6.26, 4.96
    add_rect(s5, bx, by, bw, bh, fill=C_BEZEL, border=C_ORANGE, border_pt=2.0, rounded=True, radius=0.04)

    # Inner E84 header strip
    add_rect(s5, bx + 0.14, by + 0.14, bw - 0.28, 0.62, fill=RGBColor(0x52, 0x26, 0x0A), border=None, rounded=True, radius=0.08)
    add_text(s5, bx + 0.28, by + 0.22, 1.65, 0.42, "ROOM 2B", size=17, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_pill(s5, bx + 1.98, by + 0.27, 1.96, 0.34, "FREE · CHECK DESK", C_ORANGE, C_WHITE, size=10.5)
    add_text(s5, bx + 4.02, by + 0.27, 2.04, 0.34, "MIC OFF · 0 B MEDIA", size=9.5, color=RGBColor(0xE2, 0xE8, 0xF0), bold=True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)

    # Left half inside bezel: 8x8 vector depth grid
    gx, gy = bx + 0.26, by + 0.96
    add_rect(s5, gx, gy, 2.94, 3.30, fill=C_BEZEL_CARD, border=RGBColor(0x27, 0x3A, 0x52), border_pt=1.0, rounded=True, radius=0.05)
    cell_sz = 0.265
    cell_gap = 0.05
    grid_x0 = gx + 0.24
    grid_y0 = gy + 0.20
    anim(s5, m, 2, "fadezoom")
    for kind, grp, eff in (("plain", 3, "cell"), ("laptop", 4, "cellzoom"), ("charger", 5, "pop")):
        m = mark(s5)
        for r in range(8):
            for c in range(8):
                is_laptop = (r in (1, 2)) and (2 <= c <= 4)
                is_charger = (r == 3) and (c in (4, 5))
                cell_kind = "charger" if is_charger else ("laptop" if is_laptop else "plain")
                if cell_kind != kind:
                    continue
                ccol = C_ORANGE if is_charger else (C_BLUE if is_laptop else C_BEZEL_CELL)
                add_rect(s5, grid_x0 + c * (cell_sz + cell_gap),
                         grid_y0 + r * (cell_sz + cell_gap),
                         cell_sz, cell_sz, fill=ccol, border=None, rounded=True, radius=0.16)
        anim(s5, m, grp, eff)

    # Legend under 8x8 grid
    m = mark(s5)
    add_rect(s5, gx + 0.20, gy + 2.76, 0.16, 0.16, fill=C_BLUE, border=None, rounded=True, radius=0.2)
    add_text(s5, gx + 0.42, gy + 2.72, 2.40, 0.24, "Room laptop (in baseline — ignored)", size=9.5, color=RGBColor(0x93, 0xC5, 0xFD), bold=True)
    add_rect(s5, gx + 0.20, gy + 3.00, 0.16, 0.16, fill=C_ORANGE, border=None, rounded=True, radius=0.2)
    add_text(s5, gx + 0.42, gy + 2.96, 2.40, 0.24, "New charger >12 mm ([3,4], [3,5])", size=9.5, color=RGBColor(0xFD, 0xBA, 0x74), bold=True)
    anim(s5, m, 6, "fade")

    # Right half inside bezel: Student UI card
    m = mark(s5)
    rx, ry = bx + 3.34, by + 0.96
    add_rect(s5, rx, ry, 2.74, 3.30, fill=C_BEZEL_CARD, border=RGBColor(0x27, 0x3A, 0x52), border_pt=1.0, rounded=True, radius=0.05)
    add_text(s5, rx + 0.16, ry + 0.18, 2.42, 0.56, "Possible Item\nLeft Behind!", size=16, color=C_ORANGE, bold=True, line_spacing=1.1)
    add_text(s5, rx + 0.16, ry + 0.86, 2.42, 1.05,
             "2 new desk zones >12 mm.\nExisting room laptop ignored.\nRoom stays FREE for the next group.",
             size=11, color=RGBColor(0xE2, 0xE8, 0xF0), line_spacing=1.25)
    add_pill(s5, rx + 0.18, ry + 2.08, 2.38, 0.46, "Got It — Dismiss Alert", C_ORANGE, C_WHITE, size=11)
    add_pill(s5, rx + 0.18, ry + 2.66, 2.38, 0.42, "Book Room (120m)", C_GREEN_LIVE, C_BEZEL, size=10.5)

    # Bezel footer
    add_text(s5, bx + 0.24, by + 4.42, bw - 0.48, 0.36,
             "What the student sees on the 4.3\" door screen: Amber 8×8 diff map + instant 1-tap dismiss (no blocked room).",
             size=10.5, color=RGBColor(0x9C, 0xB2, 0xCA), align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    anim(s5, m, 7, "fadezoom")

    # Right side: 3 Clear Engineering Honesty Cards
    outcomes = [
        ("1 · RELIABLY DETECTED (ON-DESK NEW ITEM)", C_TEAL, C_TEAL_BG, C_TEAL_LINE,
         "At check-in, E84 snapshots an 8×8 desk baseline — so the pre-existing laptop is already baked in. At checkout, only newly elevated cells (>12 mm, ≥2 stable zones) light up in amber."),
        ("2 · AMBIGUOUS SHIFT OR SENSOR DROPOUT", C_ORANGE, C_ORANGE_BG, C_ORANGE_LN,
         "If the existing laptop was nudged or depth frames drop out, the firmware degrades honestly to a neutral 'Quick visual check' notice — never a false accusation and never blocking the next group."),
        ("3 · FLOOR / UNDER-TABLE (OUTSIDE DESK ToF)", C_BLUE, C_BLUE_BG, C_BLUE_LN,
         "An 8×8 desk sensor cannot see under the table. In PRIVACY_STRICT, the incoming group logs a one-tap anonymous Found Ticket (#0001); in opt-in EMPTY_ROOM_AI, local inference checks the floor."),
    ]
    for i, (hdr, acc, bg, ln, body) in enumerate(outcomes):
        oy = 1.82 + i * 1.71
        m = mark(s5)
        add_rect(s5, 6.86, oy, 6.10, 1.54, fill=bg, border=ln, border_pt=1.2, rounded=False)
        add_rect(s5, 6.86, oy, 0.12, 1.54, fill=acc, border=None, rounded=False)
        add_text(s5, 7.12, oy + 0.14, 5.68, 0.32, hdr, size=12.5, color=acc, bold=True)
        add_text(s5, 7.12, oy + 0.48, 5.68, 0.96, body, size=12.5, color=C_DARK, line_spacing=1.22)
        anim(s5, m, 8 + i, "rise")

    set_notes(s5, """[1:15 - 1:37 | 22 sec]
The judges' stress test: a laptop was already on the desk, then a charger was forgotten.
The baseline taken at check-in already contains the laptop, so only the two new amber cells trigger.
The student sees the map, taps Got it, and the room stays free. Unsure readings give a neutral notice, and floor items go to a Found Ticket.""")

    # =========================================================================
    # SLIDE 6 — 60-S DEMO: ONE ROOM END TO END (1:37–2:02 · 25 s)
    # =========================================================================
    sd = prs.slides.add_slide(layout_title_only)
    set_slide_title(sd, "60-s demo: one room end to end — mistakes handled")
    set_transition(sd, "push")
    demo_tiles = [
        ("1 · OPEN", True, "real_e84_open_screen.png", "Green LED · tap Book or press SW2", C_TEAL),
        ("2 · CHECK-IN QR", True, "real_e84_qr_screen.png", "Blue LED · scan or CAPSENSE · wrong code rejected", C_BLUE),
        ("3 · IN USE", False, "fw_inuse.png", "Red LED · desk baseline locked · one-tap End Early", C_RED_LED),
        ("4 · CHECK DESK", False, "fw_checkdesk.png", "Amber LED · charger found, laptop ignored · Got it", C_ORANGE),
        ("5 · FREE AGAIN", False, "fw_released.png", "Released early → bookable at once", C_TEAL),
        ("6 · NEXT GROUP", False, "fw_ticket.png", "Floor item → anonymous Found Ticket #0001", C_GOLD),
    ]
    tw_d, th_d, gx_d, gy_d = 4.06, 2.16, 0.205, 0.14
    for i, (label, real, img, cap, acc) in enumerate(demo_tiles):
        tx = 0.37 + (i % 3) * (tw_d + gx_d)
        ty = 1.20 + (i // 3) * (th_d + gy_d)
        m = mark(sd)
        add_rect(sd, tx, ty, tw_d, th_d, fill=C_BEZEL, border=acc, border_pt=1.8, rounded=True, radius=0.05)
        add_pill(sd, tx + 0.12, ty + 0.10, 1.80, 0.30, label, acc, C_WHITE, size=10.5)
        add_pill(sd, tx + tw_d - 1.62, ty + 0.10, 1.50, 0.30, "REAL E84" if real else "C99 FW MIRROR",
                 C_GREEN_LIVE if real else RGBColor(0x47, 0x55, 0x69), C_BEZEL if real else C_WHITE, size=9.5)
        add_picture_fit(sd, ASSET_DIR / img, tx + 0.12, ty + 0.48, tw_d - 0.24, 1.30)
        add_text(sd, tx + 0.10, ty + 1.80, tw_d - 0.20, 0.30, cap, size=10, color=RGBColor(0xE2, 0xE8, 0xF0),
                 bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        anim(sd, m, 1 + i, "fadezoom")

    m = mark(sd)
    add_rect(sd, 0.37, 5.80, 12.59, 0.62, fill=C_BANNER, border=None, rounded=True, radius=0.12)
    add_pill(sd, 0.55, 5.94, 2.05, 0.34, "HANDLES MISTAKES", C_ORANGE, C_WHITE, size=10.5)
    add_text(sd, 2.75, 5.86, 10.05, 0.50,
             "Wrong code → INVALID_CHECKIN_TOKEN, retry  ·  No-show → 5% auto-release  ·  "
             "False alarm → one-tap Got it  ·  Unsure sensor → neutral check",
             size=10.5, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    anim(sd, m, 7, "wipe")
    m = mark(sd)
    add_text(sd, 0.37, 6.46, 12.59, 0.34,
             "Honest: tiles 1–2 photographed on the real KIT_PSE84_EVAL in Infineon Live Lab. Tiles 3–6 = the same C99 firmware "
             "state machine in our UART mirror; 8×8 ToF + occupancy simulated.",
             size=10, color=C_MUTED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    anim(sd, m, 8, "fade")

    set_notes(sd, """[1:37 - 2:02 | 25 sec]
Here is one room end to end. Open on the real board, green LED. Book, and the board shows the QR, blue LED — a wrong code is rejected.
In use, red LED. At checkout the desk check finds the charger, amber; one tap dismisses it and the room is free again. The next group logs a floor item as an anonymous ticket.
To be clear: tiles one and two are Live Lab photos; three to six are the same C99 firmware in our mirror, with the depth sensor simulated.""")

    # =========================================================================
    # SLIDE 6 — REAL SILICON PROOF (1:55–2:25 · 30 s)
    # =========================================================================
    s6 = prs.slides.add_slide(layout_title_only)
    set_slide_title(s6, "Real silicon proof: flashed & live on KIT_PSE84_EVAL_EPC2")
    set_transition(s6, "push")

    # Left visual collage container: 2 screen close-ups stacked + full physical board with Blue LED
    # Top-left: Real 4.3" OPEN display
    m = mark(s6)
    add_rect(s6, 0.37, 1.32, 3.74, 2.64, fill=C_BEZEL, border=C_TEAL, border_pt=1.5, rounded=True, radius=0.04)
    add_picture_fit(s6, ASSET_DIR / "real_e84_open_screen.png", 0.48, 1.42, 3.52, 2.12)
    add_text(s6, 0.48, 3.58, 3.52, 0.32, "Live 4.3\" MIPI-DSI: ROOM 2B · FREE · OPEN",
             size=10, color=C_GREEN_LIVE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Bottom-left: Real 4.3" QR display
    add_rect(s6, 0.37, 4.12, 3.74, 2.66, fill=C_BEZEL, border=C_BLUE, border_pt=1.5, rounded=True, radius=0.04)
    add_picture_fit(s6, ASSET_DIR / "real_e84_qr_screen.png", 0.48, 4.22, 3.52, 2.14)
    add_text(s6, 0.48, 6.40, 3.52, 0.32, "Live 4.3\" MIPI-DSI: On-Chip ISO 18004 QR (690 321)",
             size=10, color=RGBColor(0x93, 0xC5, 0xFD), bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    anim(s6, m, 1, "fadezoom")

    # Middle: Full physical KIT_PSE84_EVAL_EPC2 board with EVK display & glowing Blue LED
    m = mark(s6)
    add_rect(s6, 4.28, 1.32, 3.68, 5.46, fill=C_BEZEL, border=C_TEAL, border_pt=1.8, rounded=True, radius=0.04)
    add_pill(s6, 4.50, 1.50, 3.24, 0.32, "INFINEON LIVE LAB · REAL HARDWARE", C_TEAL, C_WHITE, size=10)
    add_picture_fit(s6, ASSET_DIR / "real_e84_qr_board.png", 4.44, 1.94, 3.36, 3.82)
    add_text(s6, 4.44, 5.84, 3.36, 0.82,
             "Physical KIT_PSE84_EVAL_EPC2\n(PSE846GPS2DBZC4A) running Last Look E84.\nEVK Display QR + Blue status LED live.",
             size=10.5, color=RGBColor(0xE2, 0xE8, 0xF0), align=PP_ALIGN.CENTER, line_spacing=1.22)
    anim(s6, m, 2, "zoom")

    # Right column: 4 crisp verified engineering metrics
    metrics = [
        ("1.29 MB FLASHED LIVE", "ModusToolbox 3.9 · CM33 + CM55 LVGL v9.5",
         "Built & programmed app_combined.hex (1,290,240 B; verified 1,282,128 B) onto Live Lab EPC2 silicon.",
         C_TEAL, C_TEAL_BG, C_TEAL_LINE),
        ("2.78% FLASH · 12.66% RAM", "MCUboot-Signed Zephyr 4.5 EPC2 Image",
         "65,684 B Flash, 17,112 B RAM (zephyr.signed.hex). Portable C99 core is just 5,490 B text & 0 B static BSS.",
         C_BLUE, C_BLUE_BG, C_BLUE_LN),
        ("REAL SILICON DRIVERS", "Hardware Security & Telemetry Linked",
         "MXCRYPTO TRNG (QR entropy), Bosch BMI270 IMU, I²C0 CAPSENSE/ToF probe, MCWDT 4s watchdog, SW2/SW4 & RGB LED.",
         C_DARK, C_SURFACE, C_BORDER),
        ("14 / 14 TESTS PASSING", "Automated End-to-End Verification",
         "10 C99 core tests + Cortex-M55 LVGL compile check + ISO 18004 QR decode + UART bridge + Playwright E2E.",
         C_LIME, C_TEAL_BG, C_TEAL_LINE),
    ]
    for i, (big, sub, desc, acc, bg, ln) in enumerate(metrics):
        my = 1.32 + i * 1.40
        m = mark(s6)
        add_rect(s6, 8.16, my, 4.80, 1.26, fill=bg, border=ln, border_pt=1.1, rounded=False)
        add_rect(s6, 8.16, my, 0.11, 1.26, fill=acc, border=None, rounded=False)
        add_text(s6, 8.38, my + 0.08, 4.46, 0.30, big, size=14, color=acc, bold=True)
        add_text(s6, 8.38, my + 0.37, 4.46, 0.24, sub, size=10.5, color=C_DARK, bold=True)
        add_text(s6, 8.38, my + 0.62, 4.46, 0.58, desc, size=10.2, color=C_SLATE, line_spacing=1.15)
        anim(s6, m, 3 + i, "rise")

    set_notes(s6, """[2:02 - 2:25 | 23 sec]
And this is real silicon: a 1.29 MB ModusToolbox build flashed on the KIT_PSE84_EVAL in Infineon Live Lab — the open screen, the on-chip QR, and the blue check-in LED.
Plus a 65 KB MCUboot-signed Zephyr image with TRNG, BMI270, watchdog and UART — and 14 passing tests.""")

    # =========================================================================
    # SLIDE 7 — ARCHITECTURE & HONEST HARDWARE SPLIT (2:25–2:48 · 23 s)
    # =========================================================================
    s7 = prs.slides.add_slide(layout_title_only)
    set_slide_title(s7, "One portable C99 core — honest silicon vs. simulation split")
    set_transition(s7, "push")

    # Top 4-block horizontal architecture pipeline
    blocks = [
        ("1 · PORTABLE C99 CORE", "5,490 B · 0 B static BSS", "room_fsm.c · desk_diff.c\nprotocol_json.c · sensor_hal.c", C_TEAL),
        ("2 · REAL E84 TARGETS", "CM55 LVGL + CM33 Zephyr", "4.3\" MIPI-DSI QR Kiosk\nTRNG · BMI270 · MCWDT · LED", C_BLUE),
        ("3 · KITPROG3 UART", "115200 8N1 NDJSON", "Board-owned clock & state\nmedia_bytes_sent: 0", C_DARK),
        ("4 · COMPANION WEB", "Live 4.3\" Screen Mirror", "bridge.py auto-detects UART\nRaw NDJSON frame inspector", C_ORANGE),
    ]
    bw_p = 2.86
    bgap = 0.38
    for i, (t, sub, desc, col) in enumerate(blocks):
        px = 0.37 + i * (bw_p + bgap)
        m = mark(s7)
        add_rect(s7, px, 1.34, bw_p, 1.62, fill=C_SURFACE, border=C_BORDER, border_pt=1.1, rounded=False)
        add_rect(s7, px, 1.34, bw_p, 0.36, fill=col, border=None, rounded=False)
        add_text(s7, px + 0.10, 1.38, bw_p - 0.20, 0.28, t, size=10.5, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_text(s7, px + 0.12, 1.78, bw_p - 0.24, 0.28, sub, size=11.5, color=C_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_text(s7, px + 0.12, 2.10, bw_p - 0.24, 0.78, desc, size=10.5, color=C_SLATE, align=PP_ALIGN.CENTER, line_spacing=1.22)
        if i < 3:
            add_text(s7, px + bw_p + 0.03, 1.90, 0.32, 0.45, "→", size=22, color=C_TEAL, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        anim(s7, m, 1 + i, "wipe")

    # Bottom 2-column Honesty Split
    # Left: Real / Verified
    m = mark(s7)
    add_rect(s7, 0.37, 3.22, 6.12, 3.56, fill=C_TEAL_BG, border=C_TEAL_LINE, border_pt=1.3, rounded=False)
    add_rect(s7, 0.37, 3.22, 6.12, 0.56, fill=C_TEAL, border=None, rounded=False)
    add_text(s7, 0.58, 3.27, 5.70, 0.46, "✓  VERIFIED ON REAL E84 SILICON & SIGNED BUILDS", size=13.5, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_rich_bullets(s7, 0.56, 3.94, 5.74, 2.68, [
        ("Flashed on KIT_PSE84_EVAL_EPC2", "4.3\" 800×480 LVGL v9.5 kiosk + on-chip ISO 18004 QR code + RGB LEDs verified on Live Lab cameras."),
        ("Zephyr 4.5 Signed Firmware", "MXCRYPTO TRNG, Bosch BMI270 IMU, I²C0 auto-probe (0x08/0x29), MCWDT watchdog & KitProg3 UART linked."),
        ("Single Source of Truth", "The companion web app never computes room logic — every state transition runs in compiled C99."),
        ("Reproducible QA", "14/14 automated tests pass across C99 core, CM55 compile, ISO QR decode, UART & Playwright E2E."),
    ], bullet_color=C_TEAL, size=12.2, space_after=8)
    anim(s7, m, 5, "rise")

    # Right: Simulated & Next Milestones
    m = mark(s7)
    add_rect(s7, 6.84, 3.22, 6.12, 3.56, fill=C_ORANGE_BG, border=C_ORANGE_LN, border_pt=1.3, rounded=False)
    add_rect(s7, 6.84, 3.22, 6.12, 0.56, fill=C_ORANGE, border=None, rounded=False)
    add_text(s7, 7.05, 3.27, 5.70, 0.46, "◌  SIMULATED IN PROTOTYPE & NEXT MILESTONES", size=13.5, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_rich_bullets(s7, 7.03, 3.94, 5.74, 2.68, [
        ("External 8×8 ToF Depth Sensor", "VL53L5CX depth arrays are simulated via sensor_hal.c; I²C0 address 0x29 probe is ready for physical wiring."),
        ("Occupancy & Empty-Room AI", "Presence signals and opt-in floor checks are simulated today; target deployment is on-device Ethos-U55 NPU."),
        ("Live Lab Hardware Lesson", "Next patch adds edge-latched GPIO button interrupts so sub-30 ms web relay clicks never miss a poll tick."),
        ("External Services: None", "No cloud, no LLM APIs, 0 B media today. Campus calendar sync (Exchange) is a next step with zero PII."),
    ], bullet_color=C_ORANGE, size=12.2, space_after=8)
    anim(s7, m, 6, "rise")

    set_notes(s7, """[2:25 - 2:45 | 20 sec]
One 5.5 KB C99 core makes every decision on the board; the web page only mirrors UART JSON.
Honest split: display, QR, LEDs, buttons and TRNG run on the E84. The 8-by-8 ToF, occupancy and Ethos-U55 AI are simulated today.
External services: none — no cloud, no LLM APIs.""")

    # =========================================================================
    # SLIDE 9 — RUBRIC SCORECARD (2:45–2:58 · 13 s)
    # =========================================================================
    sr = prs.slides.add_slide(layout_title_only)
    set_slide_title(sr, "How we meet the 6 judging criteria")
    set_transition(sr, "push")
    columns = [
        ("CREATIVITY", C_TEAL, C_TEAL_BG, C_TEAL_LINE, False, [
            ("01 · PROBLEM", "Specific users: students hunting rooms, library staff, the next group. Ghost bookings lock rooms ≤2 h, chargers get lost, GDPR rules out cameras."),
            ("02 · IDEA", "A \"last look\" at the desk: 8×8 depth baseline at check-in, diff at checkout. Camera optional by hardware plug — not by policy."),
        ]),
        ("QUALITY OF INTERACTION", C_BLUE, C_BLUE_BG, C_BLUE_LN, True, [
            ("03 · EASE OF USE", "Scan or tap — no app, no login. LED + screen feedback at every step. Mistakes self-heal: code retry, no-show auto-release, one-tap dismiss."),
            ("04 · WORKING SCENARIO", "Book → QR → In use → Desk check → Dismiss → FREE on one C99 state machine. OPEN + QR live on the E84; full loop in the demo."),
        ]),
        ("USE OF THE BOARD", C_ORANGE, C_ORANGE_BG, C_ORANGE_LN, False, [
            ("05 · CAPABILITIES", "Touch display = UI · TRNG = token · SW2/SW4 + CAPSENSE = input · RGB LED = state · BMI270 = tamper · MCWDT = fail-safe · UART = proof."),
            ("06 · ON-BOARD LOGIC", "FSM, 5% timer, token check and desk diff run in C99 on the E84; the laptop only mirrors. Opt-in AI targets the on-chip Ethos-U55."),
        ]),
    ]
    colw, colg = 4.03, 0.25
    for ci, (head, acc, bg, ln, tie, cards_r) in enumerate(columns):
        cx = 0.37 + ci * (colw + colg)
        m = mark(sr)
        add_rect(sr, cx, 1.20, colw, 0.46, fill=acc, border=None, rounded=True, radius=0.14)
        add_text(sr, cx + 0.14, 1.22, colw - 0.28, 0.42, head, size=13, color=C_WHITE, bold=True,
                 align=PP_ALIGN.LEFT if tie else PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        if tie:
            add_pill(sr, cx + colw - 1.36, 1.29, 1.22, 0.28, "TIEBREAKER", C_GOLD, C_DARK, size=9.5)
        for k, (ttl, body) in enumerate(cards_r):
            cy = 1.78 + k * 2.16
            add_rect(sr, cx, cy, colw, 2.04, fill=bg, border=acc if tie else ln, border_pt=2.0 if tie else 1.2, rounded=False)
            add_rect(sr, cx, cy, 0.10, 2.04, fill=acc, border=None, rounded=False)
            add_text(sr, cx + 0.26, cy + 0.14, colw - 0.40, 0.34, ttl, size=14, color=acc, bold=True)
            add_text(sr, cx + 0.26, cy + 0.54, colw - 0.40, 1.42, body, size=12, color=C_DARK, line_spacing=1.22)
        anim(sr, m, 1 + ci, "rise")
    m = mark(sr)
    add_rect(sr, 0.37, 6.14, 12.59, 0.66, fill=C_BANNER, border=None, rounded=True, radius=0.12)
    add_pill(sr, 0.55, 6.30, 1.62, 0.34, "SIMULATED", C_ORANGE, C_WHITE, size=10.5)
    add_text(sr, 2.28, 6.20, 4.30, 0.54, "8×8 ToF depth · occupancy · Ethos-U55 AI", size=12, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_pill(sr, 6.62, 6.30, 2.30, 0.34, "EXTERNAL SERVICES", C_TEAL, C_WHITE, size=10.5)
    add_text(sr, 9.04, 6.20, 3.80, 0.54, "None — 0 cloud · 0 LLM APIs · 0 B media", size=12, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    anim(sr, m, 4, "wipe")

    set_notes(sr, """[2:45 - 2:58 | 13 sec]
Against your six criteria: specific users and need; an unexpected camera-optional idea; scan-or-tap that handles mistakes; a full scenario on one state machine; seven board capabilities with clear roles; and every decision made on the device.""")

    # =========================================================================
    # SLIDE 8 — OFFICIAL INFINEON FINAL CLOSING SLIDE (2:48–3:00 · 12 s)
    # =========================================================================
    s8 = prs.slides.add_slide(layout_final)
    set_transition(s8, "fade")
    # Logo protection zone on Final layout is x=3.20..10.13, y=2.10..5.48. Keep it 100% clear!
    m = mark(s8)
    add_text(s8, 0.68, 0.52, 11.97, 0.62, "Last Look E84", size=38, color=C_DARK, bold=True, align=PP_ALIGN.CENTER)
    anim(s8, m, 1, "fadezoom")
    m = mark(s8)
    add_text(s8, 0.68, 1.18, 11.97, 0.48, "Free rooms faster.  Recover items privately.  Zero cameras required.",
             size=18, color=C_TEAL, bold=True, align=PP_ALIGN.CENTER)
    anim(s8, m, 2, "rise")

    # Bottom bar below logo protection (y=5.62..6.95) + scannable GitHub QR on right (x=11.45)
    m = mark(s8)
    add_rect(s8, 0.68, 5.74, 10.35, 1.14, fill=C_TEAL_BG, border=C_TEAL_LINE, border_pt=1.2, rounded=True, radius=0.10)
    add_text(s8, 0.96, 5.88, 9.80, 0.40, "Thank you — Questions & Live Demo", size=19, color=C_DARK, bold=True)
    add_text(s8, 0.96, 6.32, 9.80, 0.42,
             "Code, Zephyr & ModusToolbox builds, 14 tests & demo video:   github.com/Saadbel37/last-look-e84",
             size=13, color=C_TEAL_DARK, bold=True)
    anim(s8, m, 3, "wipe")

    # Crisp scannable GitHub QR code bottom-right (outside logo protection box x>10.13, y>5.48)
    m = mark(s8)
    add_rect(s8, 11.30, 5.44, 1.50, 1.50, fill=C_WHITE, border=C_TEAL, border_pt=1.4, rounded=True, radius=0.06)
    add_picture_fit(s8, ASSET_DIR / "github_qr.png", 11.38, 5.52, 1.34, 1.34)
    add_text(s8, 11.24, 6.96, 1.62, 0.26, "Scan for GitHub Repo", size=9.5, color=C_SLATE, bold=True, align=PP_ALIGN.CENTER)
    anim(s8, m, 4, "pop")

    set_notes(s8, """[2:58 - 3:05 | 7 sec]
Last Look E84: free rooms faster, recover items privately. Scan for the repo — thank you!""")

    # Save to both repo & session files folder
    prs.save(str(OUT_PATH))
    print(f"Saved {len(prs.slides)} slides to {OUT_PATH}")


if __name__ == "__main__":
    build_deck()
