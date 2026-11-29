"""Artwork, palette and bar placement for the Appearance preview."""
from pathlib import Path

import cairo
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

import desktop_controls as controls
import session_config
import theme


def load_preview_surface(path):
    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 800, 320, True)
    width, height = pixbuf.get_width(), pixbuf.get_height()
    pixel_format = Gdk.MemoryFormat.R8G8B8A8 if pixbuf.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
    texture = Gdk.MemoryTexture.new(width, height, pixel_format, pixbuf.read_pixel_bytes(), pixbuf.get_rowstride())
    # The downloader's default format matches Cairo's native premultiplied ARGB32.
    pixels, stride = Gdk.TextureDownloader.new(texture).download_bytes()
    return cairo.ImageSurface.create_for_data(bytearray(pixels.get_data()), cairo.FORMAT_ARGB32, width, height, stride)


def theme_preview(name):
    if not theme.ID.fullmatch(name):
        raise ValueError("Invalid theme ID")
    manifest = theme.read_toml(theme.THEMES / name / "theme.toml")
    palette = {role: manifest["palette"][role] for role in ("base", "crust", "blue", "lavender", "green")}
    theme.check_values(palette)
    style = theme.read_toml(theme.THEMES / "defaults.toml") | manifest.get("style", {})
    # Use the published artwork, including the legacy fallback for themes without artwork.
    image = theme.ACTIVE / "wallpapers/0.png"
    if not image.is_file():
        image = Path.home() / "Pictures/wallpapers/bg1.jpg"
    custom = session_config.read(theme.ACTIVE)["wallpaper_source"]
    if custom:
        path = Path(custom)
        if path.is_file():
            image = path
        elif path.is_dir():
            image = next((item for item in path.iterdir() if item.suffix.lower() in session_config.IMAGE_SUFFIXES
                          and item.is_file()), image)
    surface = None
    if image.is_file():
        try:
            surface = load_preview_surface(image)
        except GLib.Error:
            pass
    return palette, surface, style["variant"]


class ThemePreview(Gtk.DrawingArea):
    def __init__(self):
        super().__init__(content_height=138, accessible_role=Gtk.AccessibleRole.IMG)
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Theme and bar position preview"])
        self.set_draw_func(self.draw_preview)
        self.add_css_class("card")
        self.key = None
        self.data = None

    def update_theme(self, name, edge):
        """Return the color scheme variant when new theme artwork is loaded."""
        key = (theme.ACTIVE.resolve(), name, edge)
        if key == self.key:
            return None
        variant = None
        if self.key is None or key[:2] != self.key[:2]:
            try:
                self.data = theme_preview(name) if name else None
            except (OSError, ValueError, TypeError, KeyError, GLib.Error):
                self.data = None
            if self.data:
                variant = self.data[2]
        self.key = key
        self.queue_draw()
        return variant

    def draw_preview(self, area, cr, width, height):
        if not self.data:
            return
        palette, image, _ = self.data

        def paint(role):
            color = Gdk.RGBA()
            if color.parse("#" + palette[role]):
                cr.set_source_rgb(color.red, color.green, color.blue)

        paint("base")
        cr.paint()
        if image:
            ratio = max(width / image.get_width(), height / image.get_height())
            cr.save()
            cr.translate((width - image.get_width() * ratio) / 2, (height - image.get_height() * ratio) / 2)
            cr.scale(ratio, ratio)
            cr.set_source_surface(image, 0, 0)
            cr.paint()
            cr.restore()
        edge = self.key[2]
        if edge not in controls.EDGES:
            return
        vertical = edge in ("left", "right")
        x = width - 17 if edge == "right" else 7
        y = height - 17 if edge == "bottom" else 7
        length = (height if vertical else width) - 14
        paint("crust")
        cr.rectangle(x, y, 10 if vertical else length, length if vertical else 10)
        cr.fill()
        for offset, role in ((5, "blue"), (length / 2 - 8, "lavender"), (length - 20, "green")):
            paint(role)
            cr.rectangle(x + (3 if vertical else offset), y + (offset if vertical else 3),
                         4 if vertical else 15, 15 if vertical else 4)
            cr.fill()
