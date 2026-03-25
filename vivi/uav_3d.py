import math
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import pygame
import pywavefront
import serial
from OpenGL.GL import *
from OpenGL.GLU import *
from pygame.locals import DOUBLEBUF, KEYDOWN, K_c, K_ESCAPE, K_SPACE, K_x, OPENGL, QUIT


def rgba(r, g, b, a=1.0):
    return (r / 255.0, g / 255.0, b / 255.0, a)


DISPLAY_SIZE = (1280, 780)
TARGET_FPS = 60
MAX_POINTS = 240
COM_PORT = "COM6"
BAUD = 9600
BASE_DIR = Path(__file__).resolve().parent
MODEL_CANDIDATES = [
    BASE_DIR / "gerbera.obj",
    BASE_DIR / "assets" / "gerbera.obj",
    BASE_DIR / "models" / "gerbera.obj",
    Path(r"D:/uploads_files_6176064_UAV+Gerbera+OBJ/UAV Gerbera/gerbera.obj"),
]

MARGIN = 24
GAP = 18
HEADER_H = 82
GRAPH_H = 190
FOOTER_H = 78
SERIAL_STALE_SEC = 0.35
SERIAL_TIMEOUT_SEC = 1.0

THEME = {
    "bg_bottom": rgba(8, 12, 17),
    "bg_top": rgba(18, 28, 36),
    "grid_minor": rgba(100, 141, 160, 0.07),
    "grid_major": rgba(164, 199, 206, 0.12),
    "panel_bottom": rgba(8, 15, 21, 0.96),
    "panel_top": rgba(18, 29, 40, 0.96),
    "panel_soft": rgba(13, 23, 31, 0.94),
    "border": rgba(112, 142, 153, 0.58),
    "inner_border": rgba(54, 80, 91, 0.45),
    "accent": rgba(101, 214, 242),
    "accent_soft": rgba(101, 214, 242, 0.16),
    "hud": rgba(255, 193, 77),
    "hud_soft": rgba(255, 193, 77, 0.18),
    "roll": rgba(255, 118, 93),
    "pitch": rgba(104, 215, 169),
    "yaw": rgba(104, 156, 255),
    "temp": rgba(255, 188, 96),
    "text": rgba(228, 236, 239),
    "muted": rgba(150, 170, 177),
    "success": rgba(82, 210, 151),
    "warning": rgba(255, 193, 77),
    "danger": rgba(255, 112, 112),
    "shadow": rgba(0, 0, 0, 0.34),
}


@dataclass
class DashboardState:
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    temp: float = 0.0
    paused: bool = False
    mouse_down: bool = False
    packets_received: int = 0
    packets_per_second: float = 0.0
    frame_rate: float = 0.0
    last_packet_time: float = 0.0
    serial_error: str = ""
    model_name: str = "Fallback UAV"
    model_mode: str = "Fallback"


def to_rgb_bytes(color):
    return tuple(int(max(0.0, min(1.0, channel)) * 255) for channel in color[:3])


def clamp(value, min_value, max_value):
    return max(min_value, min(max_value, value))


def normalize_yaw(value):
    return ((value + 180.0) % 360.0) - 180.0


def format_angle(value):
    return f"{value:+.1f}"


def get_mouse_pos_bl(size):
    mouse_x, mouse_y = pygame.mouse.get_pos()
    return mouse_x, size[1] - mouse_y


def load_scene():
    for candidate in MODEL_CANDIDATES:
        if not candidate.exists():
            continue

        try:
            scene_obj = pywavefront.Wavefront(str(candidate), collect_faces=True)
            print(f"Loaded model: {candidate}")
            return scene_obj, candidate.stem.replace("_", " ").title(), "OBJ"
        except Exception as exc:
            print(f"Model load failed at {candidate}: {exc}")

    print("3D model not found, using fallback UAV shape")
    return None, "Fallback UAV", "Fallback"


scene, model_name, model_mode = load_scene()
serial_buffer = bytearray()
roll_history = deque(maxlen=MAX_POINTS)
pitch_history = deque(maxlen=MAX_POINTS)
yaw_history = deque(maxlen=MAX_POINTS)
packet_times = deque(maxlen=120)
state = DashboardState(model_name=model_name, model_mode=model_mode)

try:
    ser = serial.Serial(COM_PORT, BAUD, timeout=0)
    ser.reset_input_buffer()
    print("Serial connected")
except Exception as exc:
    ser = None
    state.serial_error = str(exc)
    print("Serial not connected")


def make_font(name, size, bold=False):
    return pygame.font.SysFont(name, size, bold=bold)


def draw_rect(x, y, w, h, color):
    glColor4f(*color)
    glBegin(GL_QUADS)
    glVertex2f(x, y)
    glVertex2f(x + w, y)
    glVertex2f(x + w, y + h)
    glVertex2f(x, y + h)
    glEnd()


def draw_gradient_rect(x, y, w, h, bottom_color, top_color):
    glBegin(GL_QUADS)
    glColor4f(*bottom_color)
    glVertex2f(x, y)
    glVertex2f(x + w, y)
    glColor4f(*top_color)
    glVertex2f(x + w, y + h)
    glVertex2f(x, y + h)
    glEnd()


