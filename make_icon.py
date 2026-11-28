from PIL import Image, ImageDraw, ImageFont

size = 256
img = Image.new("RGBA", (size, size), (19, 19, 20, 255))
draw = ImageDraw.Draw(img)

draw.rounded_rectangle(
    [16, 16, size - 16, size - 16],
    radius=56,
    outline=(168, 85, 247, 255),
    width=10,
)

try:
    font = ImageFont.truetype("arialbd.ttf", 150)
except OSError:
    font = ImageFont.load_default()

bbox = draw.textbbox((0, 0), "F", font=font)
w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
draw.text(((size - w) / 2, (size - h) / 2 - 12), "F", fill=(227, 227, 227, 255), font=font)

img.save(
    "icon.ico",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print("Готово: icon.ico создан")