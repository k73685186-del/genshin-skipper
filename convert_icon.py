from PIL import Image, ImageDraw

img = Image.open("avatar.png").convert("RGBA")
w, h = img.size
pixels = img.load()

# Делаем полупрозрачным/прозрачным светлый фон, соединяющийся с краями
bg_mask = Image.new("L", (w, h), 0)
mask_px = bg_mask.load()

tolerance = 28  # насколько светлыми могут быть пиксели фона с антиалиасингом
stack = []

for x in range(w):
    stack.append((x, 0))
    stack.append((x, h - 1))
for y in range(h):
    stack.append((0, y))
    stack.append((w - 1, y))

visited = set()
while stack:
    x, y = stack.pop()
    if (x, y) in visited or not (0 <= x < w and 0 <= y < h):
        continue
    visited.add((x, y))
    r, g, b, a = pixels[x, y]
    if r >= 255 - tolerance and g >= 255 - tolerance and b >= 255 - tolerance:
        mask_px[x, y] = 255
        stack.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])

# Смягчаем край маски, чтобы не было белой каёмки
for y in range(1, h - 1):
    for x in range(1, w - 1):
        if mask_px[x, y] == 0:
            r, g, b, a = pixels[x, y]
            if (r + g + b) // 3 > 215 and (
                mask_px[x + 1, y] or mask_px[x - 1, y] or mask_px[x, y + 1] or mask_px[x, y - 1]
            ):
                mask_px[x, y] = 140

for y in range(h):
    for x in range(w):
        m = mask_px[x, y]
        if m == 255:
            pixels[x, y] = (0, 0, 0, 0)
        elif m > 0:
            r, g, b, a = pixels[x, y]
            new_a = max(0, min(255, int(a * (1 - m / 255))))
            pixels[x, y] = (r, g, b, new_a)

img.save(
    "icon.ico",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print("Готово: icon.ico создан без внешнего фона")