def draw_outline(x, y, w, h, color, width=1.0):
    glColor4f(*color)
    glLineWidth(width)
    glBegin(GL_LINE_LOOP)
    glVertex2f(x, y)
    glVertex2f(x + w, y)
    glVertex2f(x + w, y + h)
    glVertex2f(x, y + h)
    glEnd()


def draw_corner_marks(rect, color, length=12, width=1.0):
    x1, y1 = rect.x, rect.y
    x2, y2 = rect.x + rect.w, rect.y + rect.h
    draw_line(x1, y1, x1 + length, y1, color, width)
    draw_line(x1, y1, x1, y1 + length, color, width)
    draw_line(x2 - length, y1, x2, y1, color, width)
    draw_line(x2, y1, x2, y1 + length, color, width)
    draw_line(x1, y2 - length, x1, y2, color, width)
    draw_line(x1, y2, x1 + length, y2, color, width)
    draw_line(x2 - length, y2, x2, y2, color, width)
    draw_line(x2, y2 - length, x2, y2, color, width)


def draw_line(x1, y1, x2, y2, color, width=1.0):
    glColor4f(*color)
    glLineWidth(width)
    glBegin(GL_LINES)
    glVertex2f(x1, y1)
    glVertex2f(x2, y2)
    glEnd()


def draw_circle_outline(cx, cy, radius, color, width=1.0, segments=48):
    glColor4f(*color)
    glLineWidth(width)
    glBegin(GL_LINE_LOOP)
    for i in range(segments):
        angle = (2.0 * math.pi * i) / segments
        glVertex2f(cx + math.cos(angle) * radius, cy + math.sin(angle) * radius)
    glEnd()


def draw_text(x, y, text, font_key="body", color=THEME["text"], align="left"):
    surface = FONTS[font_key].render(str(text), True, to_rgb_bytes(color))
    text_data = pygame.image.tostring(surface, "RGBA", True)

    if align == "center":
        x -= surface.get_width() / 2
    elif align == "right":
        x -= surface.get_width()

    glWindowPos2d(int(x), int(y))
    glDrawPixels(
        surface.get_width(),
        surface.get_height(),
        GL_RGBA,
        GL_UNSIGNED_BYTE,
        text_data,
    )


def fit_text(text, font_key, max_width):
    if max_width <= 0:
        return ""

    rendered = str(text)
    if FONTS[font_key].size(rendered)[0] <= max_width:
        return rendered

    ellipsis = "..."
    trimmed = rendered
    while trimmed and FONTS[font_key].size(trimmed + ellipsis)[0] > max_width:
        trimmed = trimmed[:-1]

    return (trimmed + ellipsis) if trimmed else ellipsis


def draw_panel_background(rect, accent=THEME["accent"], accent_alpha=0.9):
    draw_rect(rect.x + 4, rect.y - 4, rect.w, rect.h, THEME["shadow"])
    draw_gradient_rect(rect.x, rect.y, rect.w, rect.h, THEME["panel_bottom"], THEME["panel_top"])
    draw_rect(rect.x, rect.y + rect.h - 3, rect.w, 3, (accent[0], accent[1], accent[2], accent_alpha))
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.2)
    draw_outline(rect.x + 5, rect.y + 5, rect.w - 10, rect.h - 10, THEME["inner_border"], 1.0)
    draw_corner_marks(rect, accent, 14, 1.5)


def draw_badge(rect, label, value, tone):
    draw_gradient_rect(rect.x, rect.y, rect.w, rect.h, THEME["panel_bottom"], THEME["panel_soft"])
    draw_rect(rect.x, rect.y, 5, rect.h, tone)
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.0)
    draw_text(rect.x + 12, rect.y + rect.h - 18, fit_text(label, "tiny", rect.w - 24), "tiny", THEME["muted"])
    draw_text(rect.x + 12, rect.y + 9, fit_text(value, "small_bold", rect.w - 24), "small_bold", tone)


def draw_metric_card(rect, label, value, color, min_value, max_value, unit):
    ratio = clamp((value - min_value) / (max_value - min_value), 0.0, 1.0)
    draw_gradient_rect(rect.x, rect.y, rect.w, rect.h, THEME["panel_bottom"], THEME["panel_soft"])
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.0)
    draw_rect(rect.x, rect.y, rect.w * ratio, 5, color)
    draw_text(rect.x + 14, rect.y + rect.h - 18, label, "tiny", THEME["muted"])
    draw_text(
        rect.x + (rect.w / 2.0),
        rect.y + 28,
        f"{value:+.1f}" if unit != "C" else f"{value:.1f}",
        "metric",
        color,
        "center",
    )
    draw_text(rect.x + (rect.w / 2.0), rect.y + 12, unit, "tiny", THEME["muted"], "center")


def draw_progress_bar(rect, label, value, min_value, max_value, color, value_text):
    ratio = clamp((value - min_value) / (max_value - min_value), 0.0, 1.0)
    draw_rect(rect.x, rect.y, rect.w, rect.h, rgba(255, 255, 255, 0.05))
    draw_rect(rect.x, rect.y, rect.w * ratio, rect.h, color)
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.0)
    draw_text(rect.x, rect.y + rect.h + 8, label, "tiny", THEME["muted"])
    draw_text(rect.x + rect.w, rect.y + rect.h + 8, value_text, "tiny", THEME["text"], "right")


