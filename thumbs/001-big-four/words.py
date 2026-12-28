"""Puts the words on a rendered picture: words.py picture.png out.jpg <down|fine|gone>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
WHITE, RED, YELLOW = '#ffffff', '#ff2a1f', '#ffd21f'
WORDS = {'down': [('ONE', 415, 595, 225, WHITE), ('DOWN', 855, 595, 225, YELLOW)], 'fine': [('LOOKS', 985, 420, 200, WHITE), ('FINE', 985, 610, 220, YELLOW)], 'gone': [('€1.9B', 290, 245, 225, WHITE), ('GONE', 290, 485, 240, RED)]}
im = Image.open(sys.argv[1]).convert('RGB'); im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(1.25)).enhance(1.12); shade = Image.new('L', im.size, 0)
def put(d, dx, dy, fill, stroke):
    for s, x, y, size, col in WORDS[sys.argv[3]]: d.text((x + dx, y + dy), s, font=ImageFont.truetype(str(Path(__file__).parent.parent / 'fonts/anton.ttf'), size), fill=fill or col, anchor='mm', stroke_width=stroke, stroke_fill=fill or '#0a0a0c')
put(ImageDraw.Draw(shade), 6, 12, 230, 20); im.paste('#000000', mask=shade.filter(ImageFilter.GaussianBlur(14))); put(ImageDraw.Draw(im), 0, 0, None, 11); im.save(sys.argv[2], quality=93)
