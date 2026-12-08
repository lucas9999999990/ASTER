# ASTER

Jogo de nave em Python com pygame. Você enfrenta ondas de inimigos, asteroides e chefes, setor após setor.

## Como jogar

**Windows:** baixe o `ASTER.exe` na página de [Releases](../../releases) e abra. Não precisa instalar nada. O progresso é salvo em `highscore.json`, na mesma pasta do executável.

**Pelo código:**

```
pip install pygame pillow
python jogo_nave.py
```

## Controles

| Tecla | Ação |
|---|---|
| WASD / setas | Mover |
| ESPAÇO | Atirar |
| SHIFT | Esquiva (invulnerável por um instante) |
| E | Especial da nave |
| B | Bomba |
| ESC | Pausa |
| F | Tela cheia |

## O que tem no jogo

- **9 naves**, cada uma com atributos próprios e um especial: Sobrecarga, Mísseis, Raio Solar, Buraco Negro, Distorção Temporal, Tempestade, Fortaleza, Enxame de drones e Nova Estelar.
- **4 tipos de inimigo** (caça, kamikaze, atirador e tanque), asteroides que se partem e um chefe com 3 fases.
- **Combo**: abates em sequência multiplicam os pontos, até x4.
- **Créditos** para comprar naves no Hangar e 8 melhorias permanentes.
- **Aprimoramentos** escolhidos depois de cada chefe e uma loja entre setores.
- **33 conquistas** com recompensas.
- **Modo Boss Rush.**

## Gerar o executável

```
pip install pyinstaller
python -m PyInstaller --noconfirm jogo_nave.spec
```

O arquivo sai em `dist/ASTER.exe`.

## Créditos

A fonte do título é a Star Jedi, da Boba Fonts, gratuita para uso pessoal.