def draw_background(size, now):
    width, height = size
    pulse = 0.5 + 0.5 * math.sin(now * 0.7)
    draw_gradient_rect(0, 0, width, height, THEME["bg_bottom"], THEME["bg_top"])
    draw_rect(width * 0.58, height * 0.56, width * 0.31, 160, rgba(72, 129, 148, 0.07 + 0.03 * pulse))
    draw_rect(width * 0.10, height * 0.14, width * 0.24, 128, rgba(255, 193, 77, 0.035 + 0.02 * pulse))

    for x in range(0, width + 1, 64):
        line_color = THEME["grid_major"] if x % 256 == 0 else THEME["grid_minor"]
        draw_line(x, 0, x, height, line_color, 1.0)

    for y in range(0, height + 1, 64):
        line_color = THEME["grid_major"] if y % 256 == 0 else THEME["grid_minor"]
        draw_line(0, y, width, y, line_color, 1.0)

    sweep_x = (now * 90.0) % (width + 220.0) - 220.0
    draw_gradient_rect(sweep_x, 0, 180, height, rgba(255, 193, 77, 0.0), rgba(255, 193, 77, 0.05))
    draw_gradient_rect(sweep_x + 90, 0, 120, height, rgba(101, 214, 242, 0.0), rgba(101, 214, 242, 0.03))


def read_latest_sample():
    global serial_buffer

    if not ser:
        return None

    waiting = ser.in_waiting
    if waiting <= 0:
        return None

    serial_buffer.extend(ser.read(waiting))
    chunks = serial_buffer.split(b"\n")
    serial_buffer = bytearray(chunks[-1])

    for raw_line in reversed(chunks[:-1]):
        line = raw_line.strip().decode(errors="ignore")
        if not line:
            continue

        data = [item.strip() for item in line.split(",")]
        if len(data) < 4:
            continue

        try:
            return (
                float(data[0]),
                float(data[1]),
                float(data[2]),
                float(data[3]),
            )
        except ValueError:
            continue

    return None


def flush_serial_input():
    global serial_buffer

    serial_buffer.clear()
    if ser:
        ser.reset_input_buffer()


def clear_history():
    roll_history.clear()
    pitch_history.clear()
    yaw_history.clear()
    packet_times.clear()
    state.packets_per_second = 0.0


def send_zero_yaw():
    global ser

    state.yaw = 0.0
    if not ser:
        return

    try:
        ser.write(b"C\n")
    except Exception as exc:
        state.serial_error = str(exc)
        try:
            ser.close()
        except Exception:
            pass
        ser = None


def toggle_pause():
    state.paused = not state.paused
    if not state.paused:
        flush_serial_input()


def update_serial_data():
    global ser

    if state.paused or not ser:
        return

    try:
        sample = read_latest_sample()
    except Exception as exc:
        state.serial_error = str(exc)
        try:
            ser.close()
        except Exception:
            pass
        ser = None
        flush_serial_input()
        return

    if sample is None:
        return

    now = time.perf_counter()
    state.roll, state.pitch, state.yaw, state.temp = sample
    state.yaw = normalize_yaw(state.yaw)
    state.last_packet_time = now
    state.packets_received += 1
    state.serial_error = ""

    roll_history.append(state.roll)
    pitch_history.append(state.pitch)
    yaw_history.append(state.yaw)
    packet_times.append(now)

    if len(packet_times) >= 2:
        elapsed = packet_times[-1] - packet_times[0]
        if elapsed > 0:
            state.packets_per_second = (len(packet_times) - 1) / elapsed


def get_link_status(now):
    if state.paused:
        return "PAUSED", THEME["warning"], "Feed frozen by operator"

    if not ser:
        detail = state.serial_error if state.serial_error else f"No serial link on {COM_PORT}"
        return "OFFLINE", THEME["danger"], detail

    if state.last_packet_time == 0.0:
        return "WAITING", THEME["warning"], f"Listening on {COM_PORT}"

    age = now - state.last_packet_time
    if age < SERIAL_STALE_SEC:
        return "LIVE", THEME["success"], f"Data age {age * 1000.0:.0f} ms"
    if age < SERIAL_TIMEOUT_SEC:
        return "STALE", THEME["warning"], f"Data age {age * 1000.0:.0f} ms"
    return "TIMEOUT", THEME["danger"], f"Last packet {age:.2f} s ago"


def heading_label(value):
    heading = int(round(value)) % 360
    if heading == 0:
        return "N"
    if heading == 90:
        return "E"
    if heading == 180:
        return "S"
    if heading == 270:
        return "W"
    return str(heading)


