import os
from PIL import Image

# Caminho da imagem atual na pasta assets
caminho_antigo = "assets/nave1.png"

if os.path.exists(caminho_antigo):
    try:
        # Abre a imagem usando a biblioteca Pillow
        img = Image.open(caminho_antigo).convert("RGBA")
        
        # Redimensiona para garantir um tamanho perfeito (ex: 60x65 pixels)
        img = img.resize((60, 65), Image.Resampling.LANCZOS)
        
        # Salva novamente forçando o formato PNG real e limpo
        img.save(caminho_antigo, "PNG")
        print("Sucesso! A imagem 'nave1.png' foi convertida e limpa com sucesso.")
    except Exception as e:
        print(f"Erro ao processar a imagem: {e}")
else:
    print("O arquivo nave1.png não foi encontrado na pasta assets!")