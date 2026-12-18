import numpy as np
from PIL import Image

HALF_TEXEL = 0.5


class Atlas:
    def __init__(self, width, height, slots, background=(0, 0, 0, 255)):
        self.width = width
        self.height = height
        self.slots = dict(slots)
        self.sizes = {}
        self.image = Image.new('RGBA', (width, height), background)

    def add(self, key, image):
        x, y = self.slots[key]
        rgba = image.convert('RGBA')
        self.image.paste(rgba, (x, y))
        self.sizes[key] = rgba.size

    def uv(self, key, uv, shift=(0.0, 0.0)):
        x, y = self.slots[key]
        w, h = self.sizes[key]
        u = np.clip(uv[0] - shift[0], HALF_TEXEL / w, 1 - HALF_TEXEL / w)
        v = np.clip(uv[1] - shift[1], HALF_TEXEL / h, 1 - HALF_TEXEL / h)
        return ((x + u * w) / self.width, (y + v * h) / self.height)


def shelf_pack(sizes, max_width=1024, multiple=8):
    order = sorted(sizes, key=lambda k: (-sizes[k][1], -sizes[k][0], str(k)))
    slots = {}
    x = y = shelf = 0
    for key in order:
        w, h = sizes[key]
        if x + w > max_width:
            x, y, shelf = 0, y + shelf, 0
        slots[key] = (x, y)
        x += w
        shelf = max(shelf, h)
    height = y + shelf
    height += -height % multiple
    return slots, max_width, height