def build_layout(size):
    width, height = size
    header = pygame.Rect(MARGIN, height - MARGIN - HEADER_H, width - (2 * MARGIN), HEADER_H)
    footer = pygame.Rect(MARGIN, MARGIN, width - (2 * MARGIN), FOOTER_H)
    graph = pygame.Rect(MARGIN, footer.y + footer.h + GAP, width - (2 * MARGIN), GRAPH_H)

    content_y = graph.y + graph.h + GAP
    content_h = header.y - GAP - content_y
    content_w = width - (2 * MARGIN)
    viewport_w = int(content_w * 0.61)
    telemetry_w = content_w - viewport_w - GAP

    viewport = pygame.Rect(MARGIN, content_y, viewport_w, content_h)
    telemetry = pygame.Rect(viewport.x + viewport.w + GAP, content_y, telemetry_w, content_h)

    button_y = footer.y + 12
    button_h = footer.h - 24
    right = footer.x + footer.w - 18

    buttons = {}
    for name, width_px in (
        ("exit", 112),
        ("pause", 140),
        ("zero", 144),
        ("clear", 156),
    ):
        buttons[name] = pygame.Rect(right - width_px, button_y, width_px, button_h)
        right -= width_px + 12

    return {
        "header": header,
        "viewport": viewport,
        "telemetry": telemetry,
        "graph": graph,
        "footer": footer,
        "buttons": buttons,
    }


def set_2d_projection(size):
    width, height = size
    glViewport(0, 0, width, height)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glOrtho(0, width, 0, height, -1, 1)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()


def draw_axes():
    glLineWidth(3.0)
    glBegin(GL_LINES)

    glColor3f(1.0, 0.25, 0.25)
    glVertex3f(0.0, 0.0, 0.0)
    glVertex3f(3.0, 0.0, 0.0)

    glColor3f(0.25, 1.0, 0.55)
    glVertex3f(0.0, 0.0, 0.0)
    glVertex3f(0.0, 3.0, 0.0)

    glColor3f(0.35, 0.6, 1.0)
    glVertex3f(0.0, 0.0, 0.0)
    glVertex3f(0.0, 0.0, 3.0)

    glEnd()


def draw_box(x1, y1, z1, x2, y2, z2):
    glBegin(GL_QUADS)

    glVertex3f(x1, y1, z2)
    glVertex3f(x2, y1, z2)
    glVertex3f(x2, y2, z2)
    glVertex3f(x1, y2, z2)

    glVertex3f(x1, y1, z1)
    glVertex3f(x1, y2, z1)
    glVertex3f(x2, y2, z1)
    glVertex3f(x2, y1, z1)

    glVertex3f(x1, y1, z1)
    glVertex3f(x1, y1, z2)
    glVertex3f(x1, y2, z2)
    glVertex3f(x1, y2, z1)

    glVertex3f(x2, y1, z1)
    glVertex3f(x2, y2, z1)
    glVertex3f(x2, y2, z2)
    glVertex3f(x2, y1, z2)

    glVertex3f(x1, y2, z1)
    glVertex3f(x1, y2, z2)
    glVertex3f(x2, y2, z2)
    glVertex3f(x2, y2, z1)

    glVertex3f(x1, y1, z1)
    glVertex3f(x2, y1, z1)
    glVertex3f(x2, y1, z2)
    glVertex3f(x1, y1, z2)

    glEnd()


def draw_fallback_uav():
    glColor3f(0.88, 0.9, 0.95)
    draw_box(-0.65, -0.14, -0.2, 0.65, 0.14, 0.2)

    glColor3f(0.18, 0.2, 0.24)
    draw_box(-2.05, -0.06, -0.06, 2.05, 0.06, 0.06)
    draw_box(-0.06, -0.06, -2.05, 0.06, 0.06, 2.05)

    glColor3f(0.99, 0.44, 0.24)
    draw_box(1.78, -0.08, 1.78, 2.18, 0.08, 2.18)
    draw_box(-2.18, -0.08, 1.78, -1.78, 0.08, 2.18)
    draw_box(1.78, -0.08, -2.18, 2.18, 0.08, -1.78)
    draw_box(-2.18, -0.08, -2.18, -1.78, 0.08, -1.78)


def draw_model():
    if scene is None:
        draw_fallback_uav()
        return

    mesh_items = list(scene.meshes.items())
    body_meshes = [mesh for name, mesh in mesh_items if name.lower() == "body"]
    meshes = body_meshes if body_meshes else [mesh for _, mesh in mesh_items]

    if not meshes:
        draw_fallback_uav()
        return

    glColor3f(0.88, 0.9, 0.95)

    for mesh in meshes:
        for face in mesh.faces:
            glBegin(GL_POLYGON)
            for vertex in face:
                if isinstance(vertex, tuple):
                    vertex = vertex[0]
                point = scene.vertices[vertex]
                glVertex3f(point[0], point[1], point[2])
            glEnd()


def draw_label_3d(x, y, z, text):
    glPushMatrix()
    glTranslatef(x, y, z)
    glRotatef(state.yaw, 0.0, 1.0, 0.0)
    glRotatef(-state.pitch, 1.0, 0.0, 0.0)
    glRotatef(state.roll, 0.0, 0.0, 1.0)

    surface = FONTS["small_bold"].render(text, True, to_rgb_bytes(THEME["text"]))
    data = pygame.image.tostring(surface, "RGBA", True)

    glRasterPos3f(0.0, 0.0, 0.0)
    glDrawPixels(
        surface.get_width(),
        surface.get_height(),
        GL_RGBA,
        GL_UNSIGNED_BYTE,
        data,
    )
    glPopMatrix()


