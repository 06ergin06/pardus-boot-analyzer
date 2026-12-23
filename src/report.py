"""PDF boot report, drawn straight onto A4 pages with Cairo and Pango."""
import datetime

import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

from src import theme
from src.locale_mgr import tr
from src.service_db import get_description
from src.utils import parse_blame_time

PAGE_W, PAGE_H = 595, 842
MARGIN = 56
WIDTH = PAGE_W - 2 * MARGIN
BOTTOM = PAGE_H - 72
SLOWEST_COUNT = 10


def write_report(path, data):
    """Render once to count the pages, then write the file."""
    pages = _Report(None, data, 0).draw()
    _Report(path, data, pages).draw()


class _Report:
    def __init__(self, path, data, page_count):
        self.surface = cairo.PDFSurface(path, PAGE_W, PAGE_H)
        self.surface.set_metadata(cairo.PDF_METADATA_TITLE, tr("report_title"))
        self.cr = cairo.Context(self.surface)
        # Whole-pixel glyph widths, the screen default, space letters unevenly in print.
        options = cairo.FontOptions()
        options.set_hint_metrics(cairo.HINT_METRICS_OFF)
        self.cr.set_font_options(options)
        self.data = data
        self.fmt = data["format_time"]
        self.page_count = page_count
        self.page = 1
        self.y = MARGIN

    def draw(self):
        self._header()
        self._phases()
        self._chain()
        self._slowest()
        self._suggestions()
        self._footer()
        self.surface.finish()
        return self.page

    # --- Primitives ---
    def _color(self, name):
        self.cr.set_source_rgba(*theme.rgba(theme.LIGHT.get(name, name)))

    def _text(self, text, x, y, width, size=9, color="fg", bold=False, right=False, mono=False, wrap=False):
        """Draw text with its top at y and return its height."""
        layout = PangoCairo.create_layout(self.cr)
        layout.get_context().set_round_glyph_positions(False)
        font = Pango.FontDescription("Monospace" if mono else "Sans")
        font.set_absolute_size(size * Pango.SCALE)
        if bold:
            font.set_weight(Pango.Weight.BOLD)
        layout.set_font_description(font)
        layout.set_width(int(width * Pango.SCALE))
        if wrap:
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        else:
            layout.set_ellipsize(Pango.EllipsizeMode.END)
        if right:
            layout.set_alignment(Pango.Alignment.RIGHT)
        layout.set_text(text, -1)
        self._color(color)
        self.cr.move_to(x, y)
        PangoCairo.show_layout(self.cr, layout)
        return layout.get_pixel_size()[1]

    def _measure(self, text, width, size):
        self.cr.push_group()
        height = self._text(text, 0, 0, width, size, wrap=True)
        self.cr.pop_group()
        return height

    def _bar(self, x, y, w, h, color):
        self._color(color)
        self.cr.rectangle(x, y, max(w, 0.75), h)
        self.cr.fill()

    def _rule(self, y):
        self._bar(MARGIN, y, WIDTH, 0.75, "border")

    def _need(self, height):
        """Continue on a new page when the next block does not fit."""
        if self.y + height > BOTTOM:
            self._footer()
            self.cr.show_page()
            self.page += 1
            self.y = MARGIN

    def _section(self, title, note, first_row):
        note_h = self._measure(note, WIDTH, 8.5) if note else 0
        self._need(24 + 18 + note_h + 10 + first_row)
        self.y += 24
        self._text(title, MARGIN, self.y, WIDTH, 12, bold=True)
        self.y += 18
        if note:
            self.y += self._text(note, MARGIN, self.y, WIDTH, 8.5, "fg_dim", wrap=True)
        self.y += 10

    # --- Content ---
    def _header(self):
        info = self.data["info"]
        self._text(tr("report_title"), MARGIN, self.y, WIDTH - 120, 11, bold=True)
        date = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        self._text(date, PAGE_W - MARGIN - 120, self.y + 1, 120, 9, "fg_dim", right=True)
        self.y += 17
        self._text(
            f"{info['os']}  ·  {tr('sys_kernel')} {info['kernel']}  ·  {tr('sys_ram')} {info['ram']}",
            MARGIN, self.y, WIDTH, 9, "fg_dim",
        )
        self.y += 24
        self._rule(self.y)
        self.y += 22

    def _phases(self):
        phases = [(i, name, val, parse_blame_time(val)) for i, name, val in self.data["phases"]]
        self._text(self.fmt(self.data["total_time"]), MARGIN, self.y, WIDTH, 32, bold=True)
        self.y += 42
        total = sum(sec for *_, sec in phases)
        if not total:
            self.y += self._text(tr("toplam_boot"), MARGIN, self.y, WIDTH, 9, "fg_dim")
            return
        _i, name, _val, sec = max(phases, key=lambda p: p[3])
        self._text(
            tr("report_longest_phase").format(name=name, percent=tr("report_percent").format(round(100 * sec / total))),
            MARGIN, self.y, WIDTH, 9.5, "fg_dim",
        )
        self.y += 24
        x = MARGIN
        for i, _name, _val, sec in phases:
            w = WIDTH * sec / total
            self._bar(x, self.y, w - 1.5, 14, theme.LIGHT["phases"][i])
            x += w
        self.y += 24
        for i, name, val, sec in phases:
            self._bar(MARGIN, self.y + 2.5, 7, 7, theme.LIGHT["phases"][i])
            self._text(name, MARGIN + 14, self.y, 240)
            self._text(self.fmt(val), PAGE_W - MARGIN - 130, self.y, 70, right=True)
            self._text(tr("report_percent").format(round(100 * sec / total)), PAGE_W - MARGIN - 50, self.y, 50, color="fg_dim", right=True)
            self.y += 16

    def _chain(self):
        """Units that held up the boot, placed on the userspace timeline."""
        chain = [
            (unit["name"], parse_blame_time(unit["start"]), parse_blame_time(unit["time"]), unit["time"])
            for unit in self.data["chain"]
        ]
        end = max((start + sec for _, start, sec, _ in chain), default=0)
        if not end:
            return
        self._section(tr("report_chain_title"), tr("report_chain_note"), 40)
        x0, width = MARGIN + 190, WIDTH - 190 - 50
        self._text("0s", x0, self.y, 60, 7.5, "fg_faint")
        self._text(self.fmt(f"{end:.3f}s"), x0 + width - 60, self.y, 60, 7.5, "fg_faint", right=True)
        self.y += 13
        for name, start, sec, time in chain:
            self._need(16)
            self._text(name, MARGIN, self.y, 180)
            self._bar(x0, self.y + 6, width, 0.75, "border")
            self._bar(x0 + width * start / end, self.y + 2, width * sec / end, 8, "accent")
            self._text(self.fmt(time), PAGE_W - MARGIN - 45, self.y, 45, right=True)
            self.y += 16

    def _slowest(self):
        slowest = [i for i in self.data["blame"] if i["name"].endswith(".service")][:SLOWEST_COUNT]
        if not slowest:
            return
        longest = parse_blame_time(slowest[0]["time"]) or 1
        self._section(tr("report_slowest_title"), tr("report_slowest_note"), 40)
        for item in slowest:
            desc = get_description(item["name"])[0]
            desc_h = self._measure(desc, WIDTH - 170, 8) if desc else 0
            self._need(14 + desc_h + 8)
            self._text(item["name"], MARGIN, self.y, WIDTH - 170)
            self._bar(PAGE_W - MARGIN - 150, self.y + 3, 95 * parse_blame_time(item["time"]) / longest, 6, "fg_faint")
            self._text(self.fmt(item["time"]), PAGE_W - MARGIN - 50, self.y, 50, right=True)
            self.y += 14
            if desc:
                self._text(desc, MARGIN, self.y, WIDTH - 170, 8, "fg_dim", wrap=True)
            self.y += desc_h + 8

    def _suggestions(self):
        services = self.data["optimizable"]
        if not services:
            self._section(tr("report_suggestions_title"), tr("report_no_suggestions"), 0)
            return
        total = self.fmt(f"{self.data['savings']:.3f}s")
        self._section(tr("report_suggestions_title"), tr("report_suggestions_note").format(total), 50)
        for item in services:
            text_h = self._measure(item["suggestion"], WIDTH - 60, 8.5)
            self._need(14 + text_h + 3 + 12 + 10)
            self._text(item["name"], MARGIN, self.y, WIDTH - 60, bold=True)
            self._text(self.fmt(item["time_str"]), PAGE_W - MARGIN - 50, self.y, 50, right=True)
            self.y += 14
            self.y += self._text(item["suggestion"], MARGIN, self.y, WIDTH - 60, 8.5, "fg_dim", wrap=True) + 3
            self._text(f"sudo systemctl disable --now {item['name']}", MARGIN, self.y, WIDTH, 8, mono=True)
            self.y += 12 + 10

    def _footer(self):
        y = PAGE_H - 46
        self._text(tr("title"), MARGIN, y, 300, 8, "fg_faint")
        self._text(f"{self.page} / {self.page_count}", PAGE_W - MARGIN - 60, y, 60, 8, "fg_faint", right=True)
