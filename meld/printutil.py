"""Print the current Meld comparison."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Pango, PangoCairo

from meld import tree
from meld.dirdiff import DirDiff
from meld.filediff import FileDiff
from meld.imagediff import ImageDiff
from meld.vcview import VcView


def print_doc(parent: Gtk.Window, doc) -> None:
    if isinstance(doc, FileDiff):
        _print_text(parent, doc.tab_title or "File comparison", _filediff_text(doc))
    elif isinstance(doc, ImageDiff):
        _print_images(parent, doc)
    elif isinstance(doc, DirDiff):
        _print_text(parent, doc.tab_title or "Folder comparison", _tree_text(doc.model, 0))
    elif isinstance(doc, VcView):
        _print_text(parent, doc.tab_title or "Version control", _tree_text(doc.model, 0))


def _filediff_text(doc: FileDiff) -> str:
    parts: list[str] = []
    for pane in range(doc.num_panes):
        label = doc.filelabel[pane]
        name = (
            label.props.custom_label
            or label.props.path_label
            or f"Pane {pane + 1}"
        )
        buf = doc.textbuffer[pane]
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        parts.append(f"=== {name} ===")
        parts.append(text.rstrip())
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _tree_text(model, pane: int) -> str:
    lines: list[str] = []

    def walk(parent) -> None:
        for i in range(model.iter_n_children(parent)):
            it = model.iter_nth_child(parent, i)
            path = model.get_value(it, model.column_index(tree.COL_PATH, pane))
            text = model.get_value(it, model.column_index(tree.COL_TEXT, pane))
            label = path or text or ""
            if label:
                lines.append(str(label))
            walk(it)

    walk(None)
    return "\n".join(lines) + ("\n" if lines else "")


def _print_text(parent: Gtk.Window, title: str, body: str) -> None:
    pages = _paginate(body, 48)
    op = Gtk.PrintOperation()
    op.set_job_name(title)
    op.set_n_pages(max(len(pages), 1))
    op.set_embed_page_setup(True)
    op.set_unit(Gtk.Unit.POINTS)

    def draw(_op, ctx, page_nr):
        text = pages[page_nr] if page_nr < len(pages) else ""
        layout = ctx.create_pango_layout()
        layout.set_text(text, -1)
        layout.set_font_description(Pango.FontDescription("Monospace 9"))
        layout.set_width(int(max(ctx.get_width() - 72, 1) * Pango.SCALE))
        cr = ctx.get_cairo_context()
        cr.move_to(36, 36)
        PangoCairo.show_layout(cr, layout)

    op.connect("draw-page", draw)
    op.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent)


def _print_images(parent: Gtk.Window, doc: ImageDiff) -> None:
    images: list[tuple[str, GdkPixbuf.Pixbuf]] = []
    for gfile in doc.files:
        if gfile is None:
            continue
        path = gfile.get_path()
        if not path:
            continue
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
        except Exception:
            continue
        images.append((gfile.get_basename() or path, pixbuf))
    if not images:
        return
    op = Gtk.PrintOperation()
    op.set_job_name(doc.tab_title or "Image comparison")
    op.set_n_pages(len(images))
    op.set_embed_page_setup(True)
    op.set_unit(Gtk.Unit.POINTS)

    def draw(_op, ctx, page_nr):
        title, pixbuf = images[page_nr]
        cr = ctx.get_cairo_context()
        layout = ctx.create_pango_layout()
        layout.set_text(title, -1)
        layout.set_font_description(Pango.FontDescription("Sans 10"))
        cr.move_to(36, 36)
        PangoCairo.show_layout(cr, layout)
        avail_w = max(ctx.get_width() - 72, 1)
        avail_h = max(ctx.get_height() - 90, 1)
        scale = min(avail_w / max(pixbuf.get_width(), 1), avail_h / max(pixbuf.get_height(), 1))
        draw_w = max(int(pixbuf.get_width() * scale), 1)
        draw_h = max(int(pixbuf.get_height() * scale), 1)
        scaled = pixbuf.scale_simple(draw_w, draw_h, GdkPixbuf.InterpType.BILINEAR)
        if scaled is None:
            return
        Gdk.cairo_set_source_pixbuf(cr, scaled, 36, 54)
        cr.paint()

    op.connect("draw-page", draw)
    op.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent)


def _paginate(text: str, lines_per_page: int) -> list[str]:
    lines = text.splitlines()
    if not lines:
        return [""]
    return [
        "\n".join(lines[i : i + lines_per_page])
        for i in range(0, len(lines), lines_per_page)
    ]