def draw_3d_viewport(rect):
    glEnable(GL_SCISSOR_TEST)
    glScissor(int(rect.x + 1), int(rect.y + 1), int(rect.w - 2), int(rect.h - 2))
    glViewport(int(rect.x), int(rect.y), int(rect.w), int(rect.h))
    glClear(GL_DEPTH_BUFFER_BIT)

    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(42.0, rect.w / max(rect.h, 1), 0.1, 100.0)

    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    glTranslatef(0.0, 0.0, -8.5)

    glPushMatrix()
    glRotatef(-state.yaw, 0.0, 1.0, 0.0)
    glRotatef(state.roll, 1.0, 0.0, 0.0)
    glRotatef(-state.pitch, 0.0, 0.0, 1.0)

    draw_axes()
    draw_model()
    draw_label_3d(3.2, 0.0, 0.0, "X")
    draw_label_3d(0.0, 3.2, 0.0, "Y")
    draw_label_3d(0.0, 0.0, 3.2, "Z")
    glPopMatrix()

    glDisable(GL_SCISSOR_TEST)


def draw_header(rect, now):
    link_label, link_color, _ = get_link_status(now)
    draw_panel_background(rect, THEME["hud"], 1.0)
    badge_y = rect.y + 14
    badge_w = 118
    gap = 8
    right = rect.x + rect.w - 18

    badges = [
        ("FPS", f"{state.frame_rate:4.1f}", THEME["accent"]),
        ("RATE", f"{state.packets_per_second:4.1f} hz", THEME["accent"]),
        ("MODEL", state.model_mode.upper(), THEME["warning"] if state.model_mode == "Fallback" else THEME["accent"]),
        ("PORT", COM_PORT if ser else "NONE", THEME["muted"]),
        ("LINK", link_label, link_color),
    ]

    badge_span = (len(badges) * badge_w) + ((len(badges) - 1) * gap)
    title_max_width = rect.w - badge_span - 76

    draw_text(
        rect.x + 22,
        rect.y + rect.h - 30,
        fit_text("TACTICAL UAV ATTITUDE CONSOLE", "hero", title_max_width),
        "hero",
        THEME["text"],
    )
    draw_text(
        rect.x + 22,
        rect.y + 18,
        fit_text(
            "IMU-fed flight telemetry, orientation fusion, and mission-ready situational awareness",
            "small",
            title_max_width,
        ),
        "small",
        THEME["muted"],
    )
    draw_text(
        rect.x + 22,
        rect.y + 54,
        "CALLSIGN VIVI-01   SECTOR LOCAL   PROFILE ATTITUDE TEST",
        "tiny",
        THEME["hud"],
    )

    for label, value, tone in badges:
        badge_rect = pygame.Rect(right - badge_w, badge_y, badge_w, 38)
        draw_badge(badge_rect, label, value, tone)
        right -= badge_w + gap


def draw_viewport_overlay(rect, now):
    link_label, link_color, _ = get_link_status(now)
    top_strip = pygame.Rect(rect.x + 16, rect.y + rect.h - 54, 318, 38)
    bottom_strip = pygame.Rect(rect.x + 16, rect.y + 16, rect.w - 32, 38)
    badge_rect = pygame.Rect(rect.x + rect.w - 150, rect.y + rect.h - 54, 134, 38)

    draw_gradient_rect(top_strip.x, top_strip.y, top_strip.w, top_strip.h, rgba(3, 8, 14, 0.86), rgba(18, 30, 48, 0.82))
    draw_outline(top_strip.x, top_strip.y, top_strip.w, top_strip.h, THEME["border"], 1.0)
    draw_text(top_strip.x + 14, top_strip.y + 12, "PRIMARY ATTITUDE VIEW", "title", THEME["text"])
    draw_text(
        top_strip.x + 210,
        top_strip.y + 12,
        fit_text(state.model_name, "small", top_strip.w - 224),
        "small",
        THEME["muted"],
    )

    draw_badge(badge_rect, "STATUS", link_label, link_color)

    draw_gradient_rect(bottom_strip.x, bottom_strip.y, bottom_strip.w, bottom_strip.h, rgba(3, 8, 14, 0.78), rgba(18, 30, 48, 0.72))
    draw_outline(bottom_strip.x, bottom_strip.y, bottom_strip.w, bottom_strip.h, THEME["border"], 1.0)
    draw_text(
        bottom_strip.x + 16,
        bottom_strip.y + 12,
        fit_text(
            f"ATT  R {format_angle(state.roll)}   P {format_angle(state.pitch)}   Y {format_angle(state.yaw)}   T {state.temp:.1f} C",
            "small",
            bottom_strip.w - 28,
        ),
        "small",
        THEME["text"],
    )


