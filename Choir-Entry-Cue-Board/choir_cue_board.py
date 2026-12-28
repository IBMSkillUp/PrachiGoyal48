"""
Choir Entry Cue Board
=====================
A standalone Tkinter desktop application for managing choir vocal entry cues
on a 32-measure horizontal timeline.

No external dependencies — pure Python standard library.
"""

import tkinter as tk
from tkinter import ttk, font as tkfont
import time

# ── Constants ──────────────────────────────────────────────────────────────────

TOTAL_MEASURES = 32
MEASURE_WIDTH  = 54        # px per measure cell
LANE_HEIGHT    = 52        # px per voice lane row
HEADER_HEIGHT  = 34        # measure-number header row height
PADDING        = 6         # cell inner padding

VOICES = [
    {"name": "Soprano",        "color": "#e06c75", "text": "#fff"},
    {"name": "Alto",           "color": "#e5a86b", "text": "#fff"},
    {"name": "Tenor",          "color": "#61afef", "text": "#fff"},
    {"name": "Bass",           "color": "#56b6c2", "text": "#fff"},
    {"name": "Children's Choir","color": "#c678dd","text": "#fff"},
]

BG_DARK      = "#282c34"
BG_PANEL     = "#21252b"
BG_CELL      = "#2c313a"
BG_CELL_ALT  = "#30353f"
BORDER_COLOR = "#3e4451"
TEXT_COLOR   = "#abb2bf"
ACCENT_COLOR = "#98c379"
CURSOR_COLOR = "#e5c07b"
HEADER_COLOR = "#3e4451"

LABEL_FONT  = ("Segoe UI", 10, "bold")
SMALL_FONT  = ("Segoe UI", 9)
HEADER_FONT = ("Segoe UI", 8, "bold")

LEFT_PANEL_W = 180   # px — fixed width of the voice-label column


# ── Main Application ───────────────────────────────────────────────────────────

