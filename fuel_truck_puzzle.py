"""
Fuel Truck Approach Puzzle
==========================
A standalone Tkinter puzzle game.  Navigate the fuel‑service truck from the
fuel depot to the aircraft fuel port across an airport apron grid without
hitting obstacle barriers (parked equipment, service pits, or the aircraft
body itself).

Controls
--------
  Arrow keys / WASD  – move the truck one cell at a time
  Reset Puzzle       – restore the default layout
  Undo Step          – step back one move
  Check Route        – validate that the truck has reached the fuel port

Dependencies: Python standard library only (tkinter, math, collections)
"""

import tkinter as tk
from tkinter import messagebox
from collections import deque
import math

# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------

CELL   = 64          # default pixels per grid cell (recalculated on resize)
COLS   = 14
ROWS   = 11
PAD    = 8           # canvas border padding (cells)

CANVAS_W = COLS * CELL
CANVAS_H = ROWS * CELL

# Cell-type identifiers
EMPTY    = "empty"
TAXILANE = "taxi"
OBSTACLE = "obstacle"
PIT      = "pit"
AIRCRAFT = "aircraft"
DEPOT    = "depot"
FUELPORT = "fuelport"

# Colours
COLOUR = {
    EMPTY:    "#D8E4F0",
    TAXILANE: "#F5F0DC",
    OBSTACLE: "#7A6652",
    PIT:      "#4A3F35",
    AIRCRAFT: "#B0C4DE",
    DEPOT:    "#5B8A3C",
    FUELPORT: "#E8A020",
}

TRUCK_COLOUR   = "#CC2200"
TRUCK_OUTLINE  = "#800000"
TRAIL_COLOUR   = "#FF8080"
GRID_LINE      = "#A8B8C8"
TEXT_COLOUR    = "#FFFFFF"

# ---------------------------------------------------------------------------
# Default grid definition
# ---------------------------------------------------------------------------
#   Legend used in GRID_TEMPLATE:
#   '.' = taxilane,  '#' = obstacle,  'P' = service pit,
#   'A' = aircraft,  'D' = depot,     'F' = fuel port (on aircraft),
#   ' ' = empty apron concrete

GRID_TEMPLATE = [
    # 0         1         (column index, each char = 1 cell)
    # 0123456789012 3
    "  .  .  .  .  ",   # row 0
    "  .  .  .  .  ",   # row 1
    "  .##.  .  .  ",   # row 2
    "D ..P.  .AAAF.",   # row 3
    "  .##. #.AAAA.",   # row 4
    "  .  . #.AAAA.",   # row 5
    "  .  .  .AAAA.",   # row 6
    "  .##.  .  .  ",   # row 7
    "  .##.PP.  .  ",   # row 8
    "  .  .  .  .  ",   # row 9
    "  .  .  .  .  ",   # row 10
]

# Truck starting position (col, row)
TRUCK_START = (0, 3)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_grid(template):
    """Convert the ASCII template to a 2‑D list of cell types."""
    grid = []
    for r, row_str in enumerate(template):
        row = []
        for c, ch in enumerate(row_str[:COLS]):
            if   ch == '.': cell = TAXILANE
            elif ch == '#': cell = OBSTACLE
            elif ch == 'P': cell = PIT
            elif ch == 'A': cell = AIRCRAFT
            elif ch == 'D': cell = DEPOT
            elif ch == 'F': cell = FUELPORT
            else:           cell = EMPTY
            row.append(cell)
        # Pad short rows
        while len(row) < COLS:
            row.append(EMPTY)
        grid.append(row)
    return grid


def _cell_rect(col, row, cell=None):
    """Return (x0, y0, x1, y1) pixel bounding box for a grid cell."""
    c = cell if cell is not None else CELL
    x0 = col * c
    y0 = row * c
    return x0, y0, x0 + c, y0 + c


def _cell_center(col, row, cell=None):
    c = cell if cell is not None else CELL
    return col * c + c // 2, row * c + c // 2


# ---------------------------------------------------------------------------
# BFS shortest-path finder (used by Check Route highlight)
# ---------------------------------------------------------------------------

def bfs_shortest_path(grid, start, goal):
    """
    Return the shortest path (list of (col,row) tuples) from *start* to *goal*
    avoiding OBSTACLE, PIT, and AIRCRAFT cells (except the goal itself).
    Returns None when no path exists.
    """
    passable = {EMPTY, TAXILANE, DEPOT, FUELPORT}

    def neighbours(col, row):
        for dc, dr in ((0,-1),(0,1),(-1,0),(1,0)):
            nc, nr = col+dc, row+dr
            if 0 <= nc < COLS and 0 <= nr < ROWS:
                ct = grid[nr][nc]
                if ct in passable or (nc, nr) == goal:
                    yield nc, nr

    queue   = deque([(start, [start])])
    visited = {start}
    while queue:
        (col, row), path = queue.popleft()
        if (col, row) == goal:
            return path
        for nc, nr in neighbours(col, row):
            if (nc, nr) not in visited:
                visited.add((nc, nr))
                queue.append(((nc, nr), path + [(nc, nr)]))
    return None