def draw_heading_tape(rect, yaw_value):
    center_x = rect.x + (rect.w / 2.0)
    heading = yaw_value % 360.0

    draw_gradient_rect(rect.x, rect.y, rect.w, rect.h, THEME["panel_bottom"], THEME["panel_soft"])
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.0)

    for delta in range(-90, 91, 15):
        label_value = (heading + delta) % 360.0
        x = center_x + (delta / 90.0) * ((rect.w / 2.0) - 24.0)
        is_major = (delta % 30) == 0
        tick_h = 18 if is_major else 10
        draw_line(x, rect.y + 12, x, rect.y + 12 + tick_h, THEME["muted"], 1.0)
        if is_major:
            draw_text(x, rect.y + rect.h - 23, heading_label(label_value), "tiny", THEME["text"], "center")

    draw_line(center_x, rect.y + 8, center_x, rect.y + rect.h - 8, THEME["accent"], 2.0)
    draw_text(center_x, rect.y + 16, f"HDG {heading:05.1f}", "small_bold", THEME["accent"], "center")


def draw_horizon(rect, roll_value, pitch_value):
    center_x = rect.x + (rect.w / 2.0)
    center_y = rect.y + (rect.h / 2.0)
    radius = min(rect.w, rect.h) * 0.42
    pitch_shift = -clamp(pitch_value, -30.0, 30.0) * 2.2
    angle = math.radians(roll_value)
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    span = radius * 2.5

    def transform(local_x, local_y):
        y_local = local_y + pitch_shift
        return (
            center_x + (local_x * cos_a) - (y_local * sin_a),
            center_y + (local_x * sin_a) + (y_local * cos_a),
        )

    draw_gradient_rect(rect.x, rect.y, rect.w, rect.h, THEME["panel_bottom"], THEME["panel_soft"])
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.0)

    glEnable(GL_SCISSOR_TEST)
    glScissor(int(rect.x + 1), int(rect.y + 1), int(rect.w - 2), int(rect.h - 2))

    glBegin(GL_QUADS)
    glColor4f(*rgba(77, 142, 206, 0.85))
    for vertex in (
        transform(-span, 0.0),
        transform(span, 0.0),
        transform(span, span),
        transform(-span, span),
    ):
        glVertex2f(*vertex)
    glColor4f(*rgba(158, 96, 52, 0.85))
    for vertex in (
        transform(-span, -span),
        transform(span, -span),
        transform(span, 0.0),
        transform(-span, 0.0),
    ):
        glVertex2f(*vertex)
    glEnd()

    for mark in range(-20, 21, 10):
        line_half = radius * (0.34 if mark == 0 else 0.22)
        x1, y1 = transform(-line_half, mark * 2.2)
        x2, y2 = transform(line_half, mark * 2.2)
        draw_line(x1, y1, x2, y2, THEME["text"], 1.2 if mark == 0 else 1.0)

    glDisable(GL_SCISSOR_TEST)

    draw_circle_outline(center_x, center_y, radius, THEME["text"], 1.2)
    draw_line(center_x - 18, center_y, center_x + 18, center_y, THEME["accent"], 2.0)
    draw_line(center_x, center_y - 10, center_x, center_y + 10, THEME["accent"], 2.0)
    draw_text(center_x, rect.y + rect.h - 20, f"ROLL {roll_value:+.1f}", "tiny", THEME["muted"], "center")
    draw_text(center_x, rect.y + 10, f"PITCH {pitch_value:+.1f}", "tiny", THEME["muted"], "center")


def draw_telemetry_panel(rect, now):
    link_label, link_color, link_detail = get_link_status(now)
    draw_panel_background(rect, THEME["accent"], 0.95)
    draw_text(rect.x + 18, rect.y + rect.h - 28, "FLIGHT METRICS", "title", THEME["text"])
    draw_text(
        rect.x + 18,
        rect.y + rect.h - 48,
        fit_text(link_detail, "tiny", rect.w - 36),
        "tiny",
        THEME["muted"],
    )

    card_gap = 10
    card_w = (rect.w - (2 * 18) - (3 * card_gap)) / 4.0
    card_h = 78
    card_y = rect.y + rect.h - 140
    card_x = rect.x + 18
    metric_cards = [
        ("ROLL", state.roll, THEME["roll"], -90.0, 90.0, "deg"),
        ("PITCH", state.pitch, THEME["pitch"], -90.0, 90.0, "deg"),
        ("YAW", state.yaw, THEME["yaw"], -180.0, 180.0, "deg"),
        ("TEMP", state.temp, THEME["temp"], 15.0, 60.0, "C"),
    ]

    for label, value, color, min_value, max_value, unit in metric_cards:
        metric_rect = pygame.Rect(card_x, card_y, card_w, card_h)
        draw_metric_card(metric_rect, label, value, color, min_value, max_value, unit)
        card_x += card_w + card_gap

    lower_y = rect.y + 18
    lower_h = card_y - 14 - lower_y
    bar_h = 10
    bar_gap = 16
    bar_zone_h = 46
    info_y = lower_y + bar_zone_h + 10
    info_h = max(96, lower_h - bar_zone_h - 10)
    horizon_size = min(136, info_h)
    horizon_rect = pygame.Rect(rect.x + 18, info_y, horizon_size, horizon_size)
    draw_horizon(horizon_rect, state.roll, state.pitch)

    info_x = horizon_rect.x + horizon_rect.w + 18
    info_w = rect.x + rect.w - 18 - info_x
    info_rect = pygame.Rect(info_x, info_y, info_w, info_h)
    draw_gradient_rect(info_rect.x, info_rect.y, info_rect.w, info_rect.h, THEME["panel_bottom"], THEME["panel_soft"])
    draw_outline(info_rect.x, info_rect.y, info_rect.w, info_rect.h, THEME["border"], 1.0)

    tape_rect = pygame.Rect(info_rect.x + 10, info_rect.y + info_rect.h - 44, info_rect.w - 20, 34)
    draw_heading_tape(tape_rect, state.yaw)

    if state.last_packet_time > 0.0:
        age_text = f"{(now - state.last_packet_time) * 1000.0:4.0f} ms"
    else:
        age_text = "--"

    rows = [
        ("Link", f"{link_label} / {age_text}"),
        ("Port", COM_PORT if ser else "None"),
        ("Perf", f"{state.frame_rate:4.1f} fps / {state.packets_per_second:4.1f} hz"),
    ]

    row_y = info_rect.y + info_rect.h - 62
    for label, value in rows:
        draw_text(info_x, row_y, label.upper(), "tiny", THEME["muted"])
        draw_text(
            info_x + info_w,
            row_y,
            fit_text(value, "small_bold", info_w - 70),
            "small_bold",
            THEME["text"],
            "right",
        )
        row_y -= 16

    bar_w = rect.w - 36
    temp_bar_rect = pygame.Rect(rect.x + 18, lower_y + bar_gap + bar_h, bar_w, bar_h)
    draw_progress_bar(
        temp_bar_rect,
        "Temperature envelope",
        state.temp,
        15.0,
        60.0,
        THEME["temp"],
        f"{state.temp:.1f} C",
    )

    stability = 100.0 - min(100.0, abs(state.roll) + abs(state.pitch))
    stability_bar_rect = pygame.Rect(rect.x + 18, lower_y, bar_w, bar_h)
    draw_progress_bar(
        stability_bar_rect,
        "Attitude stability",
        stability,
        0.0,
        100.0,
        link_color,
        f"{stability:4.0f} %",
    )