class ChoirCueBoard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Choir Entry Cue Board")
        self.configure(bg=BG_DARK)

        # Maximise on startup (cross-platform fallback)
        try:
            self.state("zoomed")          # Windows / some Linux WMs
        except Exception:
            self.attributes("-fullscreen", True)

        # ── Application state ──────────────────────────────────────────────
        # cues[voice_index][measure_index] = True/False
        self.cues: list[list[bool]] = [
            [False] * TOTAL_MEASURES for _ in VOICES
        ]

        self.playing      = False
        self.cursor_pos   = 0.0          # float measure position (0-based)
        self._last_tick   = 0.0          # time.monotonic of last animation frame
        self._after_id    = None

        self.selected_voice   = tk.IntVar(value=0)
        self.selected_measure = tk.IntVar(value=1)   # 1-based display
        self.bpm              = tk.IntVar(value=80)

        self._build_ui()
        self.bind("<Configure>", self._on_resize)

    # ── UI construction ────────────────────────────────────────────────────────

    def _build_ui(self):
        """Build the three-zone layout: top bar / center workspace / bottom bar."""

        # ── Top bar ────────────────────────────────────────────────────────
        self._build_topbar()

        # ── Center: left panel + canvas ────────────────────────────────────
        center = tk.Frame(self, bg=BG_DARK)
        center.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)

        self._build_left_panel(center)
        self._build_timeline_area(center)

        # ── Bottom control bar ─────────────────────────────────────────────
        self._build_control_bar()

    # ── Top bar ────────────────────────────────────────────────────────────────

    def _build_topbar(self):
        bar = tk.Frame(self, bg=BG_PANEL, height=44)
        bar.pack(fill=tk.X, side=tk.TOP)
        bar.pack_propagate(False)

        tk.Label(
            bar,
            text="🎼  Choir Entry Cue Board",
            bg=BG_PANEL, fg=ACCENT_COLOR,
            font=("Segoe UI", 14, "bold"),
            padx=16,
        ).pack(side=tk.LEFT, pady=4)

        # Measure count badge
        self._measure_badge = tk.Label(
            bar,
            text=f"{TOTAL_MEASURES} Measures",
            bg=BG_PANEL, fg=TEXT_COLOR,
            font=SMALL_FONT,
            padx=8,
        )
        self._measure_badge.pack(side=tk.RIGHT, pady=4, padx=12)

    # ── Left panel ─────────────────────────────────────────────────────────────

    def _build_left_panel(self, parent):
        frame = tk.Frame(parent, bg=BG_PANEL, width=LEFT_PANEL_W)
        frame.pack(side=tk.LEFT, fill=tk.Y)
        frame.pack_propagate(False)

        # Blank spacer to align with measure-header row
        tk.Frame(frame, bg=BG_PANEL, height=HEADER_HEIGHT).pack(fill=tk.X)

        # Separator
        tk.Frame(frame, bg=BORDER_COLOR, height=1).pack(fill=tk.X)

        # One row per voice
        for i, v in enumerate(VOICES):
            self._build_voice_row(frame, i, v)

        # Filler at bottom
        tk.Frame(frame, bg=BG_PANEL).pack(fill=tk.BOTH, expand=True)

    def _build_voice_row(self, parent, idx, voice):
        row = tk.Frame(parent, bg=BG_PANEL, height=LANE_HEIGHT)
        row.pack(fill=tk.X)
        row.pack_propagate(False)

        # Color swatch
        swatch = tk.Frame(row, bg=voice["color"], width=6)
        swatch.pack(side=tk.LEFT, fill=tk.Y)

        # Radio button selects this voice as the active lane for cueing
        rb = tk.Radiobutton(
            row,
            text=voice["name"],
            variable=self.selected_voice,
            value=idx,
            bg=BG_PANEL,
            fg=voice["color"],
            selectcolor=BG_DARK,
            activebackground=BG_PANEL,
            activeforeground=voice["color"],
            font=LABEL_FONT,
            indicatoron=True,
            anchor="w",
            padx=8,
        )
        rb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Bottom separator
        tk.Frame(parent, bg=BORDER_COLOR, height=1).pack(fill=tk.X)

    # ── Timeline canvas area ───────────────────────────────────────────────────

    def _build_timeline_area(self, parent):
        wrapper = tk.Frame(parent, bg=BG_DARK)
        wrapper.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Horizontal scrollbar
        h_scroll = tk.Scrollbar(wrapper, orient=tk.HORIZONTAL, bg=BG_PANEL,
                                 troughcolor=BG_DARK, activebackground=ACCENT_COLOR)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)

        # Canvas
        self.canvas = tk.Canvas(
            wrapper,
            bg=BG_DARK,
            highlightthickness=0,
            xscrollcommand=h_scroll.set,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        h_scroll.config(command=self.canvas.xview)

        canvas_width = LEFT_PANEL_W + TOTAL_MEASURES * MEASURE_WIDTH + 20
        canvas_height = HEADER_HEIGHT + len(VOICES) * (LANE_HEIGHT + 1) + 20

        self.canvas.config(
            scrollregion=(0, 0, canvas_width, canvas_height)
        )

        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self._draw_timeline()

    # ── Draw ───────────────────────────────────────────────────────────────────

    def _draw_timeline(self):
        self.canvas.delete("all")
        canvas_h = HEADER_HEIGHT + len(VOICES) * (LANE_HEIGHT + 1) + 40

        # ── Measure-number header ──────────────────────────────────────────
        for m in range(TOTAL_MEASURES):
            x0 = m * MEASURE_WIDTH
            x1 = x0 + MEASURE_WIDTH
            shade = HEADER_COLOR if m % 4 == 0 else BG_PANEL
            self.canvas.create_rectangle(
                x0, 0, x1, HEADER_HEIGHT,
                fill=shade, outline=BORDER_COLOR,
                tags="header",
            )
            self.canvas.create_text(
                x0 + MEASURE_WIDTH // 2, HEADER_HEIGHT // 2,
                text=str(m + 1),
                fill=TEXT_COLOR if m % 4 != 0 else ACCENT_COLOR,
                font=HEADER_FONT,
                tags="header",
            )

        # ── Lane rows ─────────────────────────────────────────────────────
        for lane_i, voice in enumerate(VOICES):
            y_top = HEADER_HEIGHT + lane_i * (LANE_HEIGHT + 1)
            y_bot = y_top + LANE_HEIGHT

            for m in range(TOTAL_MEASURES):
                x0 = m * MEASURE_WIDTH
                x1 = x0 + MEASURE_WIDTH
                cell_bg = BG_CELL if m % 4 < 2 else BG_CELL_ALT

                # Cell background
                self.canvas.create_rectangle(
                    x0, y_top, x1, y_bot,
                    fill=cell_bg,
                    outline=BORDER_COLOR,
                    tags=(f"cell_{lane_i}_{m}",),
                )

                # Beat tick mark (every 4 measures => bar line)
                if m % 4 == 0 and m != 0:
                    self.canvas.create_line(
                        x0, y_top, x0, y_bot,
                        fill=BORDER_COLOR, width=2,
                    )

                # Cue block
                if self.cues[lane_i][m]:
                    self._draw_cue_block(lane_i, m, y_top, voice)

            # Lane separator
            self.canvas.create_line(
                0, y_bot + 1,
                TOTAL_MEASURES * MEASURE_WIDTH, y_bot + 1,
                fill=BORDER_COLOR, width=1,
            )

        # ── Playback cursor ────────────────────────────────────────────────
        self._draw_cursor()

    def _draw_cue_block(self, lane_i, measure, y_top, voice):
        """Draw a filled cue block in a cell."""
        x0 = measure * MEASURE_WIDTH + PADDING
        x1 = (measure + 1) * MEASURE_WIDTH - PADDING
        y0 = y_top + PADDING
        y1 = y_top + LANE_HEIGHT - PADDING

        # Rounded-rect approximation via rectangle + arcs
        r = 4
        self.canvas.create_rectangle(
            x0, y0, x1, y1,
            fill=voice["color"],
            outline=voice["color"],
            tags=(f"cue_{lane_i}_{measure}",),
        )
        # Short label
        self.canvas.create_text(
            (x0 + x1) // 2, (y0 + y1) // 2,
            text=voice["name"][0],   # first letter
            fill=voice["text"],
            font=("Segoe UI", 9, "bold"),
            tags=(f"cue_{lane_i}_{measure}",),
        )

    def _draw_cursor(self):
        """Draw the playback cursor line."""
        self.canvas.delete("cursor")
        x = self.cursor_pos * MEASURE_WIDTH
        total_h = HEADER_HEIGHT + len(VOICES) * (LANE_HEIGHT + 1) + 20
        self.canvas.create_line(
            x, 0, x, total_h,
            fill=CURSOR_COLOR, width=2,
            tags="cursor",
        )
        # Triangle head
        self.canvas.create_polygon(
            x - 6, 0,
            x + 6, 0,
            x,     10,
            fill=CURSOR_COLOR, outline="",
            tags="cursor",
        )

    # ── Control bar ────────────────────────────────────────────────────────────

    def _build_control_bar(self):
        bar = tk.Frame(self, bg=BG_PANEL, height=70)
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        bar.pack_propagate(False)

        # Separator
        tk.Frame(bar, bg=BORDER_COLOR, height=1).pack(fill=tk.X)

        inner = tk.Frame(bar, bg=BG_PANEL)
        inner.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

        # ── Section: Voice selector (compact) ─────────────────────────────
        self._build_ctrl_section(inner, "VOICE", self._build_voice_selector).pack(
            side=tk.LEFT, padx=(0, 16)
        )

        # ── Section: Measure selector ──────────────────────────────────────
        self._build_ctrl_section(inner, "MEASURE", self._build_measure_selector).pack(
            side=tk.LEFT, padx=(0, 16)
        )

        # ── Section: Cue actions ───────────────────────────────────────────
        self._build_ctrl_section(inner, "CUE", self._build_cue_buttons).pack(
            side=tk.LEFT, padx=(0, 24)
        )

        # ── Section: Transport ────────────────────────────────────────────
        self._build_ctrl_section(inner, "TRANSPORT", self._build_transport).pack(
            side=tk.LEFT, padx=(0, 16)
        )

        # ── Section: BPM ──────────────────────────────────────────────────
        self._build_ctrl_section(inner, "BPM", self._build_bpm).pack(
            side=tk.LEFT, padx=(0, 16)
        )

        # ── Section: Reset ────────────────────────────────────────────────
        self._build_ctrl_section(inner, "", self._build_reset_button).pack(
            side=tk.RIGHT, padx=(0, 4)
        )

    def _build_ctrl_section(self, parent, label_text, builder_fn):
        """Wrap a control group with an optional top label."""
        frame = tk.Frame(parent, bg=BG_PANEL)
        if label_text:
            tk.Label(
                frame, text=label_text,
                bg=BG_PANEL, fg=TEXT_COLOR,
                font=("Segoe UI", 7, "bold"),
            ).pack(anchor="w")
        builder_fn(frame)
        return frame

    def _build_voice_selector(self, parent):
        f = tk.Frame(parent, bg=BG_PANEL)
        f.pack()
        for i, v in enumerate(VOICES):
            btn = tk.Radiobutton(
                f,
                text=v["name"][:3],
                variable=self.selected_voice,
                value=i,
                bg=BG_PANEL,
                fg=v["color"],
                selectcolor=BG_DARK,
                activebackground=BG_PANEL,
                activeforeground=v["color"],
                font=("Segoe UI", 8, "bold"),
                indicatoron=False,
                relief="flat",
                borderwidth=1,
                padx=4, pady=2,
            )
            btn.pack(side=tk.LEFT, padx=1)

    def _build_measure_selector(self, parent):
        f = tk.Frame(parent, bg=BG_PANEL)
        f.pack()
        tk.Label(f, text="M:", bg=BG_PANEL, fg=TEXT_COLOR, font=SMALL_FONT).pack(side=tk.LEFT)
        sb = tk.Spinbox(
            f,
            from_=1, to=TOTAL_MEASURES,
            textvariable=self.selected_measure,
            width=4,
            bg=BG_CELL, fg=ACCENT_COLOR,
            buttonbackground=BG_PANEL,
            highlightthickness=0,
            relief="flat",
            font=("Segoe UI", 11, "bold"),
        )
        sb.pack(side=tk.LEFT, padx=4)

    def _build_cue_buttons(self, parent):
        f = tk.Frame(parent, bg=BG_PANEL)
        f.pack()
        self._add_btn = tk.Button(
            f, text="＋ Add Cue",
            command=self._add_cue,
            bg=ACCENT_COLOR, fg=BG_DARK,
            activebackground="#7ec06a",
            font=("Segoe UI", 9, "bold"),
            relief="flat", padx=8, pady=3,
        )
        self._add_btn.pack(side=tk.LEFT, padx=2)

        self._clear_btn = tk.Button(
            f, text="✕ Remove",
            command=self._remove_cue,
            bg="#e06c75", fg="#fff",
            activebackground="#c0505a",
            font=("Segoe UI", 9, "bold"),
            relief="flat", padx=8, pady=3,
        )
        self._clear_btn.pack(side=tk.LEFT, padx=2)

    def _build_transport(self, parent):
        f = tk.Frame(parent, bg=BG_PANEL)
        f.pack()

        self._play_btn = tk.Button(
            f, text="▶  Play",
            command=self._toggle_play,
            bg="#61afef", fg=BG_DARK,
            activebackground="#4a90d9",
            font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, pady=3,
        )
        self._play_btn.pack(side=tk.LEFT, padx=2)

        tk.Button(
            f, text="◼  Stop",
            command=self._stop,
            bg=BG_CELL, fg=TEXT_COLOR,
            activebackground=HEADER_COLOR,
            font=("Segoe UI", 9, "bold"),
            relief="flat", padx=8, pady=3,
        ).pack(side=tk.LEFT, padx=2)

    def _build_bpm(self, parent):
        f = tk.Frame(parent, bg=BG_PANEL)
        f.pack()
        sb = tk.Spinbox(
            f,
            from_=20, to=300,
            textvariable=self.bpm,
            width=5,
            bg=BG_CELL, fg=CURSOR_COLOR,
            buttonbackground=BG_PANEL,
            highlightthickness=0,
            relief="flat",
            font=("Segoe UI", 11, "bold"),
        )
        sb.pack(side=tk.LEFT, padx=2)
        tk.Label(f, text="BPM", bg=BG_PANEL, fg=TEXT_COLOR, font=SMALL_FONT).pack(side=tk.LEFT)

    def _build_reset_button(self, parent):
        tk.Button(
            parent, text="⟳  Reset All",
            command=self._reset_all,
            bg="#e5a86b", fg=BG_DARK,
            activebackground="#c88a50",
            font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, pady=3,
        ).pack()

    # ── Interactions ───────────────────────────────────────────────────────────

    def _add_cue(self):
        lane    = self.selected_voice.get()
        measure = self.selected_measure.get() - 1   # 0-based
        if 0 <= measure < TOTAL_MEASURES:
            self.cues[lane][measure] = True
            self._draw_timeline()
            self._scroll_to_measure(measure)

    def _remove_cue(self):
        lane    = self.selected_voice.get()
        measure = self.selected_measure.get() - 1
        if 0 <= measure < TOTAL_MEASURES:
            self.cues[lane][measure] = False
            self._draw_timeline()

    def _on_canvas_click(self, event):
        """Toggle a cue by clicking directly on a cell or existing cue block."""
        # Convert canvas coords (account for scroll)
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)

        # Determine measure
        measure = int(cx // MEASURE_WIDTH)
        if measure < 0 or measure >= TOTAL_MEASURES:
            return

        # Determine lane
        rel_y = cy - HEADER_HEIGHT
        if rel_y < 0:
            return
        lane = int(rel_y // (LANE_HEIGHT + 1))
        if lane < 0 or lane >= len(VOICES):
            return

        # Toggle
        self.cues[lane][measure] = not self.cues[lane][measure]
        # Sync selectors
        self.selected_voice.set(lane)
        self.selected_measure.set(measure + 1)
        self._draw_timeline()

    def _scroll_to_measure(self, measure):
        """Scroll the canvas to keep the given measure visible."""
        x_frac = (measure * MEASURE_WIDTH) / (TOTAL_MEASURES * MEASURE_WIDTH + 20)
        self.canvas.xview_moveto(max(0.0, x_frac - 0.05))

    def _reset_all(self):
        self.cues = [[False] * TOTAL_MEASURES for _ in VOICES]
        self.cursor_pos = 0.0
        self._draw_timeline()
        if self.playing:
            self._stop()

    # ── Transport ──────────────────────────────────────────────────────────────

    def _toggle_play(self):
        if self.playing:
            self._pause()
        else:
            self._play()

    def _play(self):
        self.playing     = True
        self._last_tick  = time.monotonic()
        self._play_btn.config(text="⏸  Pause", bg="#c678dd")
        self._tick()

    def _pause(self):
        self.playing = False
        self._play_btn.config(text="▶  Play", bg="#61afef")
        if self._after_id:
            self.after_cancel(self._after_id)
            self._after_id = None

    def _stop(self):
        self._pause()
        self.cursor_pos = 0.0
        self._draw_timeline()

    def _tick(self):
        if not self.playing:
            return

        now     = time.monotonic()
        elapsed = now - self._last_tick
        self._last_tick = now

        # Advance cursor: measures per second = BPM / beats_per_measure (4/4)
        beats_per_measure = 4
        measures_per_sec  = self.bpm.get() / 60.0 / beats_per_measure
        self.cursor_pos  += elapsed * measures_per_sec

        if self.cursor_pos >= TOTAL_MEASURES:
            self.cursor_pos = 0.0     # loop

        # Scroll canvas to follow cursor
        self._scroll_to_measure(int(self.cursor_pos))

        # Only redraw cursor (fast path)
        self._draw_cursor()

        self._after_id = self.after(16, self._tick)   # ~60 fps

    # ── Resize ────────────────────────────────────────────────────────────────

    def _on_resize(self, event):
        # Only redraw if the canvas itself resized (avoids recursive floods)
        if event.widget is self:
            self.canvas.config(
                scrollregion=(
                    0, 0,
                    TOTAL_MEASURES * MEASURE_WIDTH + 20,
                    HEADER_HEIGHT + len(VOICES) * (LANE_HEIGHT + 1) + 40,
                )
            )


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    app = ChoirCueBoard()
    app.mainloop()


if __name__ == "__main__":
    main()