# ---------------------------------------------------------------------------
# Core application class
# ---------------------------------------------------------------------------

class FuelTruckPuzzle:
    """Main application window and game logic."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("✈  Fuel Truck Approach Puzzle")
        self.root.resizable(True, True)

        # Dynamic cell size (recalculated on canvas resize)
        self._cell = CELL

        # Game state
        self._base_grid: list[list[str]] = _parse_grid(GRID_TEMPLATE)
        self.grid:        list[list[str]] = []
        self.truck_pos:   tuple[int, int] = TRUCK_START
        self.history:     list[tuple[int, int]] = []   # undo stack
        self.trail:       list[tuple[int, int]] = []   # visited cells
        self.solved       = False

        self._find_special_cells()
        self._build_ui()
        self.reset_puzzle()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        """Create all widgets using root grid so the canvas row expands."""
        # Root grid: row 0 = top bar, row 1 = canvas (weight 1), row 2 = legend, row 3 = buttons
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        # ── Top status bar ──────────────────────────────────────────
        top = tk.Frame(self.root, bg="#1C2A3A", pady=6)
        top.grid(row=0, column=0, sticky="ew")

        tk.Label(
            top, text="✈  FUEL TRUCK APPROACH PUZZLE",
            font=("Helvetica", 14, "bold"),
            fg="#F0C040", bg="#1C2A3A"
        ).pack(side=tk.LEFT, padx=12)

        self._status_var = tk.StringVar(value="Navigate the truck to the aircraft fuel port.")
        tk.Label(
            top, textvariable=self._status_var,
            font=("Helvetica", 10), fg="#A8C8E8", bg="#1C2A3A"
        ).pack(side=tk.RIGHT, padx=12)

        # ── Canvas ──────────────────────────────────────────────────
        self.canvas = tk.Canvas(
            self.root,
            bg="#0A1520", highlightthickness=0
        )
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # ── Legend ──────────────────────────────────────────────────
        legend_frame = tk.Frame(self.root, bg="#1C2A3A", pady=4)
        legend_frame.grid(row=2, column=0, sticky="ew")

        legend_items = [
            (COLOUR[DEPOT],    "Fuel Depot"),
            (COLOUR[FUELPORT], "Fuel Port"),
            (COLOUR[TAXILANE], "Taxi Lane"),
            (COLOUR[OBSTACLE], "Obstacle"),
            (COLOUR[PIT],      "Service Pit"),
            (COLOUR[AIRCRAFT], "Aircraft"),
            (TRUCK_COLOUR,     "Fuel Truck"),
        ]
        for colour, label in legend_items:
            dot = tk.Canvas(legend_frame, width=14, height=14,
                            bg="#1C2A3A", highlightthickness=0)
            dot.pack(side=tk.LEFT, padx=(8, 2))
            dot.create_rectangle(1, 1, 13, 13, fill=colour, outline="")
            tk.Label(legend_frame, text=label,
                     font=("Helvetica", 8), fg="#C0D0E0",
                     bg="#1C2A3A").pack(side=tk.LEFT, padx=(0, 8))

        # ── Control buttons ─────────────────────────────────────────
        btn_frame = tk.Frame(self.root, bg="#1C2A3A", pady=8)
        btn_frame.grid(row=3, column=0, sticky="ew")

        btn_cfg = dict(font=("Helvetica", 10, "bold"), relief=tk.FLAT,
                       cursor="hand2", padx=14, pady=6)

        self._btn_reset = tk.Button(
            btn_frame, text="↺  Reset Puzzle",
            bg="#3A5A8A", fg="white",
            activebackground="#4A6A9A",
            command=self.reset_puzzle, **btn_cfg
        )
        self._btn_reset.pack(side=tk.LEFT, padx=10)

        self._btn_undo = tk.Button(
            btn_frame, text="⟵  Undo Step",
            bg="#5A6A3A", fg="white",
            activebackground="#6A7A4A",
            command=self.undo_step, **btn_cfg
        )
        self._btn_undo.pack(side=tk.LEFT, padx=10)

        self._btn_check = tk.Button(
            btn_frame, text="✔  Check Route",
            bg="#6A3A2A", fg="white",
            activebackground="#7A4A3A",
            command=self.check_route, **btn_cfg
        )
        self._btn_check.pack(side=tk.LEFT, padx=10)

        # Move-counter label
        self._moves_var = tk.StringVar(value="Moves: 0")
        tk.Label(
            btn_frame, textvariable=self._moves_var,
            font=("Helvetica", 10), fg="#A8C8E8", bg="#1C2A3A"
        ).pack(side=tk.RIGHT, padx=14)

        # ── On-screen D-pad (mouse-clickable arrow buttons) ──────────
        dpad_frame = tk.Frame(btn_frame, bg="#1C2A3A")
        dpad_frame.pack(side=tk.RIGHT, padx=18)

        dpad_cfg = dict(font=("Helvetica", 11, "bold"), relief=tk.FLAT,
                        bg="#2A3A4A", fg="white", activebackground="#3A4A5A",
                        width=2, cursor="hand2")

        tk.Button(dpad_frame, text="▲", **dpad_cfg,
                  command=lambda: self._move_truck(0, -1)).grid(row=0, column=1, padx=1, pady=1)
        tk.Button(dpad_frame, text="◀", **dpad_cfg,
                  command=lambda: self._move_truck(-1, 0)).grid(row=1, column=0, padx=1, pady=1)
        tk.Button(dpad_frame, text="●", relief=tk.FLAT,
                  bg="#1C2A3A", fg="#1C2A3A", width=2).grid(row=1, column=1)
        tk.Button(dpad_frame, text="▶", **dpad_cfg,
                  command=lambda: self._move_truck(1, 0)).grid(row=1, column=2, padx=1, pady=1)
        tk.Button(dpad_frame, text="▼", **dpad_cfg,
                  command=lambda: self._move_truck(0, 1)).grid(row=2, column=1, padx=1, pady=1)

        # ── Keyboard bindings ────────────────────────────────────────
        # Arrow keys use <> notation; letter keys must NOT use <> brackets
        for key in ("<Up>", "<Down>", "<Left>", "<Right>"):
            self.root.bind(key, self._on_key)
        for key in ("w", "s", "a", "d", "W", "S", "A", "D"):
            self.root.bind(key, self._on_key)

        # Re-claim focus on root after any button/dpad click so keys keep working
        btn_frame.bind_all("<ButtonRelease-1>", lambda e: self.root.after_idle(self.root.focus_set))

        # Debounce handle for resize events
        self._resize_id = None

        # Give root focus so key bindings fire immediately
        self.root.focus_set()

    # ------------------------------------------------------------------
    # Special-cell discovery
    # ------------------------------------------------------------------

    def _find_special_cells(self):
        """Locate the depot and fuel port from the base grid."""
        self.depot_pos    = None
        self.fuelport_pos = None
        for r, row in enumerate(self._base_grid):
            for c, cell in enumerate(row):
                if cell == DEPOT:    self.depot_pos    = (c, r)
                if cell == FUELPORT: self.fuelport_pos = (c, r)

    # ------------------------------------------------------------------
    # State management
    # ------------------------------------------------------------------

    def reset_puzzle(self):
        """Restore grid to default state and place truck at depot."""
        import copy
        self.grid      = copy.deepcopy(self._base_grid)
        self.truck_pos = TRUCK_START
        self.history   = []
        self.trail     = [TRUCK_START]
        self.solved    = False
        self._status_var.set("Navigate the truck to the aircraft fuel port.")
        self._moves_var.set("Moves: 0")
        self._redraw()
        self.root.focus_set()

    def undo_step(self):
        """Revert the last move."""
        if not self.history:
            self._status_var.set("Nothing to undo.")
            return
        self.truck_pos = self.history.pop()
        if self.trail:
            self.trail.pop()
        self.solved = False
        self._moves_var.set(f"Moves: {len(self.history)}")
        self._status_var.set("Step undone.")
        self._redraw()

    def check_route(self):
        """
        Verify the truck has reached the fuel port.
        If not yet there, show the shortest possible path as a hint overlay.
        """
        if self.truck_pos == self.fuelport_pos:
            self.solved = True
            self._status_var.set("🎉  Fuel port reached!  Puzzle solved!")
            self._redraw()
            messagebox.showinfo(
                "Puzzle Complete!",
                f"Well done!  You reached the fuel port in {len(self.history)} move(s).",
                parent=self.root
            )
            return

        # Show hint path
        path = bfs_shortest_path(self.grid, self.truck_pos, self.fuelport_pos)
        if path is None:
            self._status_var.set("⚠  No valid route to the fuel port from here!")
            messagebox.showwarning(
                "No Route",
                "There is no clear path from the truck's current position to "
                "the fuel port.\nTry Undo or Reset to try a different approach.",
                parent=self.root
            )
        else:
            self._status_var.set(
                f"Hint: {len(path)-1} more step(s) needed.  Optimal path highlighted."
            )
            self._redraw(hint_path=path)

    # ------------------------------------------------------------------
    # Movement
    # ------------------------------------------------------------------

    DIRECTION_MAP = {
        "Up":    ( 0, -1),
        "Down":  ( 0,  1),
        "Left":  (-1,  0),
        "Right": ( 1,  0),
        "w": ( 0, -1), "W": ( 0, -1),
        "s": ( 0,  1), "S": ( 0,  1),
        "a": (-1,  0), "A": (-1,  0),
        "d": ( 1,  0), "D": ( 1,  0),
    }

    PASSABLE_CELLS = {EMPTY, TAXILANE, DEPOT, FUELPORT}

    def _on_key(self, event):
        if self.solved:
            return
        key = event.keysym
        delta = self.DIRECTION_MAP.get(key)
        if delta is None:
            return
        self._move_truck(*delta)

    def _move_truck(self, dc, dr):
        col, row = self.truck_pos
        nc, nr   = col + dc, row + dr

        # Boundary check
        if not (0 <= nc < COLS and 0 <= nr < ROWS):
            self._status_var.set("⛔  Cannot move outside the apron!")
            return

        cell_type = self.grid[nr][nc]
        if cell_type not in self.PASSABLE_CELLS:
            self._status_var.set(
                f"⛔  Blocked by {cell_type.replace('_',' ').title()}!"
            )
            return

        # Commit move
        self.history.append(self.truck_pos)
        self.truck_pos = (nc, nr)
        self.trail.append(self.truck_pos)
        self._moves_var.set(f"Moves: {len(self.history)}")

        if self.truck_pos == self.fuelport_pos:
            self._status_var.set(
                "🎉  Fuel port reached!  Press 'Check Route' to confirm."
            )
        else:
            self._status_var.set(
                f"Truck at ({nc}, {nr}).  Navigate to the fuel port."
            )
        self._redraw()

    # ------------------------------------------------------------------
    # Responsive resize
    # ------------------------------------------------------------------

    def _on_canvas_resize(self, event):
        """Debounced resize: recompute cell size then redraw."""
        if self._resize_id:
            self.root.after_cancel(self._resize_id)
        self._resize_id = self.root.after(30, self._apply_resize,
                                          event.width, event.height)

    def _apply_resize(self, w, h):
        self._resize_id = None
        # Fill the full canvas: use the LARGER cell size (width-driven),
        # then centre the grid so margins are equal on all sides.
        cell_by_w = max(16, w // COLS)
        cell_by_h = max(16, h // ROWS)
        self._cell  = max(cell_by_w, cell_by_h)
        # Offsets so the grid is centred in the canvas
        self._ox = max(0, (w - self._cell * COLS) // 2)
        self._oy = max(0, (h - self._cell * ROWS) // 2)
        self._redraw()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _redraw(self, hint_path=None):
        self.canvas.delete("all")
        cell = self._cell
        ox   = getattr(self, "_ox", 0)
        oy   = getattr(self, "_oy", 0)
        cw   = self.canvas.winfo_width()
        ch   = self.canvas.winfo_height()
        # Full canvas background
        self.canvas.create_rectangle(0, 0, cw, ch, fill="#0A1520", outline="")
        self._draw_cells(cell, ox, oy)
        self._draw_grid_lines(cell, ox, oy)
        if hint_path and len(hint_path) > 1:
            self._draw_hint(hint_path, cell, ox, oy)
        self._draw_trail(cell, ox, oy)
        self._draw_truck(cell, ox, oy)
        self._draw_labels(cell, ox, oy)

    def _draw_cells(self, cell, ox, oy):
        for r in range(ROWS):
            for c in range(COLS):
                x0 = ox + c * cell
                y0 = oy + r * cell
                x1, y1 = x0 + cell, y0 + cell
                ct = self.grid[r][c]
                fill = COLOUR.get(ct, COLOUR[EMPTY])
                self.canvas.create_rectangle(x0, y0, x1, y1,
                                             fill=fill, outline="")

    def _draw_grid_lines(self, cell, ox, oy):
        gw = COLS * cell
        gh = ROWS * cell
        for c in range(COLS + 1):
            x = ox + c * cell
            self.canvas.create_line(x, oy, x, oy + gh, fill=GRID_LINE, width=1)
        for r in range(ROWS + 1):
            y = oy + r * cell
            self.canvas.create_line(ox, y, ox + gw, y, fill=GRID_LINE, width=1)

    def _draw_trail(self, cell, ox, oy):
        """Render the breadcrumb trail the truck has left behind."""
        for col, row in self.trail[:-1]:   # skip current position
            x0 = ox + col * cell
            y0 = oy + row * cell
            margin = cell // 4
            self.canvas.create_oval(
                x0 + margin, y0 + margin,
                x0 + cell - margin, y0 + cell - margin,
                fill=TRAIL_COLOUR, outline="", stipple="gray50"
            )

    def _draw_hint(self, path, cell, ox, oy):
        """Overlay the BFS hint path with translucent cyan arrows."""
        for i in range(len(path) - 1):
            c0, r0 = path[i]
            c1, r1 = path[i + 1]
            if (c0, r0) == self.truck_pos:
                continue
            x0 = ox + c0 * cell + cell // 2
            y0 = oy + r0 * cell + cell // 2
            x1 = ox + c1 * cell + cell // 2
            y1 = oy + r1 * cell + cell // 2
            self.canvas.create_line(
                x0, y0, x1, y1,
                fill="#00CCFF", width=3, arrow=tk.LAST,
                arrowshape=(10, 12, 4), dash=(6, 3)
            )

    def _draw_truck(self, cell, ox, oy):
        """Draw the fuel truck as a styled rectangle with a cab nub."""
        col, row = self.truck_pos
        x0 = ox + col * cell
        y0 = oy + row * cell
        x1, y1 = x0 + cell, y0 + cell
        m = max(4, cell // 10)

        # Truck body
        self.canvas.create_rectangle(
            x0 + m, y0 + m, x1 - m, y1 - m,
            fill=TRUCK_COLOUR, outline=TRUCK_OUTLINE, width=2
        )
        # Cab highlight (top-left quarter)
        cx = (x0 + x1) // 2
        cy = (y0 + y1) // 2
        self.canvas.create_rectangle(
            x0 + m, y0 + m, cx - 2, cy - 2,
            fill="#FF6644", outline=""
        )
        # Fuel tank circle
        self.canvas.create_oval(
            cx + 4, cy + 4, x1 - m - 2, y1 - m - 2,
            fill="#AA1100", outline=TRUCK_OUTLINE, width=1
        )
        # 'T' label
        self.canvas.create_text(
            (x0 + x1) // 2, (y0 + y1) // 2,
            text="T", fill="white",
            font=("Helvetica", max(9, int(cell * 0.28)), "bold")
        )

    def _draw_labels(self, cell, ox, oy):
        """Draw short text labels on key cells."""
        labels = {
            DEPOT:    ("D", "#FFFFFF"),
            FUELPORT: ("F", "#1A1A00"),
        }
        for r in range(ROWS):
            for c in range(COLS):
                ct = self.grid[r][c]
                if ct in labels:
                    cx = ox + c * cell + cell // 2
                    cy = oy + r * cell + cell // 2
                    text, fg = labels[ct]
                    self.canvas.create_text(
                        cx, cy, text=text,
                        fill=fg,
                        font=("Helvetica", max(8, int(cell * 0.22)), "bold")
                    )

        # Aircraft silhouette label
        self._draw_aircraft_icon(cell, ox, oy)

    def _draw_aircraft_icon(self, cell, ox, oy):
        """Draw a minimal aircraft outline over the aircraft cells."""
        ac_cells = [
            (c, r)
            for r in range(ROWS)
            for c in range(COLS)
            if self.grid[r][c] == AIRCRAFT
        ]
        if not ac_cells:
            return
        min_c = min(c for c, _ in ac_cells)
        max_c = max(c for c, _ in ac_cells)
        min_r = min(r for _, r in ac_cells)
        max_r = max(r for _, r in ac_cells)

        cx = ox + (min_c * cell + (max_c + 1) * cell) // 2
        cy = oy + (min_r * cell + (max_r + 1) * cell) // 2

        span = max(max_c - min_c + 1, max_r - min_r + 1)
        font_size = max(12, int(cell * span * 0.25))
        self.canvas.create_text(
            cx, cy, text="✈",
            fill="#2A4A7A",
            font=("Helvetica", font_size, "bold"),
            anchor=tk.CENTER
        )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    root = tk.Tk()

    # High-DPI awareness on Windows
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root.configure(bg="#1C2A3A")

    # Build UI before maximising so widgets are laid out first
    app = FuelTruckPuzzle(root)

    # Start maximised; window is still resizable to any size
    root.state("zoomed")

    root.mainloop()


if __name__ == "__main__":
    main()
