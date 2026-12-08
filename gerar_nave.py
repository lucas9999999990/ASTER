import os
from PIL import Image, ImageDraw

# Cria a pasta assets se ela não existir
os.makedirs("assets", exist_ok=True)

# Cria uma imagem com fundo transparente de 100x100 pixels
tamanho = 100
img = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# 1. Asas laterais
draw.polygon([(50, 15), (15, 75), (50, 60)], fill=(40, 150, 220, 255))
draw.polygon([(50, 15), (85, 75), (50, 60)], fill=(25, 100, 160, 255))

# 2. Chassi central blindado
draw.polygon([(50, 5), (38, 85), (50, 75), (62, 85)], fill=(180, 190, 200, 255))

# 3. Cockpit brilhante (Neon Cyan)
draw.ellipse([44, 30, 56, 55], fill=(0, 240, 255, 255))

# 4. Propulsor traseiro (Chama)
draw.polygon([(44, 85), (50, 98), (56, 85)], fill=(255, 140, 0, 255))

# Salva como nave1.png na pasta assets
caminho = "assets/nave1.png"
img.save(caminho, "PNG")
print(f"Sucesso! A imagem da nave foi gerada e salva em: {caminho}")