def draw_graph_panel(rect):
    draw_panel_background(rect, THEME["accent"], 0.9)
    draw_text(rect.x + 18, rect.y + rect.h - 28, "ATTITUDE HISTORY TRACK", "title", THEME["text"])

    if state.packets_per_second > 0.1:
        window_seconds = len(roll_history) / state.packets_per_second
        subtitle = f"{len(roll_history)} samples visible   window {window_seconds:.1f} s"
    else:
        subtitle = f"{len(roll_history)} samples visible"

    draw_text(
        rect.x + rect.w - 18,
        rect.y + rect.h - 28,
        fit_text(subtitle, "small", rect.w - 260),
        "small",
        THEME["muted"],
        "right",
    )

    legend_y = rect.y + rect.h - 56
    legend_x = rect.x + 18
    for label, color in (("ROLL", THEME["roll"]), ("PITCH", THEME["pitch"]), ("YAW", THEME["yaw"])):
        draw_rect(legend_x, legend_y + 4, 12, 12, color)
        draw_text(legend_x + 18, legend_y + 2, label, "tiny", THEME["muted"])
        legend_x += 84

    plot = pygame.Rect(rect.x + 54, rect.y + 26, rect.w - 76, rect.h - 92)

    for tick in (-180, -90, 0, 90, 180):
        ratio = (tick + 180.0) / 360.0
        y = plot.y + plot.h - (ratio * plot.h)
        color = THEME["grid_major"] if tick == 0 else THEME["grid_minor"]
        draw_line(plot.x, y, plot.x + plot.w, y, color, 1.0)
        draw_text(plot.x - 10, y - 6, f"{tick:+d}", "tiny", THEME["muted"], "right")

    for x_index in range(6):
        x = plot.x + (x_index / 5.0) * plot.w
        draw_line(x, plot.y, x, plot.y + plot.h, THEME["grid_minor"], 1.0)

    if len(roll_history) >= 2:
        glEnable(GL_SCISSOR_TEST)
        glScissor(int(plot.x), int(plot.y), int(plot.w), int(plot.h))

        for history, color in (
            (roll_history, THEME["roll"]),
            (pitch_history, THEME["pitch"]),
            (yaw_history, THEME["yaw"]),
        ):
            glColor4f(*color)
            glLineWidth(2.2)
            glBegin(GL_LINE_STRIP)
            for index, value in enumerate(history):
                clamped = clamp(value, -180.0, 180.0)
                px = plot.x + (index / (len(history) - 1)) * plot.w
                py = plot.y + plot.h - (((clamped + 180.0) / 360.0) * plot.h)
                glVertex2f(px, py)
            glEnd()

        glDisable(GL_SCISSOR_TEST)

    draw_outline(plot.x, plot.y, plot.w, plot.h, THEME["border"], 1.0)


def draw_button(rect, label, accent, active=False, pressed=False):
    mouse = get_mouse_pos_bl(DISPLAY_SIZE)
    hovered = rect.collidepoint(mouse)

    if pressed:
        fill = rgba(12, 24, 38, 0.98)
    elif active:
        fill = rgba(28, 72, 44, 0.98)
    elif hovered:
        fill = rgba(22, 42, 66, 0.98)
    else:
        fill = rgba(13, 22, 36, 0.96)

    draw_gradient_rect(rect.x, rect.y, rect.w, rect.h, fill, rgba(30, 48, 74, fill[3]))
    draw_rect(rect.x, rect.y + rect.h - 4, rect.w, 4, accent)
    draw_rect(rect.x, rect.y, 3, rect.h, accent)
    draw_outline(rect.x, rect.y, rect.w, rect.h, THEME["border"], 1.0)
    draw_corner_marks(rect, accent, 10, 1.2)
    draw_text(rect.x + rect.w / 2.0, rect.y + 14, label, "small_bold", THEME["text"], "center")


def draw_footer(rect, buttons, now):
    link_label, link_color, _ = get_link_status(now)
    draw_panel_background(rect, THEME["danger"], 0.92)
    text_right = buttons["clear"].x - 18
    draw_text(rect.x + 18, rect.y + rect.h - 28, "COMMAND DECK", "title", THEME["text"])
    draw_text(
        rect.x + 18,
        rect.y + 16,
        fit_text(
            "HOTKEYS  C ZERO YAW   SPACE HOLD FEED   X CLEAR TRACK   ESC EXIT",
            "small",
            max(120, text_right - rect.x - 240),
        ),
        "small",
        THEME["muted"],
    )
    draw_text(
        text_right,
        rect.y + 16,
        f"LINK {COM_PORT} / {BAUD} BAUD / {link_label}",
        "small_bold",
        link_color,
        "right",
    )

    draw_button(
        buttons["clear"],
        "CLEAR TRACK",
        THEME["accent"],
        pressed=state.mouse_down and buttons["clear"].collidepoint(get_mouse_pos_bl(DISPLAY_SIZE)),
    )
    draw_button(
        buttons["zero"],
        "ZERO YAW",
        THEME["warning"],
        pressed=state.mouse_down and buttons["zero"].collidepoint(get_mouse_pos_bl(DISPLAY_SIZE)),
    )
    draw_button(
        buttons["pause"],
        "RESUME" if state.paused else "PAUSE",
        link_color,
        active=state.paused,
        pressed=state.mouse_down and buttons["pause"].collidepoint(get_mouse_pos_bl(DISPLAY_SIZE)),
    )
    draw_button(
        buttons["exit"],
        "EXIT",
        THEME["danger"],
        pressed=state.mouse_down and buttons["exit"].collidepoint(get_mouse_pos_bl(DISPLAY_SIZE)),
    )


def handle_button_click(layout):
    mouse = get_mouse_pos_bl(DISPLAY_SIZE)
    buttons = layout["buttons"]

    if buttons["clear"].collidepoint(mouse):
        clear_history()
        return

    if buttons["zero"].collidepoint(mouse):
        send_zero_yaw()
        return

    if buttons["pause"].collidepoint(mouse):
        toggle_pause()
        return

    if buttons["exit"].collidepoint(mouse):
        pygame.quit()
        raise SystemExit


def handle_events(layout):
    for event in pygame.event.get():
        if event.type == QUIT:
            return False

        if event.type == KEYDOWN:
            if event.key == K_ESCAPE:
                return False
            if event.key == K_SPACE:
                toggle_pause()
            elif event.key == K_c:
                send_zero_yaw()
            elif event.key == K_x:
                clear_history()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            state.mouse_down = True
            handle_button_click(layout)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            state.mouse_down = False

    return True


pygame.init()
pygame.font.init()

FONTS = {
    "hero": make_font("Bahnschrift SemiCondensed", 27, True),
    "title": make_font("Bahnschrift", 22, True),
    "metric": make_font("Bahnschrift SemiCondensed", 25, True),
    "body": make_font("Segoe UI Semibold", 18),
    "small": make_font("Segoe UI Semibold", 16),
    "small_bold": make_font("Segoe UI Semibold", 16, True),
    "tiny": make_font("Consolas", 13),
}

pygame.display.set_caption("UAV Attitude Dashboard")
pygame.display.set_mode(DISPLAY_SIZE, DOUBLEBUF | OPENGL)
glClearColor(*THEME["bg_bottom"])
glEnable(GL_BLEND)
glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
glEnable(GL_DEPTH_TEST)
glEnable(GL_LINE_SMOOTH)
glHint(GL_LINE_SMOOTH_HINT, GL_NICEST)

clock = pygame.time.Clock()
running = True

while running:
    layout = build_layout(DISPLAY_SIZE)
    running = handle_events(layout)
    update_serial_data()

    now = time.perf_counter()
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

    set_2d_projection(DISPLAY_SIZE)
    glDisable(GL_DEPTH_TEST)
    draw_background(DISPLAY_SIZE, now)
    draw_panel_background(layout["viewport"], THEME["accent"], 0.95)

    glEnable(GL_DEPTH_TEST)
    draw_3d_viewport(layout["viewport"])

    set_2d_projection(DISPLAY_SIZE)
    glDisable(GL_DEPTH_TEST)
    draw_header(layout["header"], now)
    draw_telemetry_panel(layout["telemetry"], now)
    draw_graph_panel(layout["graph"])
    draw_footer(layout["footer"], layout["buttons"], now)
    draw_viewport_overlay(layout["viewport"], now)

    pygame.display.flip()
    clock.tick(TARGET_FPS)
    state.frame_rate = clock.get_fps()

pygame.quit()
