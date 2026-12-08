# -*- coding: utf-8 -*-
"""
ASTER -  (versão 2.0)

Controles:
    WASD / Setas ........ mover
    ESPAÇO / J .......... atirar (segurar)
    SHIFT / K ........... esquiva (dash com invulnerabilidade)
    E / L ............... especial da nave (quando a barra enche)
    B / Q ............... bomba
    ESC / P ............. pausa
    F / F11 ............. tela cheia      M ... minimizar
"""
import json
import math
import os
import random
import sys
from array import array

import pygame
from PIL import Image, ImageChops, ImageDraw, ImageFilter

# ==========================================
# INICIALIZAÇÃO
# ==========================================
pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()

LARGURA, ALTURA = 1280, 720
FPS = 60

TELA = pygame.display.set_mode((LARGURA, ALTURA), pygame.SCALED)
pygame.display.set_caption("ASTER")
CANVAS = pygame.Surface((LARGURA, ALTURA)).convert()
RELOGIO = pygame.time.Clock()


def _pasta_base():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _pasta_save():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


PASTA_BASE = _pasta_base()
PASTA_ASSETS = os.path.join(PASTA_BASE, "assets")
ARQUIVO_SAVE = os.path.join(_pasta_save(), "highscore.json")

# Cores
PRETO = (3, 3, 10)
BRANCO = (255, 255, 255)
CIANO = (0, 230, 255)
AZUL = (60, 150, 255)
AZUL_CLARO = (100, 220, 255)
AMARELO = (255, 215, 0)
LARANJA = (255, 140, 0)
VERMELHO = (255, 60, 80)
VERDE = (60, 255, 120)
ROXO = (200, 80, 255)
MAGENTA = (255, 90, 220)
CINZA = (110, 118, 135)
COR_TEXTO = (200, 220, 255)
COR_SUAVE = (130, 150, 185)
COR_DESTAQUE = (0, 255, 200)
COR_PAINEL = (8, 14, 30)

try:
    for _cand in (os.path.join(PASTA_BASE, "logo.ico.ico"), os.path.join(PASTA_ASSETS, "logo.ico.ico")):
        if os.path.exists(_cand):
            _ico = Image.open(_cand).convert("RGBA").resize((64, 64))
            pygame.display.set_icon(pygame.image.frombytes(_ico.tobytes(), _ico.size, "RGBA"))
            break
except Exception:
    pass


# ==========================================
# UTILITÁRIOS
# ==========================================
def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def escurecer(cor, f):
    f = clamp(f, 0.0, 1.0)
    return (int(cor[0] * f), int(cor[1] * f), int(cor[2] * f))


def misturar(c1, c2, t):
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)), int(lerp(c1[2], c2[2], t)))


def formatar(n):
    return f"{int(n):,}".replace(",", ".")


def pil_para_surface(img):
    dados = img.tobytes()
    try:
        s = pygame.image.frombytes(dados, img.size, img.mode)
    except AttributeError:
        s = pygame.image.fromstring(dados, img.size, img.mode)
    return s.convert_alpha() if img.mode == "RGBA" else s.convert()


# ==========================================
# SAVE / PROGRESSÃO
# ==========================================
SAVE_PADRAO = {
    "versao": 2,
    "recorde": 0,
    "chefes_derrotados": 0,
    "creditos": 0,
    "naves": [0, 1],
    "nave_sel": 0,
    "rastro": 0,
    "upgrades": {},
    "conquistas": [],
    "stats": {},
    "config": {"vol_musica": 0.45, "vol_sfx": 0.6, "tela_cheia": False, "tremor": True,
               "fps": False, "auto_tiro": False, "numeros": True},
}


def carregar_save():
    dados = {}
    try:
        with open(ARQUIVO_SAVE, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except Exception:
        dados = {}
    if not isinstance(dados, dict):
        dados = {}
    save = json.loads(json.dumps(SAVE_PADRAO))
    for k, v in dados.items():
        if k == "config" and isinstance(v, dict):
            save["config"].update(v)
        else:
            save[k] = v
    if dados and "versao" not in dados:
        # Save da versão antiga: bônus de veterano em créditos
        bonus = 300 + int(dados.get("chefes_derrotados", 0)) * 60 + int(dados.get("recorde", 0)) // 25
        save["creditos"] = int(save.get("creditos", 0)) + bonus
        save["bonus_veterano"] = bonus
        save["versao"] = 2
    naves = [int(n) for n in save.get("naves", []) if isinstance(n, (int, float)) and 0 <= int(n) < 9]
    for base in (0, 1):
        if base not in naves:
            naves.append(base)
    save["naves"] = sorted(set(naves))
    if save.get("nave_sel", 0) not in save["naves"]:
        save["nave_sel"] = 0
    for chave in ("upgrades", "stats"):
        if not isinstance(save.get(chave), dict):
            save[chave] = {}
    if not isinstance(save.get("conquistas"), list):
        save["conquistas"] = []
    return save


def gravar_save():
    try:
        tmp = ARQUIVO_SAVE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(SAVE, f, ensure_ascii=False, indent=1)
        os.replace(tmp, ARQUIVO_SAVE)
    except Exception as e:
        print("Erro ao salvar:", e)


SAVE = carregar_save()


def stat(chave):
    return SAVE["stats"].get(chave, 0)


def somar_stat(chave, valor=1):
    SAVE["stats"][chave] = SAVE["stats"].get(chave, 0) + valor


def max_stat(chave, valor):
    if valor > SAVE["stats"].get(chave, 0):
        SAVE["stats"][chave] = valor


# ==========================================
# DADOS DO JOGO
# ==========================================
NAVES = [
    {"nome": "NX-07 INTERCEPTOR", "desc": "Caça versátil da frota. Ótimo para começar.",
     "vel": 7.2, "vidas": 3, "dano": 1.0, "cad": 8, "preco": 0, "cor": (70, 190, 255),
     "esp": "sobrecarga", "esp_nome": "SOBRECARGA",
     "esp_desc": "Cadência triplicada e lasers perfurantes por 6 segundos."},
    {"nome": "VALKYRIE MK-II", "desc": "Plataforma de ataque com baterias de mísseis.",
     "vel": 6.8, "vidas": 3, "dano": 1.05, "cad": 9, "preco": 0, "cor": (255, 210, 40),
     "esp": "misseis", "esp_nome": "SALVA DE MÍSSEIS",
     "esp_desc": "Dispara 18 mísseis teleguiados que caçam os inimigos."},
    {"nome": "SOLAR FLARE", "desc": "Interceptador solar movido a plasma estelar.",
     "vel": 6.6, "vidas": 3, "dano": 1.15, "cad": 9, "preco": 600, "cor": (255, 170, 30),
     "esp": "raio", "esp_nome": "RAIO SOLAR",
     "esp_desc": "Feixe de plasma contínuo que derrete tudo à sua frente."},
    {"nome": "VOID STALKER", "desc": "Caçador do vazio profundo. Dobra o espaço.",
     "vel": 6.9, "vidas": 3, "dano": 1.05, "cad": 8, "preco": 1000, "cor": (190, 80, 255),
     "esp": "buraco", "esp_nome": "BURACO NEGRO",
     "esp_desc": "Cria uma singularidade que suga e tritura inimigos e projéteis."},
    {"nome": "STELLAR PHANTOM", "desc": "Fantasma veloz, porém com blindagem leve.",
     "vel": 7.9, "vidas": 2, "dano": 1.0, "cad": 7, "preco": 1500, "cor": (240, 110, 255),
     "esp": "tempo", "esp_nome": "DISTORÇÃO TEMPORAL",
     "esp_desc": "Desacelera inimigos e projéteis em 70% por 7 segundos."},
    {"nome": "CRIMSON BLADE", "desc": "Lâmina escarlate de combate corpo a corpo.",
     "vel": 7.0, "vidas": 3, "dano": 1.25, "cad": 10, "preco": 2100, "cor": (255, 60, 60),
     "esp": "tempestade", "esp_nome": "TEMPESTADE CARMESIM",
     "esp_desc": "Três anéis de lâminas perfurantes disparados em 360 graus."},
    {"nome": "TITAN HEAVY", "desc": "Encouraçado pesado: lento, resistente e brutal.",
     "vel": 5.6, "vidas": 5, "dano": 1.35, "cad": 11, "preco": 2800, "cor": (255, 120, 50),
     "esp": "fortaleza", "esp_nome": "FORTALEZA",
     "esp_desc": "Barreira que reflete os projéteis inimigos por 7 segundos."},
    {"nome": "CYBER VIPER", "desc": "Nave de guerra eletrônica com enxame de drones.",
     "vel": 7.4, "vidas": 3, "dano": 0.95, "cad": 7, "preco": 3600, "cor": (90, 255, 90),
     "esp": "drones", "esp_nome": "ENXAME DE DRONES",
     "esp_desc": "Quatro drones de combate te escoltam e atiram por 10 segundos."},
    {"nome": "NEBULA GHOST", "desc": "Protótipo experimental com núcleo de nebulosa.",
     "vel": 7.0, "vidas": 3, "dano": 1.2, "cad": 8, "preco": 4500, "cor": (170, 255, 60),
     "esp": "nova", "esp_nome": "NOVA ESTELAR",
     "esp_desc": "Explosão que atinge a tela inteira e apaga todos os projéteis."},
]

CORES_RASTRO = [
    ("Azul Plasma", (0, 200, 255)),
    ("Verde Neon", (50, 255, 100)),
    ("Fogo Solar", (255, 140, 0)),
    ("Violeta Iônico", (190, 90, 255)),
    ("Rubi", (255, 50, 80)),
    ("Ouro", (255, 215, 60)),
]

UPGRADES = [
    ("casco", "Casco Reforçado", "+1 vida máxima por nível", [900, 2200]),
    ("canhao", "Canhões Calibrados", "+10% de dano por nível", [250, 500, 850, 1300, 1900]),
    ("cadencia", "Gatilho Rápido", "+8% de cadência de tiro por nível", [300, 600, 1000, 1500, 2200]),
    ("reator", "Reator Eficiente", "-15% de consumo de energia por nível", [200, 450, 800, 1200, 1700]),
    ("ima", "Ímã Gravitacional", "+30% de raio de coleta por nível", [150, 350, 600, 950, 1400]),
    ("arsenal", "Arsenal", "+1 bomba no início da partida", [350, 800, 1500]),
    ("nucleo", "Núcleo Especial", "+15% de carga do especial por nível", [350, 700, 1150, 1700, 2400]),
    ("arma", "Arma Inicial", "Começa com +1 nível de arma", [700, 1800]),
]
UPG_POR_ID = {u[0]: u for u in UPGRADES}


def nivel_upg(uid):
    return int(SAVE["upgrades"].get(uid, 0))


PERKS = [
    ("perfurante", "Tiros Perfurantes", "Seus lasers atravessam os alvos.", 1, (0, 230, 255), "P"),
    ("dano", "Núcleo de Plasma", "+20% de dano em todos os ataques.", 5, (255, 90, 90), "D"),
    ("cadencia", "Gatilho Térmico", "+15% de cadência de tiro.", 4, (255, 200, 40), "C"),
    ("vida", "Blindagem Extra", "+1 vida máxima e reparo completo.", 3, (60, 255, 120), "+"),
    ("regen", "Reator Regenerativo", "A energia do reator se regenera aos poucos.", 3, (40, 150, 255), "R"),
    ("ima", "Campo Magnético", "+50% de raio de coleta de itens.", 3, (120, 200, 255), "M"),
    ("carga", "Sincronia", "O especial carrega 30% mais rápido.", 3, (255, 90, 220), "S"),
    ("dash", "Propulsores Vetoriais", "A esquiva recarrega 35% mais rápido.", 2, (150, 255, 220), ">"),
    ("misseis", "Mísseis Auxiliares", "Dispara mísseis teleguiados automaticamente.", 3, (255, 160, 60), "M"),
    ("escudo", "Gerador de Escudo", "Ganha um escudo de energia periodicamente.", 2, (0, 220, 255), "O"),
    ("critico", "Mira Laser", "+12% de chance de dano crítico (x2).", 3, (255, 240, 120), "!"),
    ("sorte", "Sorte Estelar", "+40% de chance de itens dos inimigos.", 3, (255, 215, 0), "$"),
    ("drone", "Drone de Suporte", "Um drone extra que atira junto com você.", 2, (0, 255, 200), "*"),
]
PERK_POR_ID = {p[0]: p for p in PERKS}

CONQUISTAS = [
    ("chefe_1", "Caçador de Gigantes", "Derrote 1 chefe", 150, "chefes", 1),
    ("chefe_10", "Flagelo da Armada", "Derrote 10 chefes", 400, "chefes", 10),
    ("chefe_25", "Lenda Galáctica", "Derrote 25 chefes", 900, "chefes", 25),
    ("chefe_60", "Matador de Titãs", "Derrote 60 chefes", 2000, "chefes", 60),
    ("pts_5k", "Piloto Promissor", "Faça 5.000 pontos em uma partida", 150, "recorde", 5000),
    ("pts_15k", "Ás do Espaço", "Faça 15.000 pontos em uma partida", 400, "recorde", 15000),
    ("pts_40k", "Mestre Estelar", "Faça 40.000 pontos em uma partida", 1000, "recorde", 40000),
    ("pts_100k", "Imortal", "Faça 100.000 pontos em uma partida", 2500, "recorde", 100000),
    ("setor_3", "Explorador", "Alcance o setor 3", 200, "setor_max", 3),
    ("setor_6", "Desbravador", "Alcance o setor 6", 600, "setor_max", 6),
    ("setor_10", "Além da Borda", "Alcance o setor 10", 1500, "setor_max", 10),
    ("combo_25", "Em Chamas", "Faça um combo de 25", 200, "combo_max", 25),
    ("combo_75", "Imparável", "Faça um combo de 75", 600, "combo_max", 75),
    ("combo_150", "Tempestade Perfeita", "Faça um combo de 150", 1500, "combo_max", 150),
    ("abate_100", "Patrulheiro", "Destrua 100 naves inimigas", 150, "abates", 100),
    ("abate_1000", "Exterminador", "Destrua 1.000 naves inimigas", 600, "abates", 1000),
    ("abate_5000", "Aniquilador", "Destrua 5.000 naves inimigas", 1500, "abates", 5000),
    ("aster_300", "Minerador", "Destrua 300 asteroides", 200, "asteroides", 300),
    ("aster_2000", "Cinturão Limpo", "Destrua 2.000 asteroides", 800, "asteroides", 2000),
    ("esp_10", "Arma Secreta", "Use o especial 10 vezes", 200, "especiais", 10),
    ("esp_100", "Mestre das Técnicas", "Use o especial 100 vezes", 800, "especiais", 100),
    ("esq_100", "Reflexos de Jedi", "Use a esquiva 100 vezes", 250, "esquivas", 100),
    ("part_10", "Veterano", "Jogue 10 partidas", 200, "partidas", 10),
    ("part_50", "Dedicado", "Jogue 50 partidas", 700, "partidas", 50),
    ("nave_3", "Colecionador", "Possua 3 naves", 300, "naves", 3),
    ("nave_6", "Almirante", "Possua 6 naves", 700, "naves", 6),
    ("nave_9", "Frota Completa", "Possua todas as 9 naves", 2000, "naves", 9),
    ("cred_10k", "Magnata", "Ganhe 10.000 créditos em partidas", 800, "creditos_total", 10000),
    ("intocavel", "Intocável", "Derrote um chefe sem levar dano", 700, "chefes_sem_dano", 1),
    ("rush_5", "Maratonista", "Derrote 5 chefes numa partida de Boss Rush", 900, "boss_rush_max", 5),
    ("perks_6", "Adaptável", "Acumule 6 perks em uma partida", 400, "perks_max", 6),
    ("upg_1", "Engenheiro", "Maximize uma melhoria", 400, "upgrades_max", 1),
    ("upg_all", "Engenheiro-Chefe", "Maximize todas as melhorias", 3000, "upgrades_max", len(UPGRADES)),
]


def valor_conquista(chave):
    if chave == "chefes":
        return int(SAVE["chefes_derrotados"])
    if chave == "recorde":
        return int(SAVE["recorde"])
    if chave == "naves":
        return len(SAVE["naves"])
    if chave == "upgrades_max":
        return sum(1 for u in UPGRADES if nivel_upg(u[0]) >= len(u[3]))
    return int(stat(chave))


def verificar_conquistas():
    novas = []
    for cid, nome, desc, rec, chave, meta in CONQUISTAS:
        if cid in SAVE["conquistas"]:
            continue
        if valor_conquista(chave) >= meta:
            SAVE["conquistas"].append(cid)
            SAVE["creditos"] += rec
            NOTIF.adicionar("CONQUISTA DESBLOQUEADA", f"{nome}  (+{rec} créditos)", AMARELO, "conquista")
            novas.append(cid)
    return novas


SETORES = [
    ("Cinturão de Órion", (30, 70, 160), (90, 30, 130)),
    ("Nebulosa Carmesim", (150, 30, 60), (70, 20, 110)),
    ("Vórtice Esmeralda", (20, 120, 95), (20, 50, 130)),
    ("Abismo Violeta", (110, 30, 160), (30, 30, 110)),
    ("Coroa Solar", (160, 85, 20), (120, 30, 40)),
    ("Fronteira Glacial", (40, 115, 160), (80, 80, 150)),
]


def nome_setor(s):
    base = SETORES[(s - 1) % len(SETORES)][0]
    volta = (s - 1) // len(SETORES)
    return base if volta == 0 else f"{base} {['', 'II', 'III', 'IV', 'V', 'VI'][min(volta, 5)]}"


NOMES_CHEFE = ["DREADNOUGHT VORAX", "NAVE-MÃE KHAROS", "TITÃ OBSIDIANA", "LEVIATÃ SOMBRIO", "IMPERADOR NULO"]


# ==========================================
# FONTES E TEXTO
# ==========================================
def _achar_fonte_titulo():
    preferidas = ["starjout.ttf", "starjedi.ttf"]
    achadas = {}
    for raiz, _, arquivos in os.walk(PASTA_ASSETS):
        for a in arquivos:
            if a.lower().endswith((".ttf", ".otf")):
                achadas.setdefault(a.lower(), os.path.join(raiz, a))
    for p in preferidas:
        if p in achadas:
            return achadas[p]
    return next(iter(achadas.values()), None)


ARQ_FONTE_TITULO = _achar_fonte_titulo()
_FONTES = {}
_CACHE_TXT = {}


def fonte(tam, titulo=False):
    chave = (tam, titulo)
    f = _FONTES.get(chave)
    if f is None:
        f = None
        if titulo and ARQ_FONTE_TITULO:
            try:
                f = pygame.font.Font(ARQ_FONTE_TITULO, tam)
            except Exception:
                f = None
        if f is None:
            f = pygame.font.SysFont("bahnschrift,segoeui,arial", tam, bold=True)
        _FONTES[chave] = f
    return f


def render_txt(txt, tam, cor, titulo=False):
    chave = (txt, tam, cor, titulo)
    s = _CACHE_TXT.get(chave)
    if s is None:
        if len(_CACHE_TXT) > 2500:
            _CACHE_TXT.clear()
        s = fonte(tam, titulo).render(str(txt), True, cor)
        _CACHE_TXT[chave] = s
    return s


def blit_txt(surf, txt, tam, cor, pos, ancora="topleft", sombra=True, titulo=False, alpha=None):
    s = render_txt(txt, tam, cor, titulo)
    r = s.get_rect(**{ancora: (int(pos[0]), int(pos[1]))})
    if sombra:
        sm = render_txt(txt, tam, (0, 0, 0), titulo)
        if alpha is not None:
            sm.set_alpha(alpha)
        surf.blit(sm, (r.x + 2, r.y + 2))
        if alpha is not None:
            sm.set_alpha(None)
    if alpha is not None:
        s.set_alpha(alpha)
    surf.blit(s, r)
    if alpha is not None:
        s.set_alpha(None)
    return r


def quebrar_texto(txt, tam, largura):
    f = fonte(tam)
    linhas, atual = [], ""
    for palavra in txt.split():
        teste = (atual + " " + palavra).strip()
        if f.size(teste)[0] <= largura:
            atual = teste
        else:
            if atual:
                linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


_CACHE_BRILHO = {}


def titulo_brilhante(surf, txt, tam, cor, centro, titulo=True, intensidade=1.0):
    chave = (txt, tam, cor, titulo)
    par = _CACHE_BRILHO.get(chave)
    if par is None:
        f = fonte(tam, titulo)
        base = f.render(txt, True, escurecer(cor, 0.55), (0, 0, 0)).convert()
        w, h = base.get_size()
        pad = 30
        W, H = w + pad * 2, h + pad * 2
        tela_b = pygame.Surface((W, H)).convert()
        tela_b.fill((0, 0, 0))
        tela_b.blit(base, (pad, pad))
        borrado = tela_b
        for div in (2, 4, 6):
            pequeno = pygame.transform.smoothscale(borrado, (max(1, W // div), max(1, H // div)))
            borrado = pygame.transform.smoothscale(pequeno, (W, H))
        par = (borrado, f.render(txt, True, cor), pad)
        _CACHE_BRILHO[chave] = par
    borrado, texto_s, pad = par
    r = texto_s.get_rect(center=(int(centro[0]), int(centro[1])))
    surf.blit(borrado, (r.x - pad, r.y - pad), special_flags=pygame.BLEND_ADD)
    surf.blit(texto_s, r)
    return r


# ==========================================
# BRILHOS / SPRITES PROCEDURAIS
# ==========================================
_CACHE_GLOW = {}


def glow(raio, cor):
    raio = max(2, int(raio))
    chave = (raio, cor)
    s = _CACHE_GLOW.get(chave)
    if s is None:
        if len(_CACHE_GLOW) > 1500:
            _CACHE_GLOW.clear()
        s = pygame.Surface((raio * 2, raio * 2)).convert()
        s.fill((0, 0, 0))
        passos = min(raio, 20)
        for i in range(passos, 0, -1):
            f = (1 - i / passos) ** 2
            pygame.draw.circle(s, escurecer(cor, f * 0.95 + 0.05), (raio, raio), max(1, int(raio * i / passos)))
        _CACHE_GLOW[chave] = s
    return s


def desenhar_glow(surf, x, y, raio, cor):
    g = glow(raio, cor)
    r = g.get_width() // 2
    surf.blit(g, (int(x) - r, int(y) - r), special_flags=pygame.BLEND_ADD)


def criar_laser(cor, w=6, h=24):
    pad = 8
    s = pygame.Surface((w + pad * 2, h + pad * 2)).convert()
    s.fill((0, 0, 0))
    for i in range(pad, 0, -1):
        f = (1 - i / pad) ** 2 * 0.75
        pygame.draw.ellipse(s, escurecer(cor, f), (pad - i, pad - i, w + 2 * i, h + 2 * i))
    pygame.draw.ellipse(s, cor, (pad, pad, w, h))
    pygame.draw.ellipse(s, misturar(cor, BRANCO, 0.75), (pad + w // 4, pad + 2, max(2, w // 2), h - 4))
    return s


def criar_orb(cor, r=6):
    pad = r + 6
    tam = (r + pad) * 2
    c = tam // 2
    s = pygame.Surface((tam, tam)).convert()
    s.fill((0, 0, 0))
    for i in range(pad, 0, -1):
        f = (1 - i / pad) ** 2 * 0.7
        pygame.draw.circle(s, escurecer(cor, f), (c, c), r + i)
    pygame.draw.circle(s, cor, (c, c), r)
    pygame.draw.circle(s, misturar(cor, BRANCO, 0.85), (c, c), max(2, r - 3))
    return s


def criar_lamina(cor):
    s = pygame.Surface((34, 34)).convert()
    s.fill((0, 0, 0))
    for i, f in ((6, 0.25), (4, 0.5), (2, 1.0)):
        pygame.draw.arc(s, escurecer(cor, f), (3, 6, 28, 22), math.radians(20), math.radians(160), i)
    pygame.draw.arc(s, misturar(cor, BRANCO, 0.7), (6, 9, 22, 16), math.radians(35), math.radians(145), 2)
    return s


def criar_missil():
    s = pygame.Surface((10, 24), pygame.SRCALPHA)
    pygame.draw.rect(s, (200, 205, 215), (3, 4, 4, 16), border_radius=2)
    pygame.draw.polygon(s, (255, 80, 60), [(5, 0), (2, 6), (8, 6)])
    pygame.draw.polygon(s, (140, 145, 160), [(3, 16), (0, 22), (3, 20)])
    pygame.draw.polygon(s, (140, 145, 160), [(7, 16), (10, 22), (7, 20)])
    return s


_CACHE_FUMACA = {}


def fumaca_surf(r):
    r = max(3, int(r) // 3 * 3)
    s = _CACHE_FUMACA.get(r)
    if s is None:
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        for i in range(r, 0, -1):
            a = int(110 * (1 - i / r) ** 1.5)
            pygame.draw.circle(s, (70, 70, 85, a), (r, r), i)
        _CACHE_FUMACA[r] = s
    return s


_CACHE_PAINEL = {}


def painel_surf(w, h, alpha=175, cor=COR_PAINEL):
    chave = (w, h, alpha, cor)
    s = _CACHE_PAINEL.get(chave)
    if s is None:
        if len(_CACHE_PAINEL) > 150:
            _CACHE_PAINEL.clear()
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(s, cor + (alpha,), (0, 0, w, h), border_radius=10)
        _CACHE_PAINEL[chave] = s
    return s


def desenhar_painel(surf, rect, cor_borda=AZUL_CLARO, alpha=175, cantos=True):
    rect = pygame.Rect(rect)
    surf.blit(painel_surf(rect.w, rect.h, alpha), rect.topleft)
    pygame.draw.rect(surf, escurecer(cor_borda, 0.55), rect, 1, border_radius=10)
    if cantos:
        L = 16
        c = cor_borda
        x0, y0, x1, y1 = rect.left + 2, rect.top + 2, rect.right - 3, rect.bottom - 3
        for (ax, ay, bx, by) in ((x0, y0 + L, x0, y0 + 4), (x0 + 4, y0, x0 + L, y0),
                                 (x1, y0 + L, x1, y0 + 4), (x1 - 4, y0, x1 - L, y0),
                                 (x0, y1 - L, x0, y1 - 4), (x0 + 4, y1, x0 + L, y1),
                                 (x1, y1 - L, x1, y1 - 4), (x1 - 4, y1, x1 - L, y1)):
            pygame.draw.line(surf, c, (ax, ay), (bx, by), 2)


def desenhar_barra(surf, x, y, w, h, frac, cor, fundo=(18, 24, 40), borda=(80, 100, 140)):
    x, y, w, h = int(x), int(y), int(w), int(h)
    pygame.draw.rect(surf, fundo, (x, y, w, h), border_radius=max(1, h // 2))
    fw = int(w * clamp(frac, 0, 1))
    if fw > 0:
        pygame.draw.rect(surf, cor, (x, y, fw, h), border_radius=max(1, h // 2))
        if fw > 4 and h >= 6:
            pygame.draw.rect(surf, misturar(cor, BRANCO, 0.55), (x + 2, y + 1, fw - 4, max(1, h // 3)),
                             border_radius=max(1, h // 3))
    pygame.draw.rect(surf, borda, (x, y, w, h), 1, border_radius=max(1, h // 2))


def desenhar_diamante(surf, x, y, r, cor, borda=BRANCO):
    pts = [(x, y - r), (x + r * 0.75, y), (x, y + r), (x - r * 0.75, y)]
    pygame.draw.polygon(surf, cor, pts)
    pygame.draw.polygon(surf, borda, pts, 1)


_VINHETA = {}


def vinheta(cor):
    s = _VINHETA.get(cor)
    if s is None:
        pequeno = pygame.Surface((64, 36), pygame.SRCALPHA)
        for yy in range(36):
            for xx in range(64):
                dx = (xx - 31.5) / 32
                dy = (yy - 17.5) / 18
                d = clamp((math.sqrt(dx * dx + dy * dy) - 0.55) / 0.6, 0, 1)
                pequeno.set_at((xx, yy), cor + (int(255 * d * d),))
        s = pygame.transform.smoothscale(pequeno, (LARGURA, ALTURA))
        _VINHETA[cor] = s
    return s


# ==========================================
# PROCESSAMENTO DE IMAGENS
# ==========================================
def achar_arquivo(prefixo, exato=None):
    if not os.path.isdir(PASTA_ASSETS):
        return None
    if exato:
        c = os.path.join(PASTA_ASSETS, exato)
        if os.path.exists(c):
            return c
    if prefixo:
        for arq in sorted(os.listdir(PASTA_ASSETS)):
            if arq.lower().startswith(prefixo) and arq.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                return os.path.join(PASTA_ASSETS, arq)
    return None


def encaixar(img, caixa):
    w, h = img.size
    e = min(caixa[0] / w, caixa[1] / h)
    return img.resize((max(1, round(w * e)), max(1, round(h * e))), Image.Resampling.LANCZOS)


def remover_fundo(img):
    """Remove o fundo claro (branco / xadrez) conectado às bordas da imagem."""
    img = img.copy()
    w, h = img.size
    px = img.load()

    def eh_fundo(p):
        r, g, b, a = p
        if a < 25:
            return True
        mn = min(r, g, b)
        return mn >= 222 and max(r, g, b) - mn <= 26

    visitado = bytearray(w * h)
    pilha = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)]
    pilha += [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    while pilha:
        x, y = pilha.pop()
        i = y * w + x
        if visitado[i]:
            continue
        p = px[x, y]
        if not eh_fundo(p):
            continue
        visitado[i] = 1
        px[x, y] = (p[0], p[1], p[2], 0)
        if x > 0:
            pilha.append((x - 1, y))
        if x < w - 1:
            pilha.append((x + 1, y))
        if y > 0:
            pilha.append((x, y - 1))
        if y < h - 1:
            pilha.append((x, y + 1))

    # remove a "franja" clara que sobra na borda do sprite
    for _ in range(2):
        limpar = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                mn = min(r, g, b)
                if mn >= 170 and max(r, g, b) - mn <= 45:
                    if px[x - 1, y][3] == 0 or px[x + 1, y][3] == 0 or px[x, y - 1][3] == 0 or px[x, y + 1][3] == 0:
                        limpar.append((x, y))
        for x, y in limpar:
            r, g, b, a = px[x, y]
            px[x, y] = (r, g, b, 0)
    return img


def preparar_sprite(caminho, caixa_trabalho, remover=True):
    img = Image.open(caminho).convert("RGBA")
    img = encaixar(img, caixa_trabalho)
    if remover:
        img = remover_fundo(img)
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def girar_matiz(img, graus):
    if graus % 360 == 0:
        return img
    r, g, b, a = img.split()
    hsv = Image.merge("RGB", (r, g, b)).convert("HSV")
    hh, ss, vv = hsv.split()
    desloc = int(graus / 360 * 255)
    hh = hh.point(lambda v: (v + desloc) % 256)
    rgb = Image.merge("HSV", (hh, ss, vv)).convert("RGB")
    r2, g2, b2 = rgb.split()
    return Image.merge("RGBA", (r2, g2, b2, a))


def silhueta(s):
    c = s.copy()
    c.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return c


def tingir(s, cor):
    c = silhueta(s)
    c.fill(cor + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    return c


def nave_fallback(i):
    img = Image.new("RGBA", (100, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cor = NAVES[i]["cor"]
    d.polygon([(50, 4), (12, 92), (50, 74), (88, 92)], fill=(170, 175, 190, 255))
    d.polygon([(50, 20), (30, 80), (50, 70), (70, 80)], fill=cor + (255,))
    d.ellipse([43, 34, 57, 58], fill=(20, 40, 70, 255))
    return img


class Recursos:
    def __init__(self, passo):
        self.naves, self.naves_branco, self.naves_vitrine, self.naves_escuras, self.icones = [], [], [], [], []
        self.icones_escuros = []
        for i in range(9):
            caminho = achar_arquivo(None, f"nave{i + 1}.png")
            if caminho is None and i == 0:
                caminho = achar_arquivo(None, "nave_temp.png")
            try:
                pil = preparar_sprite(caminho, (200, 220)) if caminho else nave_fallback(i)
            except Exception as e:
                print(f"Erro ao processar nave {i + 1}: {e}")
                pil = nave_fallback(i)
            vit = pil_para_surface(encaixar(pil, (190, 210)))
            jogo = pil_para_surface(encaixar(pil, (62, 68)))
            self.naves_vitrine.append(vit)
            esc = vit.copy()
            esc.fill((25, 28, 40, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.naves_escuras.append(esc)
            self.naves.append(jogo)
            self.naves_branco.append(silhueta(jogo))
            icone = pil_para_surface(encaixar(pil, (22, 24)))
            self.icones.append(icone)
            ic_esc = icone.copy()
            ic_esc.fill((25, 28, 40, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.icones_escuros.append(ic_esc)
            passo(0.05 + 0.04 * i, "Preparando hangar...")

        # Inimigos (variantes por matiz) - o sprite original aponta para cima, então giramos 180°
        caminho = achar_arquivo("inimigo")
        base_ini = None
        if caminho:
            try:
                base_ini = preparar_sprite(caminho, (150, 190)).transpose(Image.Transpose.ROTATE_180)
            except Exception as e:
                print("Erro ao processar inimigo:", e)
        if base_ini is None:
            base_ini = Image.new("RGBA", (100, 110), (0, 0, 0, 0))
            d = ImageDraw.Draw(base_ini)
            d.polygon([(50, 106), (4, 6), (30, 30), (70, 30), (96, 6)], fill=(200, 40, 60, 255))
        variantes = {"caca": ((58, 62), 0), "kamikaze": ((42, 44), 28), "atirador": ((60, 64), 185),
                     "tanque": ((100, 104), 270)}
        self.inimigos = {}
        for tipo, (caixa, matiz) in variantes.items():
            s = pil_para_surface(encaixar(girar_matiz(base_ini, matiz), caixa))
            self.inimigos[tipo] = (s, silhueta(s))
        passo(0.5, "Calibrando frota inimiga...")

        caminho = achar_arquivo("boss")
        base_boss = None
        if caminho:
            try:
                base_boss = preparar_sprite(caminho, (240, 380)).transpose(Image.Transpose.ROTATE_180)
            except Exception as e:
                print("Erro ao processar chefe:", e)
        if base_boss is None:
            base_boss = Image.new("RGBA", (140, 200), (0, 0, 0, 0))
            d = ImageDraw.Draw(base_boss)
            d.polygon([(70, 198), (2, 10), (40, 40), (100, 40), (138, 10)], fill=(140, 40, 200, 255))
        bs = pil_para_surface(encaixar(base_boss, (140, 225)))
        self.chefe = (bs, silhueta(bs))
        passo(0.6, "Detectando nave-mãe...")

        self.asteroides = []
        for i in range(1, 4):
            caminho = achar_arquivo(f"aster{i}")
            if not caminho:
                continue
            try:
                img = Image.open(caminho).convert("RGBA")
                bbox = img.getbbox()
                if bbox:
                    img = img.crop(bbox)
                img = encaixar(img, (128, 128))
                self.asteroides.append(pil_para_surface(img))
            except Exception as e:
                print(f"Erro ao processar asteroide {i}: {e}")
        if not self.asteroides:
            s = pygame.Surface((128, 128), pygame.SRCALPHA)
            pygame.draw.circle(s, (110, 115, 125), (64, 64), 60)
            pygame.draw.circle(s, (80, 84, 92), (44, 50), 14)
            pygame.draw.circle(s, (80, 84, 92), (80, 84), 10)
            self.asteroides.append(s)
        self.cores_asteroide = [(255, 120, 40), (200, 80, 255), (255, 210, 40)]
        passo(0.7, "Mapeando cinturão de asteroides...")

        self.lasers = [criar_laser(n["cor"]) for n in NAVES]
        self.orbs = {
            "verde": criar_orb((80, 255, 120)), "vermelho": criar_orb((255, 70, 90), 7),
            "roxo": criar_orb((200, 90, 255)), "laranja": criar_orb((255, 160, 40), 7),
            "ciano": criar_orb((80, 220, 255)), "branco": criar_orb((230, 230, 255), 5),
        }
        self.missil = criar_missil()
        self.laminas = {}
        self.refletido = criar_laser((0, 230, 255), 5, 18)
        self.drone_laser = criar_laser((0, 255, 200), 4, 16)
        self._rot = {}
        self._ghost = {}

    def rot(self, chave, surf, ang):
        a = int(round(ang / 5.0)) * 5 % 360
        k = (chave, a)
        r = self._rot.get(k)
        if r is None:
            if len(self._rot) > 4000:
                self._rot.clear()
            r = pygame.transform.rotate(surf, a)
            self._rot[k] = r
        return r

    def rot_suave(self, chave, surf, ang, passo=2):
        a = int(round(ang / passo)) * passo
        k = ("s", chave, a)
        r = self._rot.get(k)
        if r is None:
            r = pygame.transform.rotozoom(surf, a, 1.0) if a else surf
            self._rot[k] = r
        return r

    def laser_dir(self, idx, ang_tela):
        # ang_tela: ângulo da velocidade em graus (tela, -90 = para cima)
        return self.rot(("laser", idx), self.lasers[idx], -90 - ang_tela)

    def lamina(self, cor, ang_tela):
        base = self.laminas.get(cor)
        if base is None:
            base = criar_lamina(cor)
            self.laminas[cor] = base
        return self.rot(("lamina", cor), base, -90 - ang_tela)

    def asteroide(self, tipo, diam, ang):
        k = ("ast", tipo, diam)
        base = self._rot.get(k)
        if base is None:
            base = pygame.transform.smoothscale(self.asteroides[tipo], (diam, diam))
            self._rot[k] = base
        return self.rot(("astr", tipo, diam), base, ang)

    def fantasma(self, idx, cor):
        k = (idx, cor)
        g = self._ghost.get(k)
        if g is None:
            g = tingir(self.naves[idx], cor)
            self._ghost[k] = g
        return g


# ==========================================
# ÁUDIO PROCEDURAL
# ==========================================
class Audio:
    def __init__(self):
        self.ok = False
        self.sons = {}
        self.musica = None
        self.canal_musica = None
        self.ultimo = {}
        try:
            init = pygame.mixer.get_init()
            if not init:
                return
            self.freq, fmt, self.canais = init
            if fmt != -16:
                pygame.mixer.quit()
                pygame.mixer.init(44100, -16, 2, 512)
                self.freq, fmt, self.canais = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(40)
            pygame.mixer.set_reserved(1)
            self.canal_musica = pygame.mixer.Channel(0)
            self.ok = True
        except Exception as e:
            print("Áudio indisponível:", e)

    # ---------- síntese ----------
    def _som(self, amostras, pico=0.5, rep=1):
        if not amostras:
            amostras = [0.0]
        m = max(1e-6, max(abs(v) for v in amostras))
        g = pico / m * 30000
        canais = self.canais
        dados = array("h")
        for v in amostras:
            iv = int(v * g)
            iv = -32000 if iv < -32000 else 32000 if iv > 32000 else iv
            dados.extend([iv] * (canais * rep))
        return pygame.mixer.Sound(buffer=dados.tobytes())

    def _tom(self, dur, f0, f1, forma="sin", decay=2.0, ataque=0.003, exp=True):
        sr = self.freq
        n = max(1, int(sr * dur))
        out = []
        fase = 0.0
        dpi = 2 * math.pi / sr
        at = max(1, int(sr * ataque))
        for i in range(n):
            t = i / n
            f = f0 * (f1 / f0) ** t if exp else f0 + (f1 - f0) * t
            fase += f * dpi
            if forma == "sin":
                v = math.sin(fase)
            elif forma == "quad":
                v = 0.6 if math.sin(fase) > 0 else -0.6
            elif forma == "serra":
                v = ((fase / (2 * math.pi)) % 1.0) * 2 - 1
            else:
                v = math.sin(fase) + 0.35 * math.sin(fase * 2.01)
            out.append(v * (1 - t) ** decay * min(1.0, i / at))
        return out

    def _ruido(self, dur, k0, k1, grave=None, decay=1.6, ataque=0.002):
        sr = self.freq
        n = max(1, int(sr * dur))
        out = []
        y = 0.0
        fase = 0.0
        dpi = 2 * math.pi / sr
        at = max(1, int(sr * ataque))
        for i in range(n):
            t = i / n
            k = k0 + (k1 - k0) * t
            y += (random.uniform(-1, 1) - y) * k
            v = y * (1.0 / max(0.08, k) ** 0.5)
            if grave:
                fase += (grave[0] + (grave[1] - grave[0]) * t) * dpi
                v += math.sin(fase) * 1.2 * (1 - t)
            out.append(v * (1 - t) ** decay * min(1.0, i / at))
        return out

    @staticmethod
    def _somar(*listas):
        n = max(len(l) for l in listas)
        out = [0.0] * n
        for l in listas:
            for i, v in enumerate(l):
                out[i] += v
        return out

    def _notas(self, freqs, dur_nota, forma="quad", decay=1.2, sustentar=0.0):
        out = []
        for f in freqs:
            out += self._tom(dur_nota, f, f, forma, decay)
        if sustentar:
            out += [v * 0.6 for v in self._tom(sustentar, freqs[-1], freqs[-1], "sin", 2.0)]
        return out

    def gerar(self, passo):
        if not self.ok:
            return
        try:
            S = self.sons
            S["laser"] = self._som(self._tom(0.09, 1500, 380, "mix", 2.2), 0.28)
            S["laser2"] = self._som(self._tom(0.09, 1100, 300, "mix", 2.2), 0.28)
            S["hit"] = self._som(self._ruido(0.05, 0.9, 0.4, decay=2.5), 0.2)
            S["explosao"] = self._som(self._ruido(0.45, 0.35, 0.03, (95, 35), 1.7), 0.55)
            passo(0.78, "Sintetizando efeitos sonoros...")
            S["explosao_g"] = self._som(self._ruido(1.3, 0.22, 0.01, (70, 24), 1.3), 0.8)
            S["bomba"] = self._som(self._somar(self._ruido(1.0, 0.5, 0.02, (300, 40), 1.4),
                                               self._tom(1.0, 220, 40, "sin", 1.5)), 0.85)
            S["powerup"] = self._som(self._notas([523, 659, 784, 1047], 0.055, "quad", 0.6), 0.32)
            S["vida"] = self._som(self._notas([659, 784, 988, 1319], 0.06, "sin", 0.4, 0.15), 0.38)
            S["moeda"] = self._som(self._notas([1319, 1760], 0.035, "sin", 0.8), 0.18)
            S["alerta"] = self._som(self._notas([880, 660, 880, 660], 0.12, "quad", 0.1), 0.3)
            passo(0.84, "Sintetizando efeitos sonoros...")
            S["dash"] = self._som(self._ruido(0.2, 0.08, 0.7, decay=1.2, ataque=0.03), 0.35)
            S["especial"] = self._som(self._somar(self._tom(0.6, 180, 1600, "serra", 1.0, 0.02),
                                                  self._tom(0.6, 90, 800, "sin", 1.0, 0.02)), 0.5)
            S["dano"] = self._som(self._somar(self._tom(0.32, 160, 55, "quad", 1.4),
                                              self._ruido(0.25, 0.6, 0.1, decay=2.0)), 0.55)
            S["escudo"] = self._som(self._tom(0.25, 500, 1400, "sin", 1.5), 0.28)
            S["menu"] = self._som(self._tom(0.03, 1300, 1100, "sin", 1.0), 0.15)
            S["ok"] = self._som(self._notas([660, 990], 0.05, "sin", 0.8), 0.25)
            S["erro"] = self._som(self._tom(0.14, 190, 150, "quad", 0.6), 0.25)
            S["conquista"] = self._som(self._notas([784, 988, 1175, 1568], 0.075, "sin", 0.5, 0.35), 0.4)
            S["laser_chefe"] = self._som(self._somar(self._tom(0.6, 75, 60, "serra", 0.8, 0.02),
                                                     self._ruido(0.6, 0.3, 0.2, decay=1.0)), 0.4)
            S["missil"] = self._som(self._ruido(0.12, 0.3, 0.6, decay=1.8), 0.15)
            S["fase"] = self._som(self._tom(0.9, 60, 220, "serra", 1.2, 0.05), 0.5)
            passo(0.9, "Compondo trilha sonora...")
            self.musica = self._gerar_musica()
        except Exception as e:
            print("Erro ao gerar sons:", e)

    def _gerar_musica(self):
        sr = self.freq // 2
        bpm = 112
        beat = 60.0 / bpm
        def hz(m):
            return 440.0 * 2 ** ((m - 69) / 12)
        acordes = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
        raizes = [33, 29, 36, 31]
        bpc = 4
        total = len(acordes) * bpc * beat
        n = int(total * sr)
        mix = [0.0] * n
        arp = [0.0] * n
        dpi = 2 * math.pi / sr
        sin = math.sin
        # Pad
        for ci, ac in enumerate(acordes):
            ini = int(ci * bpc * beat * sr)
            fim = int((ci + 1) * bpc * beat * sr)
            dur = fim - ini
            for m in ac:
                f1 = hz(m) * dpi
                f2 = hz(m) * 1.004 * dpi
                for i in range(dur):
                    t = i / dur
                    env = min(1.0, t * 6) * min(1.0, (1 - t) * 6)
                    mix[ini + i] += (sin(f1 * i) + sin(f2 * i)) * 0.045 * env
        # Baixo em colcheias
        padrao = [0, 0, 12, 0, 0, 12, 7, 0]
        dur_c = beat / 2
        for ci in range(len(acordes)):
            for k in range(bpc * 2):
                ini = int((ci * bpc + k * 0.5) * beat * sr)
                f = hz(raizes[ci] + padrao[k % 8]) * dpi
                dn = int(dur_c * sr * 0.95)
                for i in range(dn):
                    if ini + i >= n:
                        break
                    t = i / dn
                    ph = f * i
                    v = sin(ph) + 0.5 * sin(2 * ph) + 0.25 * sin(3 * ph)
                    mix[ini + i] += v * 0.16 * (1 - t) ** 1.5
        # Arpejo em semicolcheias com eco
        dur_s = beat / 4
        for ci, ac in enumerate(acordes):
            notas = [ac[0] + 12, ac[1] + 12, ac[2] + 12, ac[1] + 24]
            for k in range(bpc * 4):
                ini = int((ci * bpc + k * 0.25) * beat * sr)
                f = hz(notas[k % 4]) * dpi
                dn = int(dur_s * sr * 0.8)
                for i in range(dn):
                    if ini + i >= n:
                        break
                    t = i / dn
                    arp[ini + i] += (0.5 if sin(f * i) > 0 else -0.5) * 0.06 * (1 - t) ** 2
        atraso = int(beat * 0.75 * sr)
        for i in range(atraso, n):
            arp[i] += arp[i - atraso] * 0.35
        for i in range(n):
            mix[i] += arp[i]
        # Bateria
        for b in range(int(len(acordes) * bpc)):
            ini = int(b * beat * sr)
            if b % 2 == 0:
                dn = int(0.18 * sr)
                fase = 0.0
                for i in range(dn):
                    t = i / dn
                    fase += (120 - 75 * t) * dpi
                    if ini + i < n:
                        mix[ini + i] += sin(fase) * 0.45 * (1 - t) ** 2
            else:
                dn = int(0.12 * sr)
                for i in range(dn):
                    t = i / dn
                    if ini + i < n:
                        mix[ini + i] += random.uniform(-1, 1) * 0.12 * (1 - t) ** 3
            ini2 = int((b + 0.5) * beat * sr)
            dn = int(0.03 * sr)
            ant = 0.0
            for i in range(dn):
                r = random.uniform(-1, 1)
                if ini2 + i < n:
                    mix[ini2 + i] += (r - ant) * 0.04 * (1 - i / dn)
                ant = r
        rep = max(1, round(self.freq / sr))
        return self._som(mix, 0.75, rep)

    # ---------- reprodução ----------
    def tocar(self, nome, vol=1.0, intervalo=0):
        if not self.ok:
            return
        s = self.sons.get(nome)
        if s is None:
            return
        if intervalo:
            agora = pygame.time.get_ticks()
            if agora - self.ultimo.get(nome, -99999) < intervalo:
                return
            self.ultimo[nome] = agora
        try:
            ch = s.play()
            if ch:
                ch.set_volume(clamp(vol * SAVE["config"]["vol_sfx"], 0, 1))
        except Exception:
            pass

    def iniciar_musica(self):
        if self.ok and self.musica and not self.canal_musica.get_busy():
            self.canal_musica.play(self.musica, loops=-1)
        self.atualizar_volume()

    def atualizar_volume(self):
        if self.ok and self.canal_musica:
            self.canal_musica.set_volume(clamp(SAVE["config"]["vol_musica"] * 0.7, 0, 1))


AUDIO = Audio()


# ==========================================
# NOTIFICAÇÕES / TELA
# ==========================================
class Notificacoes:
    def __init__(self):
        self.fila = []
        self.atual = None
        self.t = 0

    def adicionar(self, titulo, texto, cor=AMARELO, som="conquista"):
        self.fila.append((titulo, texto, cor, som))

    def desenhar(self, tela):
        if self.atual is None and self.fila:
            self.atual = self.fila.pop(0)
            self.t = 0
            if self.atual[3]:
                AUDIO.tocar(self.atual[3])
        if self.atual is None:
            return
        self.t += 1
        dur = 230
        titulo, texto, cor, _ = self.atual
        if self.t < 18:
            k = 1 - (1 - self.t / 18) ** 3
        elif self.t > dur - 18:
            k = (dur - self.t) / 18
        else:
            k = 1
        w = max(360, fonte(15).size(texto)[0] + 70)
        x = LARGURA - int((w + 14) * k)
        y = 96
        desenhar_painel(tela, (x, y, w, 62), cor, 215)
        desenhar_diamante(tela, x + 26, y + 31, 12, cor)
        blit_txt(tela, titulo, 13, cor, (x + 48, y + 10))
        blit_txt(tela, texto, 15, BRANCO, (x + 48, y + 30))
        if self.t >= dur:
            self.atual = None


NOTIF = Notificacoes()
_TREMOR = [0.0]


def tremer(intensidade):
    if SAVE["config"].get("tremor", True):
        _TREMOR[0] = max(_TREMOR[0], intensidade)


def apresentar():
    ox = oy = 0
    if _TREMOR[0] > 0.4:
        ox = random.uniform(-_TREMOR[0], _TREMOR[0])
        oy = random.uniform(-_TREMOR[0], _TREMOR[0])
        _TREMOR[0] *= 0.87
    else:
        _TREMOR[0] = 0.0
    if ox or oy:
        TELA.fill((0, 0, 0))
    TELA.blit(CANVAS, (int(ox), int(oy)))
    NOTIF.desenhar(TELA)
    if SAVE["config"].get("fps"):
        fps = int(RELOGIO.get_fps())
        cor = (100, 255, 100) if fps >= 55 else (255, 200, 80) if fps > 35 else (255, 60, 60)
        blit_txt(TELA, f"FPS {fps}", 13, cor, (LARGURA // 2, ALTURA - 18), "center")
    pygame.display.flip()


def alternar_tela_cheia():
    try:
        pygame.display.toggle_fullscreen()
        SAVE["config"]["tela_cheia"] = not SAVE["config"].get("tela_cheia", False)
    except Exception:
        pass


def sair():
    gravar_save()
    pygame.quit()
    sys.exit()


def evento_global(ev):
    """Trata eventos comuns a todas as telas. Retorna True se o evento foi consumido."""
    if ev.type == pygame.QUIT:
        sair()
    if ev.type == pygame.KEYDOWN:
        if ev.key in (pygame.K_F11, pygame.K_f):
            alternar_tela_cheia()
            return True
        if ev.key == pygame.K_m:
            pygame.display.iconify()
            return True
    return False


K_CIMA = (pygame.K_UP, pygame.K_w)
K_BAIXO = (pygame.K_DOWN, pygame.K_s)
K_ESQ = (pygame.K_LEFT, pygame.K_a)
K_DIR = (pygame.K_RIGHT, pygame.K_d)
K_OK = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
K_VOLTAR = (pygame.K_ESCAPE, pygame.K_BACKSPACE)


# ==========================================
# FUNDO ESPACIAL
# ==========================================
class Fundo:
    def __init__(self):
        self.camadas = []
        for vel, cor, tam, qtd in ((0.35, (80, 90, 130), 1, 110), (0.9, (160, 170, 215), 1, 70),
                                   (2.1, (255, 255, 255), 2, 28)):
            self.camadas.append((vel, cor, tam, [[random.uniform(0, LARGURA), random.uniform(0, ALTURA)]
                                                 for _ in range(qtd)]))
        self.cache = {}
        self.nebulosa = None
        self.planeta = None
        self.off = 0.0
        self.planeta_y = 0.0
        self.warp = 0
        self.setor = None
        self.imagem_usuario = None
        caminho = achar_arquivo("fundo")
        if caminho:
            try:
                img = Image.open(caminho).convert("RGB").resize((LARGURA, ALTURA), Image.Resampling.LANCZOS)
                full = Image.new("RGB", (LARGURA, ALTURA * 2))
                full.paste(img, (0, 0))
                full.paste(img.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (0, ALTURA))
                self.imagem_usuario = pil_para_surface(full)
            except Exception as e:
                print("Erro ao carregar fundo:", e)
        self.definir_setor(1)

    def _gerar(self, setor):
        idx = (setor - 1) % len(SETORES)
        if idx in self.cache:
            return self.cache[idx]
        rnd = random.Random(idx * 1013 + 7)
        _, c1, c2 = SETORES[idx]
        W, H = 320, 180
        base = Image.new("RGB", (W, H), (3, 3, 10))
        camada = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(camada)
        for _ in range(24):
            cx, cy = rnd.randint(-40, W + 40), rnd.randint(-40, H + 40)
            r = rnd.randint(25, 85)
            cor = escurecer(misturar(c1, c2, rnd.random()), rnd.uniform(0.25, 0.6))
            d.ellipse([cx - r, cy - r * rnd.uniform(0.4, 1.0), cx + r, cy + r * rnd.uniform(0.4, 1.0)], fill=cor)
        camada = camada.filter(ImageFilter.GaussianBlur(20))
        detalhe = Image.new("RGB", (W, H), (0, 0, 0))
        d2 = ImageDraw.Draw(detalhe)
        for _ in range(45):
            cx, cy = rnd.randint(0, W), rnd.randint(0, H)
            r = rnd.randint(4, 18)
            cor = escurecer(misturar(c1, (255, 255, 255), rnd.uniform(0, 0.3)), rnd.uniform(0.15, 0.35))
            d2.ellipse([cx - r, cy - r, cx + r, cy + r], fill=cor)
        detalhe = detalhe.filter(ImageFilter.GaussianBlur(6))
        img = ImageChops.add(ImageChops.add(base, camada), detalhe)
        img = img.resize((LARGURA, ALTURA), Image.Resampling.BICUBIC)
        estrelas = ImageDraw.Draw(img)
        for _ in range(260):
            x, y = rnd.randint(0, LARGURA - 1), rnd.randint(0, ALTURA - 1)
            v = rnd.randint(40, 120)
            estrelas.point((x, y), fill=(v, v, min(255, v + 20)))
        full = Image.new("RGB", (LARGURA, ALTURA * 2))
        full.paste(img, (0, 0))
        full.paste(img.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (0, ALTURA))
        nebulosa = pil_para_surface(full)

        planeta = None
        if rnd.random() < 0.75:
            r = rnd.randint(50, 130)
            cor_p = misturar(c2, (150, 150, 160), 0.35)
            p = Image.new("RGBA", (r * 2 + 40, r * 2 + 40), (0, 0, 0, 0))
            dp = ImageDraw.Draw(p)
            for i in range(r, 0, -1):
                f = 0.18 + 0.82 * (1 - i / r) ** 0.7
                off = (r - i) * 0.45
                cx, cy = 20 + r - off, 20 + r - off
                dp.ellipse([cx - i, cy - i, cx + i, cy + i], fill=escurecer(cor_p, f) + (255,))
            mascara = Image.new("L", p.size, 0)
            ImageDraw.Draw(mascara).ellipse([20, 20, 20 + 2 * r, 20 + 2 * r], fill=255)
            p.putalpha(mascara)
            planeta = (pil_para_surface(p), rnd.randint(80, LARGURA - 80), misturar(c1, BRANCO, 0.3), r)
        self.cache[idx] = (nebulosa, planeta)
        return self.cache[idx]

    def definir_setor(self, setor):
        if self.setor == setor:
            return
        self.setor = setor
        self.nebulosa, self.planeta = self._gerar(setor)
        self.planeta_y = -200.0

    def atualizar(self, ts=1.0):
        mult = 1.0 + (min(self.warp, 60) / 60.0) * 13 if self.warp > 0 else 1.0
        if self.warp > 0:
            self.warp -= 1
        self.off = (self.off + 0.25 * mult * ts) % (ALTURA * 2)
        self.planeta_y += 0.12 * mult * ts
        if self.planeta and self.planeta_y > ALTURA + 300:
            self.planeta_y = -320.0
        for vel, _, _, pts in self.camadas:
            v = vel * mult * ts
            for p in pts:
                p[1] += v
                if p[1] > ALTURA:
                    p[1] -= ALTURA + 4
                    p[0] = random.uniform(0, LARGURA)
        self._mult = mult

    def desenhar(self, surf):
        neb = self.imagem_usuario or self.nebulosa
        oy = int(self.off)
        surf.blit(neb, (0, oy - ALTURA * 2))
        surf.blit(neb, (0, oy))
        if self.planeta:
            img, px, cor_atm, r = self.planeta
            py = int(self.planeta_y)
            desenhar_glow(surf, px + r + 20, py + r + 20, int(r * 1.35), escurecer(cor_atm, 0.35))
            surf.blit(img, (px, py))
        mult = getattr(self, "_mult", 1.0)
        for vel, cor, tam, pts in self.camadas:
            if mult > 1.5:
                comp = vel * mult * 2.5
                for x, y in pts:
                    pygame.draw.line(surf, cor, (x, y), (x, y - comp), tam)
            else:
                for x, y in pts:
                    surf.fill(cor, (int(x), int(y), tam, tam))


# ==========================================
# EFEITOS
# ==========================================
class Particula:
    __slots__ = ("x", "y", "vx", "vy", "vida", "vida_max", "cor", "tam", "tipo", "atrito")

    def __init__(self, x, y, vx, vy, vida, cor, tam, tipo, atrito=0.96):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vida = self.vida_max = vida
        self.cor, self.tam, self.tipo, self.atrito = cor, tam, tipo, atrito


class Efeitos:
    LIMITE = 650

    def __init__(self):
        self.parts = []
        self.aneis = []
        self.flashes = []
        self.textos = []

    def faiscas(self, x, y, cor, n=8, vel=6.0, vida=18):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(vel * 0.3, vel)
            self.parts.append(Particula(x, y, math.cos(a) * v, math.sin(a) * v, random.randint(vida // 2, vida),
                                        cor, 2, "faisca", 0.93))

    def brilhos(self, x, y, cor, n=6, vel=3.0, tam=6, vida=22):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(0, vel)
            self.parts.append(Particula(x, y, math.cos(a) * v, math.sin(a) * v, random.randint(vida // 2, vida),
                                        cor, random.randint(max(2, tam // 2), tam), "glow", 0.94))

    def brilho(self, x, y, cor, tam=5, vida=12, vx=0.0, vy=0.0):
        self.parts.append(Particula(x, y, vx, vy, vida, cor, tam, "glow", 0.97))

    def fumaca(self, x, y, n=4, tam=16):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.2, 1.4)
            self.parts.append(Particula(x, y, math.cos(a) * v, math.sin(a) * v, random.randint(25, 45),
                                        (0, 0, 0), random.randint(tam // 2, tam), "fumaca", 0.97))

    def anel(self, x, y, raio_max, cor, largura=4, vida=22):
        self.aneis.append([x, y, 4.0, raio_max, cor, vida, vida, largura])

    def flash(self, x, y, raio, cor, vida=10):
        self.flashes.append([x, y, raio, cor, vida, vida])

    def texto(self, x, y, txt, cor, tam=16, vida=45):
        if len(self.textos) < 40:
            self.textos.append([x, y, str(txt), cor, tam, vida, vida])

    def explosao(self, x, y, escala=1.0, cor=(255, 150, 50)):
        self.flash(x, y, int(55 * escala), misturar(cor, BRANCO, 0.4), 10)
        self.anel(x, y, 70 * escala, cor, max(2, int(4 * escala)), 20)
        self.faiscas(x, y, misturar(cor, BRANCO, 0.5), int(14 * escala), 7 * escala ** 0.5, 22)
        self.brilhos(x, y, cor, int(10 * escala), 3.2 * escala ** 0.5, int(9 * min(2.0, escala)), 26)
        self.fumaca(x, y, int(4 * escala), int(18 * min(2.0, escala)))

    def atualizar(self):
        if len(self.parts) > self.LIMITE:
            del self.parts[: len(self.parts) - self.LIMITE]
        vivos = []
        for p in self.parts:
            p.x += p.vx
            p.y += p.vy
            p.vx *= p.atrito
            p.vy *= p.atrito
            p.vida -= 1
            if p.vida > 0:
                vivos.append(p)
        self.parts = vivos
        for a in self.aneis:
            a[2] += (a[3] - a[2]) * 0.16
            a[5] -= 1
        self.aneis = [a for a in self.aneis if a[5] > 0]
        for f in self.flashes:
            f[4] -= 1
        self.flashes = [f for f in self.flashes if f[4] > 0]
        for t in self.textos:
            t[1] -= 0.9
            t[5] -= 1
        self.textos = [t for t in self.textos if t[5] > 0]

    def desenhar(self, surf):
        ADD = pygame.BLEND_ADD
        for p in self.parts:
            f = p.vida / p.vida_max
            if p.tipo == "fumaca":
                s = fumaca_surf(p.tam * (1.6 - f * 0.6))
                s.set_alpha(int(200 * f))
                surf.blit(s, (int(p.x) - s.get_width() // 2, int(p.y) - s.get_height() // 2))
                s.set_alpha(None)
        for p in self.parts:
            f = p.vida / p.vida_max
            if p.tipo == "glow":
                r = max(2, int(p.tam * (0.4 + 0.6 * f)))
                cor = escurecer(p.cor, round(f * 4) / 4 if f > 0.12 else 0.12)
                g = glow(r, cor)
                surf.blit(g, (int(p.x) - r, int(p.y) - r), special_flags=ADD)
            elif p.tipo == "faisca":
                cor = escurecer(p.cor, 0.3 + 0.7 * f)
                pygame.draw.line(surf, cor, (p.x, p.y), (p.x - p.vx * 2.2, p.y - p.vy * 2.2), p.tam)
        for a in self.aneis:
            f = a[5] / a[6]
            larg = max(1, int(a[7] * f))
            if a[2] > larg:
                pygame.draw.circle(surf, escurecer(a[4], f), (int(a[0]), int(a[1])), int(a[2]), larg)
        for fl in self.flashes:
            f = fl[4] / fl[5]
            r = max(4, int(fl[2] * (0.6 + 0.4 * f)) // 4 * 4)
            desenhar_glow(surf, fl[0], fl[1], r, escurecer(fl[3], f))
        for t in self.textos:
            f = t[5] / t[6]
            blit_txt(surf, t[2], t[4], t[3], (t[0], t[1]), "center", True, alpha=int(255 * min(1.0, f * 2.5)))


class Banner:
    def __init__(self, titulo, sub="", cor=AMARELO, dur=150, tam=56):
        self.titulo, self.sub, self.cor, self.dur, self.t, self.tam = titulo, sub, cor, dur, 0, tam

    def ativo(self):
        return self.t < self.dur

    def desenhar(self, surf):
        self.t += 1
        f = min(1.0, self.t / 15, (self.dur - self.t) / 20)
        if f <= 0:
            return
        y = ALTURA // 2 - 70
        alt = max(2, int(110 * f))
        faixa = painel_surf(LARGURA, 110, 150, (0, 0, 0))
        faixa.set_alpha(int(255 * f))
        surf.blit(faixa, (0, y - alt // 2 + 10), pygame.Rect(0, 0, LARGURA, alt))
        faixa.set_alpha(None)
        pygame.draw.line(surf, escurecer(self.cor, f), (0, y - alt // 2 + 10), (LARGURA, y - alt // 2 + 10), 1)
        pygame.draw.line(surf, escurecer(self.cor, f), (0, y + alt // 2 + 10), (LARGURA, y + alt // 2 + 10), 1)
        blit_txt(surf, self.titulo, self.tam, self.cor, (LARGURA // 2, y), "center", alpha=int(255 * f))
        if self.sub:
            blit_txt(surf, self.sub, 18, BRANCO, (LARGURA // 2, y + 40), "center", alpha=int(255 * f))


# ==========================================
# ENTIDADES
# ==========================================
class Projetil:
    __slots__ = ("x", "y", "vx", "vy", "dano", "raio", "spr", "aditivo", "alvos", "vivo", "tipo", "t", "vida")

    def __init__(self, x, y, vx, vy, dano, raio, spr, perfura=False, tipo="laser", aditivo=True, vida=400):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.dano, self.raio, self.spr, self.aditivo = dano, raio, spr, aditivo
        self.alvos = set() if perfura else None
        self.vivo = True
        self.tipo = tipo
        self.t = 0
        self.vida = vida

    def fora(self):
        return self.y < -40 or self.y > ALTURA + 40 or self.x < -40 or self.x > LARGURA + 40

    def desenhar(self, surf, rec):
        spr = self.spr
        if self.tipo == "missil":
            spr = rec.rot("missil", rec.missil, -90 - math.degrees(math.atan2(self.vy, self.vx)))
        w, h = spr.get_size()
        if self.aditivo:
            surf.blit(spr, (int(self.x - w / 2), int(self.y - h / 2)), special_flags=pygame.BLEND_ADD)
        else:
            surf.blit(spr, (int(self.x - w / 2), int(self.y - h / 2)))


TIPOS_INI = {
    "caca": dict(hp=3, raio=24, pontos=40, peso=1.0, cred=1),
    "kamikaze": dict(hp=2, raio=17, pontos=30, peso=0.8, cred=1),
    "atirador": dict(hp=6, raio=25, pontos=60, peso=1.5, cred=2),
    "tanque": dict(hp=16, raio=40, pontos=120, peso=3.0, cred=4),
}


class Inimigo:
    def __init__(self, tipo, x, y, setor, rec, amp=None):
        c = TIPOS_INI[tipo]
        esc = 1 + 0.3 * (setor - 1)
        self.tipo = tipo
        self.hp = self.hp_max = c["hp"] * esc
        self.raio, self.pontos, self.peso, self.cred = c["raio"], c["pontos"], c["peso"], c["cred"]
        self.spr, self.spr_b = rec.inimigos[tipo]
        self.rec = rec
        self.x = self.x0 = x
        self.y = y
        self.t = 0.0
        self.flash = 0
        self.vivo = True
        self.morto = False
        self.setor = setor
        self.fase = random.uniform(0, math.tau)
        self.vx = 0.0
        self.vy = 0.0
        if tipo == "caca":
            self.vy = random.uniform(1.4, 2.0) + 0.07 * setor
            self.amp = random.uniform(40, 140) if amp is None else amp
            self.freq = random.uniform(0.018, 0.03)
            self.tiro = random.uniform(50, 110)
        elif tipo == "kamikaze":
            self.estado = 0
            self.ang = 90.0
        elif tipo == "atirador":
            self.ty = random.uniform(90, 250)
            self.tiro = 70
            self.rajada = 0
            self.t_rajada = 0
            self.permanencia = 540
        elif tipo == "tanque":
            self.vy = 0.7
            self.vx = random.choice([-0.6, 0.6])
            self.tiro = 90

    def atualizar(self, p, ts):
        self.t += ts
        if self.flash > 0:
            self.flash -= 1
        j = p.jog
        cad = max(0.55, 1 - 0.05 * (self.setor - 1))
        if self.tipo == "caca":
            self.y += self.vy * ts
            self.x = self.x0 + math.sin(self.t * self.freq + self.fase) * self.amp
            self.tiro -= ts
            if self.tiro <= 0:
                if 0 < self.y < ALTURA * 0.7:
                    p.tiro_inimigo(self.x, self.y + 22, 90, 4.2, "verde")
                self.tiro = random.uniform(80, 130) * cad
        elif self.tipo == "kamikaze":
            if self.estado == 0:
                self.y += 3.2 * ts
                if self.y > 100 or self.t > 60:
                    self.estado = 1
                    a = math.atan2(j.y - self.y, j.x - self.x)
                    self.vx, self.vy = math.cos(a) * 2.5, math.sin(a) * 2.5
                    AUDIO.tocar("missil", 0.6, 120)
            else:
                vel = min(9.5 + 0.2 * self.setor, math.hypot(self.vx, self.vy) + 0.22 * ts)
                atual = math.atan2(self.vy, self.vx)
                if self.t < 150:
                    alvo = math.atan2(j.y - self.y, j.x - self.x)
                    dif = (alvo - atual + math.pi) % math.tau - math.pi
                    atual += clamp(dif, -0.045 * ts, 0.045 * ts)
                self.vx, self.vy = math.cos(atual) * vel, math.sin(atual) * vel
                self.x += self.vx * ts
                self.y += self.vy * ts
                self.ang = math.degrees(atual)
                if p.frame % 2 == 0:
                    p.fx.brilho(self.x - self.vx * 2, self.y - self.vy * 2, (255, 140, 40), 5, 10)
        elif self.tipo == "atirador":
            self.x = self.x0 + math.sin(self.t * 0.02 + self.fase) * 50
            if self.permanencia > 0:
                self.y += (self.ty - self.y) * 0.04 * ts
                self.permanencia -= ts
                self.tiro -= ts
                if self.tiro <= 0:
                    self.rajada = 3
                    self.t_rajada = 0
                    self.tiro = 115 * cad
                if self.rajada > 0:
                    self.t_rajada -= ts
                    if self.t_rajada <= 0:
                        p.tiro_inimigo(self.x, self.y + 20, p.angulo_jogador(self.x, self.y), 5.4, "ciano")
                        self.rajada -= 1
                        self.t_rajada = 7
            else:
                self.y -= 2.4 * ts
                if self.y < -80:
                    self.vivo = False
        elif self.tipo == "tanque":
            self.y += self.vy * ts
            self.x += self.vx * ts
            if self.x < 70 or self.x > LARGURA - 70:
                self.vx *= -1
            self.tiro -= ts
            if self.tiro <= 0:
                if self.y > 0:
                    for a in range(60, 121, 15):
                        p.tiro_inimigo(self.x, self.y + 40, a, 3.6, "laranja", 7)
                self.tiro = 110 * cad
        if self.y > ALTURA + 80 or self.x < -120 or self.x > LARGURA + 120:
            self.vivo = False

    def desenhar(self, surf, frame):
        spr = self.spr_b if self.flash > 0 else self.spr
        if self.tipo == "kamikaze" and self.estado == 1:
            spr = self.rec.rot(("kami", self.flash > 0), spr, 90 - self.ang)
        w, h = spr.get_size()
        desenhar_glow(surf, self.x, self.y - h * 0.38, 10 if self.tipo != "tanque" else 18, (150, 30, 30))
        surf.blit(spr, (int(self.x - w / 2), int(self.y - h / 2)))
        if self.tipo == "tanque" and self.hp < self.hp_max:
            desenhar_barra(surf, self.x - 35, self.y - h / 2 - 10, 70, 5, self.hp / self.hp_max, (255, 90, 90))


AST_TAM = {3: (38, 5.0, 15, 1.0), 2: (25, 2.5, 10, 0.5), 1: (15, 1.0, 5, 0.25)}


class Asteroide:
    def __init__(self, tam, x, y, vx, vy, setor, rec, tipo=None):
        self.raio, hp, self.pontos, self.peso = AST_TAM[tam]
        self.hp = self.hp_max = hp * (1 + 0.25 * (setor - 1))
        self.tam = tam
        self.tipo = random.randrange(len(rec.asteroides)) if tipo is None else tipo
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.ang = random.uniform(0, 360)
        self.vrot = random.uniform(-2.0, 2.0)
        self.diam = int(self.raio * 2.5)
        self.flash = 0
        self.vivo = True
        self.morto = False
        self.cor = rec.cores_asteroide[self.tipo % len(rec.cores_asteroide)]
        self.rec = rec

    def atualizar(self, p, ts):
        self.x += self.vx * ts
        self.y += self.vy * ts
        self.ang += self.vrot * ts
        if self.flash > 0:
            self.flash -= 1
        if self.y > ALTURA + 70 or self.x < -90 or self.x > LARGURA + 90:
            self.vivo = False

    def desenhar(self, surf, frame):
        spr = self.rec.asteroide(self.tipo, self.diam, self.ang)
        w, h = spr.get_size()
        surf.blit(spr, (int(self.x - w / 2), int(self.y - h / 2)))
        if self.flash > 0:
            desenhar_glow(surf, self.x, self.y, int(self.raio * 0.9), escurecer(self.cor, 0.5))


class Chefe:
    def __init__(self, nivel, rec):
        self.nivel = nivel
        self.hp_max = 300 * (1 + 0.45 * (nivel - 1))
        self.hp = self.hp_max
        self.hp_exib = self.hp_max
        self.spr, self.spr_b = rec.chefe
        w, h = self.spr.get_size()
        self.w, self.h = w, h
        self.a, self.b = w * 0.42, h * 0.40
        self.raio = max(self.a, self.b)
        self.x = LARGURA / 2
        self.y = -h
        self.ty = 150
        self.estado = "entrando"
        self.t = 0.0
        self.flash = 0
        self.vivo = True
        self.morto = False
        self.fase = 1
        self.inv = 0
        self.t1, self.t2, self.t_esp, self.ciclo = 60.0, 120.0, 0.0, 0.0
        self.t_anel, self.t_laser, self.t_inv = 100.0, 180.0, 300.0
        self.ang_esp = 0.0
        self.lasers = []
        self.morte_t = 0
        base = NOMES_CHEFE[(nivel - 1) % len(NOMES_CHEFE)]
        self.nome = base if nivel <= len(NOMES_CHEFE) else f"{base} MK-{nivel}"

    def atingivel(self):
        return self.estado == "combate" and self.inv <= 0

    def contem(self, x, y, r=0):
        dx = (x - self.x) / (self.a + r)
        dy = (y - self.y) / (self.b + r)
        return dx * dx + dy * dy < 1

    def atualizar(self, p, ts):
        self.t += ts
        if self.flash > 0:
            self.flash -= 1
        self.hp_exib += (self.hp - self.hp_exib) * 0.06
        if self.estado == "entrando":
            self.y += (self.ty - self.y) * 0.025 * ts + 0.4 * ts
            if self.y >= self.ty - 2:
                self.y = self.ty
                self.estado = "combate"
                self.t = 0
            return
        if self.estado == "morrendo":
            self.morte_t += 1
            if self.morte_t % 6 == 0:
                ex = self.x + random.uniform(-self.a, self.a)
                ey = self.y + random.uniform(-self.b, self.b)
                p.fx.explosao(ex, ey, random.uniform(0.6, 1.3), random.choice([(255, 150, 50), (200, 90, 255)]))
                AUDIO.tocar("explosao", 0.8, 60)
                tremer(6)
            self.y += 0.3
            return

        frac = self.hp / self.hp_max
        nova = 1 if frac > 0.66 else 2 if frac > 0.33 else 3
        if nova > self.fase:
            self.fase = nova
            self.inv = 70
            p.mudanca_fase(self)
        if self.inv > 0:
            self.inv -= ts

        vel_mov = 0.010 if self.fase < 3 else 0.016
        self.x = LARGURA / 2 + math.sin(self.t * vel_mov) * (LARGURA / 2 - 170)
        self.y = self.ty + math.sin(self.t * vel_mov * 2.1) * 30
        if self.inv > 0:
            return

        n = self.nivel
        vm = min(1.6, 1 + 0.06 * (n - 1))
        base_y = self.y + self.b * 0.8
        if self.fase == 1:
            self.t1 -= ts
            if self.t1 <= 0:
                a = p.angulo_jogador(self.x, base_y)
                for o in (-14, 0, 14):
                    p.tiro_inimigo(self.x, base_y, a + o, 5.0 * vm, "vermelho", 7)
                self.t1 = 55
            self.t2 -= ts
            if self.t2 <= 0:
                k = min(17, 9 + n)
                for i in range(k):
                    p.tiro_inimigo(self.x, base_y, 35 + 110 * i / (k - 1), 3.6 * vm, "roxo")
                self.t2 = 130
        elif self.fase == 2:
            self.ciclo += ts
            if self.ciclo % 300 < 190:
                self.t_esp -= ts
                if self.t_esp <= 0:
                    self.ang_esp += 11
                    bracos = 3 if n >= 3 else 2
                    for k in range(bracos):
                        p.tiro_inimigo(self.x, self.y, self.ang_esp + 360 * k / bracos, 3.3 * vm, "roxo")
                    self.t_esp = 5
            self.t1 -= ts
            if self.t1 <= 0:
                for lado in (-1, 1):
                    ax = self.x + lado * self.a * 0.7
                    p.tiro_inimigo(ax, base_y, p.angulo_jogador(ax, base_y), 6.2 * vm, "vermelho", 7)
                self.t1 = 70
        else:
            self.t_anel -= ts
            if self.t_anel <= 0:
                k = min(30, 16 + 2 * n)
                off = random.uniform(0, 360)
                for i in range(k):
                    p.tiro_inimigo(self.x, self.y, off + 360 * i / k, 3.1 * vm, "vermelho", 7)
                self.t_anel = 105
            self.t_laser -= ts
            if self.t_laser <= 0:
                xs = [p.jog.x] + [random.uniform(80, LARGURA - 80) for _ in range(1 + min(2, n // 2))]
                for lx in xs:
                    self.lasers.append([lx, 70.0, 42.0, False])
                self.t_laser = 230
            self.t_inv -= ts
            if self.t_inv <= 0:
                for lado in (-1, 1):
                    p.spawn_inimigo("kamikaze", self.x + lado * self.a, self.y)
                self.t_inv = 380
            self.t1 -= ts
            if self.t1 <= 0:
                a = p.angulo_jogador(self.x, base_y)
                for o in (-10, 0, 10):
                    p.tiro_inimigo(self.x, base_y, a + o, 5.6 * vm, "laranja", 7)
                self.t1 = 62
        for l in self.lasers:
            if l[1] > 0:
                l[1] -= ts
            else:
                if not l[3]:
                    l[3] = True
                    AUDIO.tocar("laser_chefe", 0.8, 100)
                    tremer(4)
                l[2] -= ts
        self.lasers = [l for l in self.lasers if l[2] > 0]

    def desenhar(self, surf, frame):
        if self.estado == "morrendo" and self.morte_t > 100 and frame % 4 < 2:
            return
        spr = self.spr_b if (self.flash > 0 or (self.inv > 0 and frame % 6 < 3)) else self.spr
        cor_motor = (170, 60, 255) if self.fase < 3 else (255, 60, 90)
        for lado in (-0.45, 0.45):
            desenhar_glow(surf, self.x + self.w * lado, self.y - self.h * 0.46, int(20 + 4 * math.sin(frame * 0.3)),
                          cor_motor)
        surf.blit(spr, (int(self.x - self.w / 2), int(self.y - self.h / 2)))
        desenhar_glow(surf, self.x, self.y + self.h * 0.05, int(16 + 5 * math.sin(frame * 0.2)),
                      escurecer(cor_motor, 0.8))
        topo = int(self.y + self.b * 0.6)
        for lx, aviso, ativo, _ in self.lasers:
            lx = int(lx)
            if aviso > 0:
                if frame % 8 < 5:
                    pygame.draw.line(surf, (255, 60, 80), (lx, topo), (lx, ALTURA), 2)
                    blit_txt(surf, "!", 30, (255, 80, 90), (lx, ALTURA - 60), "center")
            else:
                f = min(1.0, ativo / 10)
                for larg, cor in ((54, (60, 10, 30)), (30, (150, 40, 90)), (12, (255, 200, 230))):
                    lw = int(larg * f)
                    if lw > 0:
                        surf.fill(cor, (lx - lw // 2, topo, lw, ALTURA - topo), special_flags=pygame.BLEND_ADD)


ITENS = {
    "arma": ((255, 200, 40), "P", "ARMA +1"),
    "escudo": ((0, 220, 255), "S", "ESCUDO"),
    "vida": ((60, 255, 120), "+", "VIDA +1"),
    "energia": ((40, 150, 255), "E", "REATOR +35"),
    "bomba": ((255, 130, 30), "B", "BOMBA +1"),
    "resgate": ((255, 100, 255), "R", "RESGATE"),
}
PESOS_ITENS = [("arma", 26), ("escudo", 16), ("energia", 24), ("bomba", 9), ("vida", 6), ("resgate", 19)]


def item_aleatorio():
    total = sum(p for _, p in PESOS_ITENS)
    r = random.uniform(0, total)
    for nome, peso in PESOS_ITENS:
        r -= peso
        if r <= 0:
            return nome
    return "arma"


class Item:
    def __init__(self, tipo, x, y, vx=None, vy=None):
        self.tipo = tipo
        self.x, self.y = x, y
        self.vx = random.uniform(-2.5, 2.5) if vx is None else vx
        self.vy = random.uniform(-4.0, -1.0) if vy is None else vy
        self.t = random.randint(0, 100)
        self.vivo = True
        self.atraido = False
        self.cristal = tipo in ("cristal", "cristal_g", "celula")
        self.raio = 9 if self.cristal else 17

    def atualizar(self, p):
        self.t += 1
        j = p.jog
        dx, dy = j.x - self.x, j.y - self.y
        d = math.hypot(dx, dy) or 1
        alcance = j.ima if self.cristal else j.ima * 0.6
        if (d < alcance or self.atraido) and p.estado != "morte":
            self.atraido = True
            v = min(17, 5 + self.t * 0.15)
            self.vx += (dx / d * v - self.vx) * 0.25
            self.vy += (dy / d * v - self.vy) * 0.25
        else:
            self.vx *= 0.96
            self.vy = min(self.vy + 0.08, 1.9 if self.cristal else 1.4)
        self.x += self.vx
        self.y += self.vy
        if self.y > ALTURA + 30:
            self.vivo = False

    def desenhar(self, surf):
        if self.cristal:
            cor = {"cristal": (80, 230, 255), "cristal_g": (255, 210, 60), "celula": (60, 140, 255)}[self.tipo]
            r = 6 if self.tipo != "cristal_g" else 9
            desenhar_glow(surf, self.x, self.y, r * 3, escurecer(cor, 0.6))
            larg = abs(math.cos(self.t * 0.12)) * 0.75 + 0.25
            pts = [(self.x, self.y - r), (self.x + r * 0.75 * larg, self.y), (self.x, self.y + r),
                   (self.x - r * 0.75 * larg, self.y)]
            pygame.draw.polygon(surf, cor, pts)
            pygame.draw.polygon(surf, misturar(cor, BRANCO, 0.7), pts, 1)
            return
        cor, letra, _ = ITENS[self.tipo]
        pul = math.sin(self.t * 0.12)
        r = int(self.raio + pul * 1.5)
        y = self.y + math.sin(self.t * 0.07) * 3
        desenhar_glow(surf, self.x, y, int(r * 2.2), escurecer(cor, 0.55 + 0.15 * pul))
        pygame.draw.circle(surf, escurecer(cor, 0.25), (int(self.x), int(y)), r)
        pygame.draw.circle(surf, cor, (int(self.x), int(y)), r, 2)
        pygame.draw.circle(surf, misturar(cor, BRANCO, 0.6), (int(self.x), int(y)), r - 5, 1)
        blit_txt(surf, letra, 18, BRANCO, (self.x, y), "center")


class Jogador:
    def __init__(self, idx, rec):
        cfg = NAVES[idx]
        self.idx = idx
        self.cfg = cfg
        self.rec = rec
        self.spr = rec.naves[idx]
        self.w, self.h = self.spr.get_size()
        self.cor_rastro = CORES_RASTRO[SAVE.get("rastro", 0) % len(CORES_RASTRO)][1]
        self.x, self.y = LARGURA / 2, ALTURA - 110
        self.vx = self.vy = 0.0
        self.vel = cfg["vel"]
        self.vidas_max = cfg["vidas"] + nivel_upg("casco")
        self.vidas = self.vidas_max
        self.bombas = 1 + nivel_upg("arsenal")
        self.energia = 100.0
        self.nivel_arma = min(6, 2 + nivel_upg("arma"))
        self.escudo = False
        self.inv = 90
        self.cooldown = 0.0
        self.mult_dano = cfg["dano"] * (1 + 0.10 * nivel_upg("canhao"))
        self.mult_cad = 1 + 0.08 * nivel_upg("cadencia")
        self.dreno = 0.022 * (1 - 0.15 * nivel_upg("reator"))
        self.ima = 110 * (1 + 0.3 * nivel_upg("ima"))
        self.mult_carga = 1 + 0.15 * nivel_upg("nucleo")
        self.especial = 0.0
        self.dash_t = 0
        self.dash_cd = 0
        self.dash_cd_max = 75
        self.dash_dx = 0.0
        self.dash_dy = -1.0
        self.rastros = []
        self.inclinacao = 0.0
        self.raio = 11
        self.perks = {}
        self.crit = 0.0
        self.sorte = 1.0
        self.perfurante = False
        self.regen = 0
        self.drones_perk = 0
        self.misseis_lvl = 0
        self.t_misseis = 0
        self.escudo_gen = 0
        self.t_escudo = 0
        self.morto = False

    def cad_frames(self, sobrecarga=False):
        f = self.cfg["cad"] / self.mult_cad
        return max(2.0, f / 3 if sobrecarga else f)

    def aplicar_perk(self, pid):
        self.perks[pid] = self.perks.get(pid, 0) + 1
        if pid == "perfurante":
            self.perfurante = True
        elif pid == "dano":
            self.mult_dano *= 1.2
        elif pid == "cadencia":
            self.mult_cad *= 1.15
        elif pid == "vida":
            self.vidas_max += 1
            self.vidas = self.vidas_max
        elif pid == "regen":
            self.regen += 1
        elif pid == "ima":
            self.ima *= 1.5
        elif pid == "carga":
            self.mult_carga *= 1.3
        elif pid == "dash":
            self.dash_cd_max = int(self.dash_cd_max * 0.65)
        elif pid == "misseis":
            self.misseis_lvl += 1
        elif pid == "escudo":
            self.escudo_gen += 1
        elif pid == "critico":
            self.crit += 0.12
        elif pid == "sorte":
            self.sorte += 0.4
        elif pid == "drone":
            self.drones_perk += 1

    def total_perks(self):
        return sum(self.perks.values())

    def invulneravel(self):
        return self.inv > 0 or self.dash_t > 0

    def pos_drones(self):
        pos = []
        if self.drones_perk >= 1:
            pos += [(self.x - 42, self.y + 8), (self.x + 42, self.y + 8)]
        if self.drones_perk >= 2:
            pos += [(self.x - 64, self.y + 24), (self.x + 64, self.y + 24)]
        return pos

    def desenhar(self, surf, p):
        if self.morto:
            return
        for gx, gy, v in self.rastros:
            g = self.rec.fantasma(self.idx, self.cor_rastro)
            g.set_alpha(int(120 * v / 12))
            surf.blit(g, (int(gx - self.w / 2), int(gy - self.h / 2)))
            g.set_alpha(None)
        flick = random.uniform(0.8, 1.2)
        desenhar_glow(surf, self.x, self.y + self.h * 0.45, int(17 * flick), escurecer(self.cor_rastro, 0.9))
        piscando = self.inv > 0 and self.dash_t == 0 and (p.frame // 4) % 2 == 0 and p.fortaleza <= 0
        if not piscando:
            spr = self.rec.rot_suave(("nave", self.idx), self.spr, self.inclinacao)
            surf.blit(spr, (int(self.x - spr.get_width() / 2), int(self.y - spr.get_height() / 2)))
            if p.sobrecarga > 0:
                desenhar_glow(surf, self.x, self.y, 34, escurecer(self.cfg["cor"], 0.35))
        if self.escudo:
            r = 40 + int(2 * math.sin(p.frame * 0.15))
            pygame.draw.circle(surf, escurecer(CIANO, 0.5), (int(self.x), int(self.y)), r + 3, 1)
            pygame.draw.circle(surf, CIANO, (int(self.x), int(self.y)), r, 2)
        for dx, dy in self.pos_drones():
            desenhar_glow(surf, dx, dy, 12, (0, 150, 120))
            desenhar_diamante(surf, dx, dy, 7, (0, 255, 200), (200, 255, 240))


class BuracoNegro:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.t = 0
        self.dur = 330
        self.raio = 260

    def ativo(self):
        return self.t < self.dur

    def forca(self):
        return min(1.0, self.t / 20, (self.dur - self.t) / 25)

    def desenhar(self, surf, frame):
        f = self.forca()
        if f <= 0:
            return
        desenhar_glow(surf, self.x, self.y, int(110 * f) // 4 * 4 + 8, (90, 30, 160))
        for i in range(10):
            a = frame * 0.09 + i * math.tau / 10
            for k in range(3):
                r = (70 - ((frame * 1.6 + k * 23 + i * 7) % 70)) * f + 26
                px = self.x + math.cos(a + k * 0.7 + r * 0.04) * r
                py = self.y + math.sin(a + k * 0.7 + r * 0.04) * r
                surf.fill((200, 140, 255), (int(px), int(py), 2, 2))
        pygame.draw.circle(surf, (0, 0, 0), (int(self.x), int(self.y)), int(26 * f))
        pygame.draw.circle(surf, (220, 160, 255), (int(self.x), int(self.y)), int(27 * f) + 1, 2)


# ==========================================
# PARTIDA
# ==========================================
def multiplicador_combo(c):
    return 1.0 if c < 10 else 1.5 if c < 25 else 2.0 if c < 50 else 3.0 if c < 100 else 4.0


class Partida:
    def __init__(self, rec, fundo, idx_nave, modo):
        self.rec = rec
        self.fundo = fundo
        self.modo = modo
        self.jog = Jogador(idx_nave, rec)
        self.fx = Efeitos()
        self.setor = 1
        self.nivel_chefe = 1
        self.inimigos, self.asteroides, self.tiros, self.tiros_ini, self.itens = [], [], [], [], []
        self.chefe = None
        self.pontos = 0.0
        self.pontos_exib = 0.0
        self.combo = 0
        self.combo_timer = 0
        self.combo_max = 0
        self.creditos = 0
        self.creditos_coletados = 0
        self.progresso = 0.0
        self.meta = self.calc_meta()
        self.spawn_timer = 90
        self.fila = []
        self.estado = "jogando"
        self.timer_estado = 0
        self.frame = 0
        self.tempo_lento = 0
        self.sobrecarga = 0
        self.raio_solar = 0
        self.buraco = None
        self.drones = 0
        self.fortaleza = 0
        self.nova = None
        self.misseis_fila = 0
        self.t_misseis_fila = 0
        self.tempestade = []
        self.proxima_vida = 7500
        self.abates = 0
        self.asteroides_dest = 0
        self.chefes = 0
        self.especiais_usados = 0
        self.dano_no_chefe = False
        self.banner = None
        self.vinheta_dano = 0
        self.t_suprimento = 0
        self.dica = 480
        self.fim = False
        self.alerta_energia = 0
        self.som_laser = 0
        self.recorde_antigo = SAVE["recorde"]
        self.conquistas_partida = []
        self.hud_inf = pygame.Surface((430, 112), pygame.SRCALPHA)
        self.hud_alpha = 255.0
        self.fundo.definir_setor(1)
        self.fundo.warp = 0
        somar_stat("partidas")
        if modo == 1:
            self.iniciar_alerta()
        else:
            self.banner = Banner(f"SETOR {self.setor}", nome_setor(self.setor), CIANO, 150)

    # ---------- utilidades ----------
    def calc_meta(self):
        return 26 + 7 * self.setor

    def mult_setor(self):
        return 1 + 0.10 * (self.setor - 1)

    def ts(self):
        if self.estado == "morte":
            return 0.35
        return 0.3 if self.tempo_lento > 0 else 1.0

    def angulo_jogador(self, x, y):
        return math.degrees(math.atan2(self.jog.y - y, self.jog.x - x))

    def tiro_inimigo(self, x, y, ang, vel, cor="verde", raio=6):
        if len(self.tiros_ini) > 650:
            return
        vel *= min(1.4, 1 + 0.03 * (self.setor - 1))
        a = math.radians(ang)
        self.tiros_ini.append(Projetil(x, y, math.cos(a) * vel, math.sin(a) * vel, 1, raio, self.rec.orbs[cor],
                                       False, "orb"))

    def spawn_inimigo(self, tipo, x=None, y=-50, **kw):
        if x is None:
            x = random.uniform(80, LARGURA - 80)
        e = Inimigo(tipo, x, y, self.setor, self.rec, **kw)
        self.inimigos.append(e)
        return e

    def spawn_asteroide(self, tam=None, x=None, y=None, vx=None, vy=None, tipo=None):
        if tam is None:
            tam = random.choice([3, 3, 2, 2, 1])
        if x is None:
            x = random.uniform(60, LARGURA - 60)
        if y is None:
            y = random.uniform(-120, -50)
        if vx is None:
            vx = random.uniform(-0.8, 0.8)
        if vy is None:
            vy = random.uniform(1.6, 3.0) + 0.12 * self.setor + (3 - tam) * 0.4
        a = Asteroide(tam, x, y, vx, vy, self.setor, self.rec, tipo)
        self.asteroides.append(a)
        return a

    def alvos(self):
        lista = [e for e in self.inimigos if e.vivo and e.y > -30]
        if self.chefe and self.chefe.atingivel():
            lista.append(self.chefe)
        return lista

    def alvo_proximo(self, x, y):
        melhor, md = None, 1e12
        for e in self.alvos():
            d = (e.x - x) ** 2 + (e.y - y) ** 2
            if d < md:
                melhor, md = e, d
        if melhor is None:
            for a in self.asteroides:
                if a.vivo and a.y > 0:
                    d = (a.x - x) ** 2 + (a.y - y) ** 2
                    if d < md:
                        melhor, md = a, d
        return melhor

    def ganhar_pontos(self, base, x=None, y=None):
        val = base * multiplicador_combo(self.combo)
        self.pontos += val
        if x is not None and SAVE["config"].get("numeros", True):
            self.fx.texto(x, y - 10, f"+{int(val)}", (255, 235, 140) if val > base else (200, 210, 230), 14, 35)

    # ---------- diretor de ondas ----------
    def iniciar_alerta(self):
        self.estado = "alerta"
        self.timer_estado = 210
        self.banner = Banner("ALERTA", "NAVE-MÃE INIMIGA SE APROXIMANDO", VERMELHO, 200, 64)

    def evento_spawn(self):
        s = self.setor
        opcoes = [("aster", 30), ("aster_grupo", 10), ("caca", 22), ("formacao", 14)]
        if s >= 2 or self.frame > 60 * 35:
            opcoes += [("kamikaze", 10), ("atirador", 9)]
        if s >= 3 or self.frame > 60 * 80:
            opcoes += [("tanque", 5 + s)]
        total = sum(p for _, p in opcoes)
        r = random.uniform(0, total)
        ev = opcoes[0][0]
        for nome, peso in opcoes:
            r -= peso
            if r <= 0:
                ev = nome
                break
        if ev == "aster":
            self.spawn_asteroide()
        elif ev == "aster_grupo":
            x = random.uniform(150, LARGURA - 150)
            for i in range(random.randint(3, 5)):
                self.spawn_asteroide(random.choice([1, 2]), x + random.uniform(-120, 120), -60 - i * 40)
        elif ev == "caca":
            self.spawn_inimigo("caca")
        elif ev == "formacao":
            x = random.uniform(220, LARGURA - 220)
            if random.random() < 0.5:
                for i in range(-2, 3):
                    self.spawn_inimigo("caca", x + i * 55, -50 - abs(i) * 40, amp=0)
            else:
                amp = random.uniform(80, 180)
                for i in range(5):
                    self.fila.append([i * 14, lambda x=x, amp=amp: self.spawn_inimigo("caca", x, -50, amp=amp)])
        elif ev == "kamikaze":
            for i in range(random.randint(2, 3)):
                self.fila.append([i * 20, lambda: self.spawn_inimigo("kamikaze")])
        elif ev == "atirador":
            self.spawn_inimigo("atirador")
        elif ev == "tanque":
            self.spawn_inimigo("tanque", random.uniform(150, LARGURA - 150), -70)

    def atualizar_diretor(self):
        if self.estado == "jogando":
            if self.modo == 0:
                self.spawn_timer -= 1
                ativos = len(self.inimigos) + len(self.asteroides)
                if self.spawn_timer <= 0 and ativos < 7 + self.setor:
                    self.evento_spawn()
                    self.spawn_timer = max(38, 100 - 6 * self.setor) + random.randint(-15, 15)
                if self.progresso >= self.meta:
                    self.iniciar_alerta()
                if random.random() < 0.0012:
                    self.itens.append(Item(item_aleatorio(), random.uniform(60, LARGURA - 60), -30, 0, 1))
        elif self.estado == "alerta":
            self.timer_estado -= 1
            if self.timer_estado in (200, 140, 80):
                AUDIO.tocar("alerta")
            if self.timer_estado <= 0 and (len(self.inimigos) == 0 or self.timer_estado < -240):
                self.chefe = Chefe(self.nivel_chefe, self.rec)
                self.dano_no_chefe = False
                self.estado = "chefe"
                self.t_suprimento = 0
        elif self.estado == "chefe":
            self.t_suprimento += 1
            if self.t_suprimento >= 600:
                self.t_suprimento = 0
                tipo = random.choice(["energia", "energia", "arma", "escudo", "bomba"])
                self.itens.append(Item(tipo, random.uniform(100, LARGURA - 100), -30, 0, 1))
        elif self.estado == "vitoria":
            self.timer_estado -= 1
            if self.timer_estado == 60:
                for it in self.itens:
                    it.atraido = True
            if self.timer_estado <= 0:
                self.pos_chefe()
        elif self.estado == "morte":
            self.timer_estado -= 1
            if self.timer_estado <= 0:
                self.fim = True

    def pos_chefe(self):
        fundo_tela = CANVAS.copy()
        tela_perks(self, fundo_tela)
        tela_loja(self, fundo_tela)
        self.setor += 1
        self.nivel_chefe += 1
        max_stat("setor_max", self.setor)
        self.progresso = 0
        self.meta = self.calc_meta()
        self.fundo.definir_setor(self.setor)
        self.fundo.warp = 150
        self.jog.energia = min(100.0, self.jog.energia + 40)
        self.jog.inv = max(self.jog.inv, 120)
        self.itens = []
        self.tiros_ini = []
        self.banner = Banner(f"SETOR {self.setor}", nome_setor(self.setor), CIANO, 170)
        AUDIO.tocar("especial", 0.6)
        if self.modo == 1:
            self.iniciar_alerta()
            self.timer_estado = 260
        else:
            self.estado = "jogando"
            self.spawn_timer = 200

    # ---------- dano ----------
    def causar_dano(self, alvo, dano, x, y, especial=False):
        j = self.jog
        crit = random.random() < j.crit
        if crit:
            dano *= 2
            self.fx.texto(x, y - 18, "CRÍTICO!", (255, 240, 120), 15, 30)
        alvo.hp -= dano
        alvo.flash = 4
        if self.especial_ativo() is None:
            j.especial = min(100.0, j.especial + dano * 0.35 * j.mult_carga)
        if isinstance(alvo, Chefe):
            if alvo.hp <= 0 and alvo.estado == "combate":
                self.matar_chefe(alvo)
            return
        if alvo.hp <= 0 and not alvo.morto:
            alvo.morto = True
            alvo.vivo = False
            if isinstance(alvo, Asteroide):
                self.destruir_asteroide(alvo)
            else:
                self.destruir_inimigo(alvo)

    def registrar_abate(self, x, y, base, peso):
        self.combo += 1
        self.combo_timer = 150
        if self.combo > self.combo_max:
            self.combo_max = self.combo
            max_stat("combo_max", self.combo)
        self.ganhar_pontos(base, x, y)
        if self.estado == "jogando":
            self.progresso += peso
        if self.especial_ativo() is None:
            self.jog.especial = min(100.0, self.jog.especial + 2 * self.jog.mult_carga)

    def soltar_drops(self, x, y, cristais, chance_item, chance_celula=0.12):
        for _ in range(cristais):
            self.itens.append(Item("cristal", x + random.uniform(-10, 10), y + random.uniform(-10, 10)))
        if random.random() < chance_celula:
            self.itens.append(Item("celula", x, y))
        if random.random() < chance_item * self.jog.sorte:
            self.itens.append(Item(item_aleatorio(), x, y, random.uniform(-1, 1), -2))
        if len(self.itens) > 120:
            del self.itens[:len(self.itens) - 120]

    def destruir_inimigo(self, e):
        escala = 1.6 if e.tipo == "tanque" else 1.0
        self.fx.explosao(e.x, e.y, escala, (255, 120, 60))
        AUDIO.tocar("explosao", 0.7, 35)
        tremer(5 if e.tipo == "tanque" else 2.5)
        self.abates += 1
        somar_stat("abates")
        self.registrar_abate(e.x, e.y, e.pontos, e.peso)
        self.soltar_drops(e.x, e.y, random.randint(e.cred, e.cred + 1), 0.07 if e.tipo != "tanque" else 0.4)

    def destruir_asteroide(self, a):
        self.fx.explosao(a.x, a.y, 0.6 + 0.25 * a.tam, a.cor)
        AUDIO.tocar("explosao", 0.5, 35)
        self.asteroides_dest += 1
        somar_stat("asteroides")
        self.registrar_abate(a.x, a.y, a.pontos, a.peso)
        if a.tam > 1:
            for lado in (-1, 1):
                ang = math.atan2(a.vy, a.vx) + lado * random.uniform(0.4, 0.8)
                v = math.hypot(a.vx, a.vy) * 1.15
                self.spawn_asteroide(a.tam - 1, a.x + lado * 8, a.y, math.cos(ang) * v, math.sin(ang) * v, a.tipo)
        self.soltar_drops(a.x, a.y, 1 if random.random() < 0.3 else 0, 0.04 if a.tam == 3 else 0.0, 0.06)

    def matar_chefe(self, c):
        c.estado = "morrendo"
        c.morte_t = 0
        c.lasers = []
        AUDIO.tocar("explosao_g")
        tremer(10)
        for t in self.tiros_ini:
            self.fx.brilho(t.x, t.y, (255, 220, 120), 4, 14)
        self.tiros_ini = []

    def finalizar_chefe(self, c):
        self.fx.explosao(c.x, c.y, 4.0, (200, 90, 255))
        self.fx.flash(c.x, c.y, 320, (255, 230, 255), 22)
        AUDIO.tocar("explosao_g")
        tremer(22)
        self.chefes += 1
        SAVE["chefes_derrotados"] = int(SAVE["chefes_derrotados"]) + 1
        if not self.dano_no_chefe:
            somar_stat("chefes_sem_dano")
            self.fx.texto(c.x, c.y + 70, "SEM DANO!  +300", AMARELO, 22, 90)
            self.pontos += 300
        if self.modo == 1:
            max_stat("boss_rush_max", self.chefes)
        self.combo += 5
        self.combo_timer = 150
        self.ganhar_pontos(500 + 150 * (c.nivel - 1), c.x, c.y)
        for _ in range(12 + 2 * c.nivel):
            self.itens.append(Item("cristal", c.x + random.uniform(-50, 50), c.y + random.uniform(-40, 40),
                                   random.uniform(-4, 4), random.uniform(-5, 0)))
        for _ in range(4 + c.nivel // 2):
            self.itens.append(Item("cristal_g", c.x + random.uniform(-40, 40), c.y, random.uniform(-4, 4),
                                   random.uniform(-5, -1)))
        for _ in range(2):
            self.itens.append(Item(item_aleatorio(), c.x + random.uniform(-40, 40), c.y, random.uniform(-2, 2), -3))
        self.chefe = None
        self.estado = "vitoria"
        self.timer_estado = 200
        self.banner = Banner("SETOR CONCLUÍDO", c.nome + " DESTRUÍDO", AMARELO, 180)
        self.conquistas_partida += verificar_conquistas()

    def mudanca_fase(self, c):
        AUDIO.tocar("fase")
        tremer(10)
        self.fx.anel(c.x, c.y, 380, (255, 80, 120), 6, 30)
        for t in self.tiros_ini:
            self.fx.brilho(t.x, t.y, (255, 200, 120), 4, 12)
        self.tiros_ini = []
        self.banner = Banner("FASE 2" if c.fase == 2 else "FÚRIA", c.nome, (255, 90, 120), 110, 48)

    def dano_jogador(self):
        j = self.jog
        if j.invulneravel() or self.fortaleza > 0 or self.estado in ("morte",) or j.morto:
            return
        if self.chefe:
            self.dano_no_chefe = True
        if j.escudo:
            j.escudo = False
            j.inv = 70
            AUDIO.tocar("escudo")
            self.fx.anel(j.x, j.y, 90, CIANO, 4, 20)
            self.limpar_tiros_perto(130)
            return
        j.vidas -= 1
        self.combo = 0
        j.nivel_arma = max(1, j.nivel_arma - 1)
        j.inv = 150
        AUDIO.tocar("dano")
        tremer(14)
        self.vinheta_dano = 30
        self.fx.explosao(j.x, j.y, 1.0, (255, 90, 60))
        self.limpar_tiros_perto(170)
        if j.vidas <= 0:
            j.vidas = 0
            j.morto = True
            self.estado = "morte"
            self.timer_estado = 150
            self.fx.explosao(j.x, j.y, 3.0, j.cfg["cor"])
            self.fx.flash(j.x, j.y, 260, BRANCO, 25)
            AUDIO.tocar("explosao_g")
            tremer(24)

    def limpar_tiros_perto(self, raio):
        j = self.jog
        for t in self.tiros_ini:
            if (t.x - j.x) ** 2 + (t.y - j.y) ** 2 < raio * raio:
                t.vivo = False
                self.fx.brilho(t.x, t.y, (180, 220, 255), 4, 10)

    # ---------- ações do jogador ----------
    def atirar(self):
        j = self.jog
        sc = self.sobrecarga > 0
        dano = 1.0 * j.mult_dano * self.mult_setor()
        perf = j.perfurante or sc
        padroes = {
            1: [(0, 0)], 2: [(-9, 0), (9, 0)], 3: [(-12, -4), (0, 0), (12, 4)],
            4: [(-16, -6), (-6, 0), (6, 0), (16, 6)], 5: [(-18, -10), (-9, -4), (0, 0), (9, 4), (18, 10)],
            6: [(-21, -14), (-13, -7), (-5, 0), (5, 0), (13, 7), (21, 14)],
        }
        for dx, ang in padroes[j.nivel_arma]:
            a = math.radians(-90 + ang)
            self.tiros.append(Projetil(j.x + dx, j.y - j.h * 0.4, math.cos(a) * 15, math.sin(a) * 15, dano, 6,
                                       self.rec.laser_dir(j.idx, -90 + ang), perf))
        for dx, dy in j.pos_drones():
            self.tiros.append(Projetil(dx, dy - 10, 0, -14, dano * 0.7, 5, self.rec.drone_laser, perf))
        self.fx.brilho(j.x, j.y - j.h * 0.45, j.cfg["cor"], 9, 5)
        self.som_laser += 1
        if self.som_laser % (2 if sc else 1) == 0:
            AUDIO.tocar("laser" if j.idx % 2 == 0 else "laser2", 0.55, 45)
        j.cooldown = j.cad_frames(sc)

    def lancar_missil(self, x, y, ang, dano):
        a = math.radians(ang)
        self.tiros.append(Projetil(x, y, math.cos(a) * 5, math.sin(a) * 5, dano, 9, None, False, "missil",
                                   False, 200))

    def usar_bomba(self):
        j = self.jog
        if j.bombas <= 0 or j.morto:
            AUDIO.tocar("erro")
            return
        j.bombas -= 1
        somar_stat("bombas_usadas")
        AUDIO.tocar("bomba")
        tremer(18)
        self.fx.flash(j.x, j.y, 300, (255, 200, 120), 20)
        self.fx.anel(j.x, j.y, 900, (255, 160, 60), 8, 35)
        for t in self.tiros_ini:
            self.fx.brilho(t.x, t.y, (255, 200, 120), 5, 14)
        self.tiros_ini = []
        dano = 22 * self.mult_setor() * j.mult_dano
        for e in list(self.inimigos) + list(self.asteroides):
            if e.vivo and e.y > -40:
                self.causar_dano(e, dano, e.x, e.y)
        if self.chefe and self.chefe.atingivel():
            self.causar_dano(self.chefe, dano * 1.6, self.chefe.x, self.chefe.y)
            self.fx.texto(self.chefe.x, self.chefe.y + 60, f"-{int(dano * 1.6)}", LARANJA, 24, 60)
        j.inv = max(j.inv, 60)

    def esquivar(self, dx, dy):
        j = self.jog
        if j.dash_cd > 0 or j.dash_t > 0 or j.morto:
            return
        if dx == 0 and dy == 0:
            dy = -1
        n = math.hypot(dx, dy)
        j.dash_dx, j.dash_dy = dx / n, dy / n
        j.dash_t = 10
        j.dash_cd = j.dash_cd_max
        j.inv = max(j.inv, 16)
        somar_stat("esquivas")
        AUDIO.tocar("dash", 0.8)
        self.fx.brilhos(j.x, j.y, j.cor_rastro, 8, 2.5, 7, 18)

    def especial_ativo(self):
        if self.sobrecarga > 0:
            return "sobrecarga"
        if self.raio_solar > 0:
            return "raio"
        if self.buraco and self.buraco.ativo():
            return "buraco"
        if self.tempo_lento > 0:
            return "tempo"
        if self.drones > 0:
            return "drones"
        if self.fortaleza > 0:
            return "fortaleza"
        if self.misseis_fila > 0:
            return "misseis"
        if self.tempestade:
            return "tempestade"
        if self.nova is not None:
            return "nova"
        return None

    def usar_especial(self):
        j = self.jog
        if j.morto or j.especial < 100 or self.especial_ativo() is not None:
            if j.especial < 100:
                AUDIO.tocar("erro", 0.6, 150)
            return
        j.especial = 0
        self.especiais_usados += 1
        somar_stat("especiais")
        AUDIO.tocar("especial")
        tremer(8)
        cor = j.cfg["cor"]
        self.fx.flash(j.x, j.y, 140, cor, 18)
        self.fx.anel(j.x, j.y, 200, cor, 5, 25)
        self.fx.texto(j.x, j.y - 60, j.cfg["esp_nome"], cor, 22, 70)
        esp = j.cfg["esp"]
        if esp == "sobrecarga":
            self.sobrecarga = 360
        elif esp == "misseis":
            self.misseis_fila = 18
        elif esp == "tempo":
            self.tempo_lento = 420
        elif esp == "raio":
            self.raio_solar = 210
        elif esp == "buraco":
            self.buraco = BuracoNegro(j.x, max(150, j.y - 280))
        elif esp == "tempestade":
            self.tempestade = [0, 14, 28]
        elif esp == "drones":
            self.drones = 600
        elif esp == "fortaleza":
            self.fortaleza = 420
        elif esp == "nova":
            self.nova = [j.x, j.y, 0.0]
            dano = 34 * self.mult_setor() * j.mult_dano
            for t in self.tiros_ini:
                self.fx.brilho(t.x, t.y, (220, 255, 160), 5, 16)
            self.tiros_ini = []
            for e in list(self.inimigos) + list(self.asteroides):
                if e.vivo:
                    self.causar_dano(e, dano, e.x, e.y, True)
            if self.chefe and self.chefe.atingivel():
                self.causar_dano(self.chefe, dano * 1.4, self.chefe.x, self.chefe.y, True)
                self.fx.texto(self.chefe.x, self.chefe.y + 60, f"-{int(dano * 1.4)}", (220, 255, 160), 26, 70)
            j.inv = max(j.inv, 90)
            tremer(20)

    def atualizar_especiais(self):
        j = self.jog
        if self.sobrecarga > 0:
            self.sobrecarga -= 1
        if self.tempo_lento > 0:
            self.tempo_lento -= 1
        if self.fortaleza > 0:
            self.fortaleza -= 1
            for t in self.tiros_ini:
                if (t.x - j.x) ** 2 + (t.y - j.y) ** 2 < 72 * 72:
                    t.vivo = False
                    ang = math.atan2(-abs(t.vy) - 3, -t.vx * 0.5)
                    self.tiros.append(Projetil(t.x, t.y, math.cos(ang) * 12, math.sin(ang) * 12,
                                               3 * j.mult_dano * self.mult_setor(), 6,
                                               self.rec.rot("refl", self.rec.refletido, -90 - math.degrees(ang)),
                                               True))
                    self.fx.brilho(t.x, t.y, CIANO, 6, 10)
        if self.misseis_fila > 0:
            self.t_misseis_fila -= 1
            if self.t_misseis_fila <= 0:
                lado = -1 if self.misseis_fila % 2 else 1
                self.lancar_missil(j.x + lado * 20, j.y, -90 + lado * random.uniform(35, 80),
                                   4.5 * j.mult_dano * self.mult_setor())
                AUDIO.tocar("missil", 0.7, 40)
                self.misseis_fila -= 1
                self.t_misseis_fila = 3
        if self.tempestade:
            self.tempestade = [t - 1 for t in self.tempestade]
            while self.tempestade and self.tempestade[0] <= 0:
                onda = 3 - len(self.tempestade)
                self.tempestade.pop(0)
                cor = j.cfg["cor"]
                for i in range(24):
                    ang = i * 15 + onda * 7.5
                    a = math.radians(ang)
                    self.tiros.append(Projetil(j.x, j.y, math.cos(a) * 9, math.sin(a) * 9,
                                               3.5 * j.mult_dano * self.mult_setor(), 12,
                                               self.rec.lamina(cor, ang), True, "lamina", True, 160))
                AUDIO.tocar("dash", 1.0)
        if self.drones > 0:
            self.drones -= 1
            if self.drones % 14 == 0:
                for k, (dx, dy) in enumerate(self.pos_drones_especial()):
                    alvo = self.alvo_proximo(dx, dy)
                    ang = math.degrees(math.atan2(alvo.y - dy, alvo.x - dx)) if alvo else -90
                    a = math.radians(ang)
                    self.tiros.append(Projetil(dx, dy, math.cos(a) * 13, math.sin(a) * 13,
                                               0.9 * j.mult_dano * self.mult_setor(), 5,
                                               self.rec.rot("dl", self.rec.drone_laser, -90 - ang), False))
        if self.raio_solar > 0:
            self.raio_solar -= 1
            dano = 0.45 * j.mult_dano * self.mult_setor()
            for e in list(self.inimigos) + list(self.asteroides):
                if e.vivo and abs(e.x - j.x) < 30 + e.raio and e.y < j.y:
                    self.causar_dano(e, dano, e.x, e.y)
                    if self.frame % 4 == 0:
                        self.fx.faiscas(e.x, e.y + e.raio * 0.5, (255, 220, 120), 2, 5, 12)
            c = self.chefe
            if c and c.atingivel() and abs(c.x - j.x) < c.a + 30:
                self.causar_dano(c, dano, c.x, c.y)
                if self.frame % 3 == 0:
                    self.fx.faiscas(j.x, c.y + c.b * 0.6, (255, 220, 120), 3, 6, 14)
            for t in self.tiros_ini:
                if abs(t.x - j.x) < 30 and t.y < j.y:
                    t.vivo = False
            if self.frame % 10 == 0:
                tremer(2.5)
        if self.buraco:
            b = self.buraco
            b.t += 1
            f = b.forca()
            if f > 0:
                for e in list(self.inimigos) + list(self.asteroides):
                    if not e.vivo:
                        continue
                    dx, dy = b.x - e.x, b.y - e.y
                    d = math.hypot(dx, dy) or 1
                    if d < b.raio:
                        puxar = (2.4 * (1 - d / b.raio) + 0.6) * f
                        e.x += dx / d * puxar
                        e.y += dy / d * puxar
                        if isinstance(e, Inimigo):
                            e.x0 += dx / d * puxar
                        if d < 75:
                            self.causar_dano(e, 0.4 * j.mult_dano * self.mult_setor() * f, e.x, e.y)
                for t in self.tiros_ini:
                    dx, dy = b.x - t.x, b.y - t.y
                    d = math.hypot(dx, dy) or 1
                    if d < 230:
                        t.vx += dx / d * 0.9 * f
                        t.vy += dy / d * 0.9 * f
                    if d < 30:
                        t.vivo = False
                c = self.chefe
                if c and c.atingivel() and math.hypot(c.x - b.x, c.y - b.y) < 170:
                    self.causar_dano(c, 0.3 * j.mult_dano * self.mult_setor() * f, c.x, c.y)
            if not b.ativo():
                self.fx.anel(b.x, b.y, 160, (200, 140, 255), 4, 20)
                self.buraco = None
        if self.nova is not None:
            self.nova[2] += 32
            if self.nova[2] > 1500:
                self.nova = None
        # perks passivos
        if j.misseis_lvl and not j.morto:
            j.t_misseis += 1
            if j.t_misseis >= max(45, 120 - 25 * j.misseis_lvl):
                j.t_misseis = 0
                if self.alvos() or self.asteroides:
                    for k in range(j.misseis_lvl):
                        lado = -1 if k % 2 == 0 else 1
                        self.lancar_missil(j.x + lado * 18, j.y, -90 + lado * 50, 2.5 * j.mult_dano * self.mult_setor())
        if j.escudo_gen and not j.escudo and not j.morto:
            j.t_escudo += 1
            if j.t_escudo >= 1500 // j.escudo_gen:
                j.t_escudo = 0
                j.escudo = True
                AUDIO.tocar("escudo", 0.7)
                self.fx.anel(j.x, j.y, 60, CIANO, 3, 18)

    def pos_drones_especial(self):
        j = self.jog
        return [(j.x + math.cos(self.frame * 0.06 + k * math.pi / 2) * 66,
                 j.y + math.sin(self.frame * 0.06 + k * math.pi / 2) * 66) for k in range(4)]

    # ---------- itens ----------
    def coletar(self, it):
        j = self.jog
        t = it.tipo
        if t == "cristal":
            self.creditos += 2
            self.creditos_coletados += 2
            AUDIO.tocar("moeda", 0.6, 40)
            return
        if t == "cristal_g":
            self.creditos += 10
            self.creditos_coletados += 10
            AUDIO.tocar("moeda", 0.9, 40)
            return
        if t == "celula":
            j.energia = min(100.0, j.energia + 8)
            AUDIO.tocar("moeda", 0.4, 60)
            return
        cor, _, rotulo = ITENS[t]
        AUDIO.tocar("powerup")
        if t == "arma":
            if j.nivel_arma < 6:
                j.nivel_arma += 1
                rotulo = f"ARMA NV {j.nivel_arma}"
            else:
                self.ganhar_pontos(100)
                rotulo = "ARMA MÁX  +100"
        elif t == "escudo":
            j.escudo = True
        elif t == "vida":
            if j.vidas < j.vidas_max:
                j.vidas += 1
                AUDIO.tocar("vida")
            else:
                self.ganhar_pontos(150)
                rotulo = "VIDA CHEIA  +150"
        elif t == "energia":
            j.energia = min(100.0, j.energia + 35)
        elif t == "bomba":
            j.bombas = min(9, j.bombas + 1)
        elif t == "resgate":
            self.ganhar_pontos(150)
            j.energia = min(100.0, j.energia + 20)
            self.creditos += 6
            self.creditos_coletados += 6
            rotulo = "RESGATE  +150"
        self.fx.texto(it.x, it.y - 20, rotulo, cor, 17, 55)
        self.fx.anel(it.x, it.y, 45, cor, 3, 15)

    # ---------- atualização principal ----------
    def atualizar_jogador(self, teclas):
        j = self.jog
        if j.morto:
            return
        dx = (1 if (teclas[pygame.K_d] or teclas[pygame.K_RIGHT]) else 0) - \
             (1 if (teclas[pygame.K_a] or teclas[pygame.K_LEFT]) else 0)
        dy = (1 if (teclas[pygame.K_s] or teclas[pygame.K_DOWN]) else 0) - \
             (1 if (teclas[pygame.K_w] or teclas[pygame.K_UP]) else 0)
        self._dir = (dx, dy)
        if dx and dy:
            dx *= 0.7071
            dy *= 0.7071
        if j.dash_t > 0:
            j.dash_t -= 1
            j.x += j.dash_dx * 19
            j.y += j.dash_dy * 19
            j.rastros.append([j.x, j.y, 12])
            j.vx, j.vy = j.dash_dx * j.vel, j.dash_dy * j.vel
        else:
            j.vx += (dx * j.vel - j.vx) * 0.35
            j.vy += (dy * j.vel - j.vy) * 0.35
            j.x += j.vx
            j.y += j.vy
        j.x = clamp(j.x, 32, LARGURA - 32)
        j.y = clamp(j.y, ALTURA * 0.22, ALTURA - 40)
        j.inclinacao += (clamp(-j.vx * 1.4, -12, 12) - j.inclinacao) * 0.2
        for r in j.rastros:
            r[2] -= 1
        j.rastros = [r for r in j.rastros if r[2] > 0]
        if j.dash_cd > 0:
            j.dash_cd -= 1
        if j.inv > 0:
            j.inv -= 1
        if random.random() < 0.85:
            self.fx.brilho(j.x + random.uniform(-6, 6), j.y + j.h * 0.45, j.cor_rastro, random.randint(4, 7), 14,
                           random.uniform(-0.3, 0.3), random.uniform(2.5, 4.0))
        if self.estado not in ("vitoria",):
            j.energia -= j.dreno
        j.energia = min(100.0, j.energia + 0.012 * j.regen)
        if j.energia <= 0:
            j.energia = 0
            self.fx.texto(j.x, j.y - 50, "PANE NO REATOR!", VERMELHO, 20, 70)
            j.inv = 0
            j.escudo = False
            self.dano_jogador()
            j.energia = 60.0
        if j.energia < 20:
            self.alerta_energia += 1
            if self.alerta_energia % 70 == 1:
                AUDIO.tocar("erro", 0.5)
        else:
            self.alerta_energia = 0
        atirando = teclas[pygame.K_SPACE] or teclas[pygame.K_j] or SAVE["config"].get("auto_tiro")
        if j.cooldown > 0:
            j.cooldown -= 1
        if atirando and j.cooldown <= 0:
            self.atirar()

    def atualizar(self, teclas):
        self.frame += 1
        ts = self.ts()
        j = self.jog
        if self.estado != "morte":
            self.atualizar_jogador(teclas)
        self.atualizar_especiais()
        self.atualizar_diretor()

        for f in self.fila:
            f[0] -= 1
        prontos = [f for f in self.fila if f[0] <= 0]
        self.fila = [f for f in self.fila if f[0] > 0]
        for f in prontos:
            f[1]()

        for e in self.inimigos:
            e.atualizar(self, ts)
        for a in self.asteroides:
            a.atualizar(self, ts)
        c = self.chefe
        if c:
            c.atualizar(self, ts)
            if c.estado == "morrendo" and c.morte_t >= 120:
                self.finalizar_chefe(c)

        # projéteis do jogador
        for t in self.tiros:
            t.t += 1
            if t.tipo == "missil":
                if t.t > 8:
                    alvo = self.alvo_proximo(t.x, t.y)
                    atual = math.atan2(t.vy, t.vx)
                    desejado = math.atan2(alvo.y - t.y, alvo.x - t.x) if alvo else -math.pi / 2
                    dif = (desejado - atual + math.pi) % math.tau - math.pi
                    atual += clamp(dif, -0.14, 0.14)
                    v = min(13.0, math.hypot(t.vx, t.vy) + 0.45)
                    t.vx, t.vy = math.cos(atual) * v, math.sin(atual) * v
                self.fx.brilho(t.x - t.vx * 0.8, t.y - t.vy * 0.8, (255, 160, 60), 5, 9)
            t.x += t.vx
            t.y += t.vy
            t.vida -= 1
            if t.fora() or t.vida <= 0:
                t.vivo = False
        # projéteis inimigos
        for t in self.tiros_ini:
            t.x += t.vx * ts
            t.y += t.vy * ts
            if t.fora():
                t.vivo = False

        self.colisoes()

        for it in self.itens:
            it.atualizar(self)
            if it.vivo and not j.morto and (it.x - j.x) ** 2 + (it.y - j.y) ** 2 < (26 + it.raio) ** 2:
                it.vivo = False
                self.coletar(it)

        self.inimigos = [e for e in self.inimigos if e.vivo]
        self.asteroides = [a for a in self.asteroides if a.vivo]
        self.tiros = [t for t in self.tiros if t.vivo]
        self.tiros_ini = [t for t in self.tiros_ini if t.vivo]
        self.itens = [i for i in self.itens if i.vivo]

        if self.combo_timer > 0:
            self.combo_timer -= 1
            if self.combo_timer == 0:
                self.combo = 0
        if self.pontos >= self.proxima_vida:
            self.proxima_vida += 7500
            if j.vidas < j.vidas_max:
                j.vidas += 1
                self.fx.texto(j.x, j.y - 50, "VIDA EXTRA!", VERDE, 22, 80)
            else:
                j.bombas = min(9, j.bombas + 1)
                self.fx.texto(j.x, j.y - 50, "BOMBA EXTRA!", LARANJA, 22, 80)
            AUDIO.tocar("vida")
        self.pontos_exib += (self.pontos - self.pontos_exib) * 0.15
        if self.vinheta_dano > 0:
            self.vinheta_dano -= 1
        if self.dica > 0:
            self.dica -= 1

        self.fx.atualizar()
        self.fundo.atualizar(ts)

        if self.frame % 60 == 0:
            if self.pontos > SAVE["recorde"]:
                SAVE["recorde"] = int(self.pontos)
            max_stat("setor_max", self.setor)
            max_stat("perks_max", j.total_perks())
            self.conquistas_partida += verificar_conquistas()

    def colisoes(self):
        j = self.jog
        alvos = [e for e in self.inimigos if e.vivo] + [a for a in self.asteroides if a.vivo]
        c = self.chefe
        for t in self.tiros:
            if not t.vivo:
                continue
            for a in alvos:
                if not a.vivo:
                    continue
                rr = a.raio + t.raio
                dx = a.x - t.x
                if dx > rr or dx < -rr:
                    continue
                dy = a.y - t.y
                if dx * dx + dy * dy < rr * rr:
                    if t.alvos is not None:
                        if id(a) in t.alvos:
                            continue
                        t.alvos.add(id(a))
                    else:
                        t.vivo = False
                    self.causar_dano(a, t.dano, t.x, t.y)
                    AUDIO.tocar("hit", 0.5, 30)
                    self.fx.faiscas(t.x, t.y, a.cor if isinstance(a, Asteroide) else (255, 200, 150), 2, 4, 10)
                    if t.tipo == "missil":
                        self.fx.explosao(t.x, t.y, 0.5, (255, 160, 60))
                    if not t.vivo:
                        break
            if t.vivo and c and c.atingivel() and c.contem(t.x, t.y, t.raio):
                if t.alvos is not None:
                    if id(c) not in t.alvos:
                        t.alvos.add(id(c))
                        self.causar_dano(c, t.dano, t.x, t.y)
                else:
                    t.vivo = False
                    self.causar_dano(c, t.dano, t.x, t.y)
                self.fx.faiscas(t.x, t.y, (255, 220, 150), 2, 4, 10)
                AUDIO.tocar("hit", 0.4, 40)
                if t.tipo == "missil":
                    self.fx.explosao(t.x, t.y, 0.5, (255, 160, 60))
            elif t.vivo and c and c.estado == "combate" and c.inv > 0 and c.contem(t.x, t.y, t.raio):
                t.vivo = False
                self.fx.brilho(t.x, t.y, (180, 180, 255), 5, 8)

        if j.morto:
            return
        # projéteis inimigos x jogador
        rj = j.raio
        for t in self.tiros_ini:
            if not t.vivo:
                continue
            rr = rj + t.raio * 0.8
            dx = t.x - j.x
            dy = t.y - j.y
            if dx * dx + dy * dy < rr * rr:
                if j.invulneravel() or self.fortaleza > 0:
                    continue
                t.vivo = False
                self.dano_jogador()
        # corpos x jogador
        for e in self.inimigos:
            if e.vivo and (e.x - j.x) ** 2 + (e.y - j.y) ** 2 < (e.raio * 0.8 + rj + 6) ** 2:
                if not j.invulneravel() and self.fortaleza <= 0:
                    self.dano_jogador()
                    self.causar_dano(e, 999, e.x, e.y)
                elif self.fortaleza > 0 or j.dash_t > 0:
                    self.causar_dano(e, 2, e.x, e.y)
        for a in self.asteroides:
            if a.vivo and (a.x - j.x) ** 2 + (a.y - j.y) ** 2 < (a.raio * 0.85 + rj + 4) ** 2:
                if not j.invulneravel() and self.fortaleza <= 0:
                    self.dano_jogador()
                    self.causar_dano(a, 999, a.x, a.y)
        if c and c.estado == "combate":
            for lx, aviso, ativo, _ in c.lasers:
                if aviso <= 0 and abs(lx - j.x) < 22 + rj and j.y > c.y:
                    self.dano_jogador()
            if c.contem(j.x, j.y, rj):
                self.dano_jogador()

    # ---------- desenho ----------
    def desenhar(self):
        s = CANVAS
        j = self.jog
        self.fundo.desenhar(s)
        if self.buraco:
            self.buraco.desenhar(s, self.frame)
        for it in self.itens:
            it.desenhar(s)
        for a in self.asteroides:
            a.desenhar(s, self.frame)
        for e in self.inimigos:
            e.desenhar(s, self.frame)
        if self.chefe:
            self.chefe.desenhar(s, self.frame)
        for t in self.tiros:
            t.desenhar(s, self.rec)
        if self.raio_solar > 0 and not j.morto:
            f = min(1.0, self.raio_solar / 15)
            topo = 0
            base = int(j.y - j.h * 0.4)
            for larg, cor in ((70, (70, 40, 0)), (44, (160, 100, 20)), (22, (255, 220, 120)), (8, (255, 255, 230))):
                lw = int(larg * f * (0.9 + 0.1 * math.sin(self.frame * 0.8)))
                if lw > 0:
                    s.fill(cor, (int(j.x) - lw // 2, topo, lw, base - topo), special_flags=pygame.BLEND_ADD)
            desenhar_glow(s, j.x, base, 40, (255, 200, 80))
        j.desenhar(s, self)
        if self.drones > 0 and not j.morto:
            for dx, dy in self.pos_drones_especial():
                desenhar_glow(s, dx, dy, 14, (0, 160, 140))
                desenhar_diamante(s, dx, dy, 8, (0, 255, 220), BRANCO)
        if self.fortaleza > 0 and not j.morto:
            r = 72 + int(3 * math.sin(self.frame * 0.25))
            alerta = self.fortaleza < 90 and self.frame % 10 < 5
            cor = (255, 160, 60) if not alerta else (120, 60, 20)
            desenhar_glow(s, j.x, j.y, r + 10, escurecer(cor, 0.25))
            pygame.draw.circle(s, cor, (int(j.x), int(j.y)), r, 3)
            pygame.draw.circle(s, misturar(cor, BRANCO, 0.5), (int(j.x), int(j.y)), r - 6, 1)
        for t in self.tiros_ini:
            t.desenhar(s, self.rec)
        self.fx.desenhar(s)
        if self.nova is not None:
            x, y, r = self.nova
            f = max(0.0, 1 - r / 1500)
            pygame.draw.circle(s, escurecer((220, 255, 160), f), (int(x), int(y)), int(r), max(2, int(14 * f)))
            pygame.draw.circle(s, escurecer((255, 255, 255), f), (int(x), int(y)), int(r * 0.92), max(1, int(5 * f)))
        if self.tempo_lento > 0:
            s.fill((205, 220, 255), special_flags=pygame.BLEND_MULT)
        if self.vinheta_dano > 0:
            v = vinheta((255, 30, 40))
            v.set_alpha(int(255 * self.vinheta_dano / 30))
            s.blit(v, (0, 0))
        elif (j.vidas == 1 or j.energia < 20) and not j.morto:
            v = vinheta((200, 20, 30))
            v.set_alpha(int(70 + 50 * math.sin(self.frame * 0.1)))
            s.blit(v, (0, 0))
        if self.estado == "alerta" and self.frame % 40 < 20:
            for yy in (0, ALTURA - 14):
                for k in range(0, LARGURA + 40, 40):
                    pygame.draw.polygon(s, (180, 20, 40), [(k - (self.frame % 40), yy), (k + 20 - (self.frame % 40), yy),
                                                            (k + 6 - (self.frame % 40), yy + 14),
                                                            (k - 14 - (self.frame % 40), yy + 14)])
        self.desenhar_hud(s)
        if self.banner and self.banner.ativo():
            self.banner.desenhar(s)
        if self.dica > 0:
            self.desenhar_dica(s)

    def desenhar_dica(self, s):
        a = int(255 * min(1.0, self.dica / 40))
        w = 760
        x = LARGURA // 2 - w // 2
        y = ALTURA - 150
        p = painel_surf(w, 46, 160)
        p.set_alpha(a)
        s.blit(p, (x, y))
        p.set_alpha(None)
        blit_txt(s, "WASD mover  |  ESPAÇO atirar  |  SHIFT esquivar  |  E especial  |  B bomba  |  ESC pausa",
                 15, COR_TEXTO, (LARGURA // 2, y + 23), "center", alpha=a)

    def desenhar_hud(self, s):
        j = self.jog
        # ---- topo esquerdo: pontos e combo ----
        desenhar_painel(s, (14, 12, 340, 78), AZUL_CLARO, 165)
        blit_txt(s, "PONTOS", 12, COR_SUAVE, (30, 20))
        blit_txt(s, formatar(self.pontos_exib), 30, AMARELO, (30, 34))
        if self.combo >= 2:
            m = multiplicador_combo(self.combo)
            cor = BRANCO if m == 1 else (255, 220, 80) if m < 3 else (255, 110, 60)
            blit_txt(s, f"COMBO {self.combo}", 14, cor, (340, 22), "topright")
            blit_txt(s, f"x{m:.1f}", 26, cor, (340, 38), "topright")
            desenhar_barra(s, 250, 74, 90, 4, self.combo_timer / 150, cor)
        # ---- topo direito: setor, créditos e progresso ----
        x0 = LARGURA - 354
        desenhar_painel(s, (x0, 12, 340, 78), CIANO, 165)
        if self.modo == 1:
            blit_txt(s, f"BOSS RUSH  ·  CHEFE {self.nivel_chefe}", 17, CIANO, (x0 + 16, 20))
        else:
            blit_txt(s, f"SETOR {self.setor}", 17, CIANO, (x0 + 16, 20))
        blit_txt(s, nome_setor(self.setor), 13, COR_SUAVE, (x0 + 16, 42))
        desenhar_diamante(s, x0 + 248, 30, 9, (80, 230, 255))
        blit_txt(s, formatar(self.creditos), 20, (150, 240, 255), (x0 + 326, 20), "topright")
        if self.modo == 0 and self.estado == "jogando":
            blit_txt(s, "AMEAÇA", 11, COR_SUAVE, (x0 + 16, 62))
            desenhar_barra(s, x0 + 70, 65, 254, 7, self.progresso / self.meta, (255, 90, 110))
        elif self.estado == "alerta":
            if self.frame % 30 < 18:
                blit_txt(s, "CHEFE A CAMINHO!", 14, VERMELHO, (x0 + 16, 60))
        # ---- base esquerda: vidas, bombas, arma, barras ----
        # desenhado numa camada própria para ficar translúcido quando a nave passa por trás
        tela_hud = s
        s = self.hud_inf
        s.fill((0, 0, 0, 0))
        y0 = 0
        desenhar_painel(s, (14, y0, 400, 98), AZUL_CLARO, 165)
        icone = self.rec.icones[j.idx]
        if j.vidas_max <= 7:
            for i in range(j.vidas_max):
                px = 30 + i * 28
                if i < j.vidas:
                    s.blit(icone, (px, y0 + 10))
                else:
                    pygame.draw.circle(s, (60, 70, 90), (px + 11, y0 + 22), 6, 1)
            bx = 40 + j.vidas_max * 28
        else:
            s.blit(icone, (30, y0 + 10))
            blit_txt(s, f"x{j.vidas}", 16, BRANCO, (56, y0 + 12))
            bx = 110
        for i in range(min(j.bombas, 6)):
            pygame.draw.circle(s, (120, 60, 10), (bx + i * 18, y0 + 22), 7)
            pygame.draw.circle(s, LARANJA, (bx + i * 18, y0 + 22), 7, 2)
        if j.bombas > 6:
            blit_txt(s, f"+{j.bombas - 6}", 13, LARANJA, (bx + 6 * 18, y0 + 14))
        if j.bombas == 0:
            blit_txt(s, "SEM BOMBAS", 11, (120, 90, 70), (bx - 6, y0 + 16))
        blit_txt(s, "ARMA", 11, COR_SUAVE, (296, y0 + 9))
        for i in range(6):
            cor = AMARELO if i < j.nivel_arma else (50, 55, 70)
            pygame.draw.rect(s, cor, (296 + i * 17, y0 + 25, 13, 7), border_radius=2)
        if j.escudo:
            blit_txt(s, "ESCUDO", 11, CIANO, (296, y0 + 36))

        cor_e = (60, 160, 255) if j.energia >= 25 else (255, 70, 80) if self.frame % 20 < 12 else (140, 40, 50)
        blit_txt(s, "REATOR", 11, COR_SUAVE, (30, y0 + 46))
        desenhar_barra(s, 96, y0 + 48, 230, 10, j.energia / 100, cor_e)
        blit_txt(s, f"{int(j.energia)}%", 11, cor_e, (336, y0 + 45))

        ativo = self.especial_ativo()
        cor_s = j.cfg["cor"]
        blit_txt(s, "ESPECIAL", 11, COR_SUAVE, (30, y0 + 68))
        if ativo:
            frac = self.frac_especial_ativo()
            desenhar_barra(s, 96, y0 + 70, 230, 10, frac, misturar(cor_s, BRANCO, 0.4))
            blit_txt(s, "ATIVO", 11, BRANCO, (336, y0 + 67))
        else:
            pronto = j.especial >= 100
            cor_b = cor_s if not pronto or self.frame % 24 < 14 else misturar(cor_s, BRANCO, 0.6)
            desenhar_barra(s, 96, y0 + 70, 230, 10, j.especial / 100, cor_b)
            blit_txt(s, "[E]" if pronto else f"{int(j.especial)}%", 11, BRANCO if pronto else cor_s, (336, y0 + 67))
        blit_txt(s, j.cfg["esp_nome"], 10, escurecer(cor_s, 0.9), (96, y0 + 83))
        # esquiva
        cx, cy = 384, y0 + 70
        frac = 1 - j.dash_cd / j.dash_cd_max if j.dash_cd_max else 1
        pygame.draw.circle(s, (30, 36, 54), (cx, cy), 13)
        if frac >= 1:
            pygame.draw.circle(s, (150, 255, 220), (cx, cy), 13, 2)
            blit_txt(s, ">>", 11, (150, 255, 220), (cx, cy), "center", False)
        else:
            pygame.draw.arc(s, (150, 255, 220), (cx - 13, cy - 13, 26, 26), math.pi / 2,
                            math.pi / 2 + math.tau * frac, 3)
        s = tela_hud
        atras = (not j.morto and j.x < 440 + j.w / 2 and j.y > ALTURA - 112 - j.h / 2) or \
            any(e.x < 440 and e.y > ALTURA - 140 for e in self.inimigos)
        self.hud_alpha += ((70 if atras else 255) - self.hud_alpha) * 0.2
        self.hud_inf.set_alpha(int(self.hud_alpha))
        s.blit(self.hud_inf, (0, ALTURA - 112))
        # perks
        if j.perks:
            px = 430
            for pid, n in j.perks.items():
                cor = PERK_POR_ID[pid][4]
                pygame.draw.circle(s, escurecer(cor, 0.25), (px, ALTURA - 30), 12)
                pygame.draw.circle(s, cor, (px, ALTURA - 30), 12, 1)
                blit_txt(s, PERK_POR_ID[pid][5], 12, cor, (px, ALTURA - 30), "center", False)
                if n > 1:
                    blit_txt(s, str(n), 10, BRANCO, (px + 9, ALTURA - 22), "center")
                px += 30
        # ---- chefe ----
        c = self.chefe
        if c and c.estado != "entrando" or (c and c.y > -c.h * 0.3):
            w = 520
            x = LARGURA // 2 - w // 2
            blit_txt(s, c.nome, 16, (255, 140, 160), (LARGURA // 2, 18), "center")
            pygame.draw.rect(s, (25, 10, 20), (x, 32, w, 14), border_radius=6)
            fe = clamp(c.hp_exib / c.hp_max, 0, 1)
            fr = clamp(c.hp / c.hp_max, 0, 1)
            pygame.draw.rect(s, (255, 240, 240), (x, 32, int(w * fe), 14), border_radius=6)
            cor = (255, 60, 90) if c.fase < 3 else (255, 120, 40)
            pygame.draw.rect(s, cor, (x, 32, int(w * fr), 14), border_radius=6)
            for marca in (0.33, 0.66):
                pygame.draw.line(s, BRANCO, (x + int(w * marca), 30), (x + int(w * marca), 48), 1)
            pygame.draw.rect(s, (255, 150, 170), (x, 32, w, 14), 1, border_radius=6)

    def frac_especial_ativo(self):
        if self.sobrecarga > 0:
            return self.sobrecarga / 360
        if self.raio_solar > 0:
            return self.raio_solar / 210
        if self.buraco:
            return 1 - self.buraco.t / self.buraco.dur
        if self.tempo_lento > 0:
            return self.tempo_lento / 420
        if self.drones > 0:
            return self.drones / 600
        if self.fortaleza > 0:
            return self.fortaleza / 420
        if self.misseis_fila > 0:
            return self.misseis_fila / 18
        if self.tempestade:
            return len(self.tempestade) / 3
        return 0.0

    # ---------- laço ----------
    def rodar(self):
        pygame.mouse.set_visible(False)
        while not self.fim:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.salvar_parcial()
                    sair()
                if evento_global(ev):
                    continue
                if ev.type == pygame.KEYDOWN:
                    if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                        if menu_pausa(self) == "menu":
                            pygame.mouse.set_visible(True)
                            return "abandonou"
                    elif ev.key in (pygame.K_b, pygame.K_q):
                        self.usar_bomba()
                    elif ev.key in (pygame.K_e, pygame.K_l):
                        self.usar_especial()
                    elif ev.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_k):
                        d = getattr(self, "_dir", (0, -1))
                        self.esquivar(*d)
            self.atualizar(pygame.key.get_pressed())
            self.desenhar()
            apresentar()
            RELOGIO.tick(FPS)
        pygame.mouse.set_visible(True)
        return "fim"

    def salvar_parcial(self):
        if self.pontos > SAVE["recorde"]:
            SAVE["recorde"] = int(self.pontos)
        gravar_save()


# ==========================================
# TELAS DURANTE A PARTIDA
# ==========================================
def escurecer_fundo(fundo_tela, alpha=170):
    CANVAS.blit(fundo_tela, (0, 0))
    CANVAS.blit(painel_surf(LARGURA, ALTURA, alpha, (0, 0, 0)), (0, 0))


def menu_pausa(partida):
    fundo_tela = CANVAS.copy()
    opcoes = ["CONTINUAR", "VOLUME DA MÚSICA", "VOLUME DOS EFEITOS", "VOLTAR AO MENU"]
    sel = 0
    pygame.mouse.set_visible(True)
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                partida.salvar_parcial()
                sair()
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                    pygame.mouse.set_visible(False)
                    return "continuar"
                if ev.key in K_CIMA:
                    sel = (sel - 1) % len(opcoes)
                    AUDIO.tocar("menu")
                elif ev.key in K_BAIXO:
                    sel = (sel + 1) % len(opcoes)
                    AUDIO.tocar("menu")
                elif ev.key in K_ESQ + K_DIR and sel in (1, 2):
                    chave = "vol_musica" if sel == 1 else "vol_sfx"
                    d = 0.1 if ev.key in K_DIR else -0.1
                    SAVE["config"][chave] = round(clamp(SAVE["config"][chave] + d, 0, 1), 2)
                    AUDIO.atualizar_volume()
                    AUDIO.tocar("menu")
                elif ev.key in K_OK or ev.key == pygame.K_r:
                    if ev.key == pygame.K_r or sel == 3:
                        gravar_save()
                        return "menu"
                    if sel == 0:
                        pygame.mouse.set_visible(False)
                        return "continuar"
        escurecer_fundo(fundo_tela)
        desenhar_painel(CANVAS, (LARGURA // 2 - 260, ALTURA // 2 - 170, 520, 340), AMARELO, 215)
        titulo_brilhante(CANVAS, "PAUSA", 48, AMARELO, (LARGURA // 2, ALTURA // 2 - 120), False)
        for i, op in enumerate(opcoes):
            y = ALTURA // 2 - 50 + i * 52
            cor = COR_DESTAQUE if i == sel else BRANCO
            texto = op
            if i == 1:
                texto += f"   < {int(SAVE['config']['vol_musica'] * 100)}% >"
            elif i == 2:
                texto += f"   < {int(SAVE['config']['vol_sfx'] * 100)}% >"
            if i == sel:
                pygame.draw.rect(CANVAS, (0, 60, 60), (LARGURA // 2 - 230, y - 18, 460, 36), border_radius=8)
            blit_txt(CANVAS, texto, 20, cor, (LARGURA // 2, y), "center")
        blit_txt(CANVAS, "ESC continua  ·  R volta ao menu", 13, COR_SUAVE, (LARGURA // 2, ALTURA // 2 + 150), "center")
        apresentar()
        RELOGIO.tick(30)


def desenhar_icone_perk(surf, pid, x, y, r=30):
    _, _, _, _, cor, letra = PERK_POR_ID[pid]
    desenhar_glow(surf, x, y, int(r * 1.8), escurecer(cor, 0.5))
    pygame.draw.circle(surf, escurecer(cor, 0.2), (x, y), r)
    pygame.draw.circle(surf, cor, (x, y), r, 3)
    blit_txt(surf, letra, int(r * 1.1), cor, (x, y), "center")


def tela_perks(partida, fundo_tela):
    j = partida.jog
    disponiveis = [p for p in PERKS if j.perks.get(p[0], 0) < p[3]]
    if not disponiveis:
        return
    opcoes = random.sample(disponiveis, min(3, len(disponiveis)))
    sel = 0
    t = 0
    pygame.mouse.set_visible(True)
    while True:
        t += 1
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                partida.salvar_parcial()
                sair()
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN and t > 20:
                if ev.key in K_ESQ:
                    sel = (sel - 1) % len(opcoes)
                    AUDIO.tocar("menu")
                elif ev.key in K_DIR:
                    sel = (sel + 1) % len(opcoes)
                    AUDIO.tocar("menu")
                elif ev.key in (pygame.K_1, pygame.K_2, pygame.K_3) and ev.key - pygame.K_1 < len(opcoes):
                    sel = ev.key - pygame.K_1
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    j.aplicar_perk(opcoes[sel][0])
                    max_stat("perks_max", j.total_perks())
                    AUDIO.tocar("powerup")
                    pygame.mouse.set_visible(False)
                    return
        escurecer_fundo(fundo_tela, 185)
        titulo_brilhante(CANVAS, "ESCOLHA UM APRIMORAMENTO", 40, AMARELO, (LARGURA // 2, 110), False)
        blit_txt(CANVAS, "Os aprimoramentos duram até o fim da partida", 16, COR_SUAVE, (LARGURA // 2, 150), "center")
        cw, ch = 330, 330
        total = len(opcoes) * cw + (len(opcoes) - 1) * 30
        x0 = LARGURA // 2 - total // 2
        for i, (pid, nome, desc, mx, cor, letra) in enumerate(opcoes):
            x = x0 + i * (cw + 30)
            y = 200 - (12 if i == sel else 0)
            k = min(1.0, t / (12 + i * 6))
            y += int((1 - k) * 60)
            desenhar_painel(CANVAS, (x, y, cw, ch), cor if i == sel else (90, 100, 130), 225 if i == sel else 190)
            if i == sel:
                pygame.draw.rect(CANVAS, cor, (x, y, cw, ch), 2, border_radius=10)
            desenhar_icone_perk(CANVAS, pid, x + cw // 2, y + 80, 36)
            blit_txt(CANVAS, nome, 22, cor if i == sel else BRANCO, (x + cw // 2, y + 150), "center")
            for li, linha in enumerate(quebrar_texto(desc, 16, cw - 40)):
                blit_txt(CANVAS, linha, 16, COR_TEXTO, (x + cw // 2, y + 190 + li * 22), "center")
            atual = j.perks.get(pid, 0)
            blit_txt(CANVAS, f"NÍVEL {atual} > {atual + 1}  (máx {mx})", 13, COR_SUAVE, (x + cw // 2, y + ch - 40),
                     "center")
            blit_txt(CANVAS, f"[{i + 1}]", 14, COR_SUAVE, (x + 22, y + 16))
        blit_txt(CANVAS, "SETAS para escolher  ·  ENTER para confirmar", 15, AZUL_CLARO,
                 (LARGURA // 2, ALTURA - 70), "center")
        apresentar()
        RELOGIO.tick(60)


def tela_loja(partida, fundo_tela):
    j = partida.jog
    s = partida.setor
    sel = 0
    msg = ""
    msg_t = 0
    pygame.mouse.set_visible(True)
    while True:
        itens = [
            ("reparo", "Reparo do Casco", "+1 vida", 55 + 10 * s, j.vidas < j.vidas_max),
            ("reator", "Recarga do Reator", "Energia a 100%", 35 + 5 * s, j.energia < 99),
            ("arma", "Upgrade de Arma", "+1 nível de arma", 60 + 10 * s, j.nivel_arma < 6),
            ("escudo", "Escudo de Energia", "Absorve 1 impacto", 40 + 5 * s, not j.escudo),
            ("bomba", "Bomba Extra", "+1 bomba", 45 + 5 * s, j.bombas < 9),
            ("especial", "Carga do Especial", "Especial pronto", 70 + 10 * s, j.especial < 100),
            ("sair", "CONTINUAR VIAGEM", "Créditos que sobrarem vão para o hangar", 0, True),
        ]
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                partida.salvar_parcial()
                sair()
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in K_CIMA:
                    sel = (sel - 1) % len(itens)
                    AUDIO.tocar("menu")
                elif ev.key in K_BAIXO:
                    sel = (sel + 1) % len(itens)
                    AUDIO.tocar("menu")
                elif ev.key == pygame.K_ESCAPE:
                    pygame.mouse.set_visible(False)
                    return
                elif ev.key in K_OK:
                    iid, nome, _, preco, disp = itens[sel]
                    if iid == "sair":
                        AUDIO.tocar("ok")
                        pygame.mouse.set_visible(False)
                        return
                    if not disp:
                        msg, msg_t = "Não é necessário agora.", 90
                        AUDIO.tocar("erro")
                    elif partida.creditos < preco:
                        msg, msg_t = "Créditos insuficientes!", 90
                        AUDIO.tocar("erro")
                    else:
                        partida.creditos -= preco
                        if iid == "reparo":
                            j.vidas += 1
                        elif iid == "reator":
                            j.energia = 100.0
                        elif iid == "arma":
                            j.nivel_arma += 1
                        elif iid == "escudo":
                            j.escudo = True
                        elif iid == "bomba":
                            j.bombas += 1
                        elif iid == "especial":
                            j.especial = 100.0
                        msg, msg_t = f"{nome} adquirido!", 90
                        AUDIO.tocar("powerup")
        escurecer_fundo(fundo_tela, 190)
        px, py, pw, ph = LARGURA // 2 - 420, 70, 840, 580
        desenhar_painel(CANVAS, (px, py, pw, ph), AMARELO, 225)
        titulo_brilhante(CANVAS, "ESTAÇÃO DE SUPRIMENTOS", 36, AMARELO, (LARGURA // 2, py + 42), False)
        desenhar_diamante(CANVAS, LARGURA // 2 - 70, py + 88, 10, (80, 230, 255))
        blit_txt(CANVAS, f"{formatar(partida.creditos)} créditos", 20, (150, 240, 255), (LARGURA // 2 - 52, py + 76))
        status = f"VIDAS {j.vidas}/{j.vidas_max}   ·   REATOR {int(j.energia)}%   ·   ARMA NV {j.nivel_arma}" \
                 f"   ·   BOMBAS {j.bombas}   ·   ESPECIAL {int(j.especial)}%"
        blit_txt(CANVAS, status, 14, COR_SUAVE, (LARGURA // 2, py + 116), "center")
        for i, (iid, nome, desc, preco, disp) in enumerate(itens):
            y = py + 150 + i * 54
            ativo = i == sel
            if ativo:
                pygame.draw.rect(CANVAS, (40, 40, 10), (px + 30, y - 4, pw - 60, 46), border_radius=8)
                pygame.draw.rect(CANVAS, AMARELO, (px + 30, y - 4, pw - 60, 46), 1, border_radius=8)
            cor_n = (COR_DESTAQUE if ativo else BRANCO) if disp else CINZA
            blit_txt(CANVAS, nome, 19, cor_n, (px + 56, y + 1))
            blit_txt(CANVAS, desc, 13, COR_SUAVE if disp else (80, 85, 100), (px + 56, y + 24))
            if iid != "sair":
                pode = partida.creditos >= preco and disp
                cor_p = (150, 240, 255) if pode else (150, 80, 90)
                desenhar_diamante(CANVAS, px + pw - 150, y + 19, 8, cor_p)
                blit_txt(CANVAS, str(preco), 20, cor_p, (px + pw - 134, y + 8))
        if msg_t > 0:
            msg_t -= 1
            blit_txt(CANVAS, msg, 16, AMARELO, (LARGURA // 2, py + ph - 26), "center")
        else:
            blit_txt(CANVAS, "SETAS para escolher  ·  ENTER para comprar", 14, AZUL_CLARO,
                     (LARGURA // 2, py + ph - 26), "center")
        apresentar()
        RELOGIO.tick(60)


def tela_resultado(partida, fundo):
    j = partida.jog
    bonus_pontos = int(partida.pontos) // 40
    bonus_setor = (partida.setor - 1) * 40 + partida.chefes * 60
    total = partida.creditos + bonus_pontos + bonus_setor
    SAVE["creditos"] = int(SAVE["creditos"]) + total
    somar_stat("creditos_total", total)
    if partida.pontos > SAVE["recorde"]:
        SAVE["recorde"] = int(partida.pontos)
    novo_recorde = int(partida.pontos) > int(partida.recorde_antigo) and partida.pontos > 0
    max_stat("setor_max", partida.setor)
    verificar_conquistas()
    gravar_save()
    t = 0
    sel = 0
    while True:
        t += 1
        for ev in pygame.event.get():
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN and t > 30:
                if ev.key in K_ESQ + K_DIR + K_CIMA + K_BAIXO:
                    sel = 1 - sel
                    AUDIO.tocar("menu")
                elif ev.key == pygame.K_r:
                    return "repetir"
                elif ev.key in K_OK:
                    AUDIO.tocar("ok")
                    return "repetir" if sel == 0 else "menu"
                elif ev.key == pygame.K_ESCAPE:
                    return "menu"
        fundo.atualizar()
        fundo.desenhar(CANVAS)
        px, py, pw, ph = LARGURA // 2 - 440, 50, 880, 620
        desenhar_painel(CANVAS, (px, py, pw, ph), VERMELHO, 220)
        titulo_brilhante(CANVAS, "FIM DE MISSÃO", 52, VERMELHO, (LARGURA // 2, py + 55), False)
        k = min(1.0, t / 60)
        blit_txt(CANVAS, "PONTUAÇÃO", 14, COR_SUAVE, (LARGURA // 2, py + 105), "center")
        blit_txt(CANVAS, formatar(partida.pontos * k), 46, AMARELO, (LARGURA // 2, py + 140), "center")
        if novo_recorde and t > 60:
            if t % 40 < 28:
                titulo_brilhante(CANVAS, "NOVO RECORDE!", 24, COR_DESTAQUE, (LARGURA // 2, py + 185), False)
        else:
            blit_txt(CANVAS, f"Recorde: {formatar(SAVE['recorde'])}", 15, COR_SUAVE, (LARGURA // 2, py + 185), "center")
        col1 = [("Nave", j.cfg["nome"]), ("Setor alcançado", str(partida.setor)), ("Chefes derrotados", str(partida.chefes)),
                ("Naves inimigas", str(partida.abates)), ("Asteroides", str(partida.asteroides_dest)),
                ("Maior combo", str(partida.combo_max)), ("Especiais usados", str(partida.especiais_usados))]
        for i, (a, b) in enumerate(col1):
            y = py + 230 + i * 34
            blit_txt(CANVAS, a, 16, COR_SUAVE, (px + 60, y))
            blit_txt(CANVAS, b, 16, BRANCO, (px + 400, y), "topright")
        x2 = px + 470
        blit_txt(CANVAS, "CRÉDITOS GANHOS", 16, (150, 240, 255), (x2, py + 230))
        linhas = [("Cristais coletados (restantes)", partida.creditos), ("Bônus de pontuação", bonus_pontos),
                  ("Bônus de setores e chefes", bonus_setor)]
        for i, (a, b) in enumerate(linhas):
            y = py + 266 + i * 32
            blit_txt(CANVAS, a, 15, COR_SUAVE, (x2, y))
            blit_txt(CANVAS, f"+{b}", 15, BRANCO, (px + pw - 60, y), "topright")
        pygame.draw.line(CANVAS, (80, 100, 140), (x2, py + 368), (px + pw - 60, py + 368), 1)
        desenhar_diamante(CANVAS, x2 + 10, py + 392, 10, (80, 230, 255))
        blit_txt(CANVAS, "TOTAL", 18, (150, 240, 255), (x2 + 30, py + 380))
        blit_txt(CANVAS, f"+{formatar(total * k)}", 24, (150, 240, 255), (px + pw - 60, py + 376), "topright")
        blit_txt(CANVAS, f"Saldo no hangar: {formatar(SAVE['creditos'])}", 14, COR_SUAVE, (px + pw - 60, py + 414),
                 "topright")
        if partida.conquistas_partida:
            blit_txt(CANVAS, f"{len(partida.conquistas_partida)} conquista(s) desbloqueada(s) nesta partida!", 14,
                     AMARELO, (x2, py + 446))
        for i, txt in enumerate(["JOGAR NOVAMENTE", "MENU PRINCIPAL"]):
            bx = LARGURA // 2 - 250 + i * 270
            by = py + ph - 80
            ativo = i == sel
            pygame.draw.rect(CANVAS, (0, 60, 60) if ativo else (20, 26, 40), (bx, by, 230, 46), border_radius=10)
            pygame.draw.rect(CANVAS, COR_DESTAQUE if ativo else (70, 80, 100), (bx, by, 230, 46), 2, border_radius=10)
            blit_txt(CANVAS, txt, 17, COR_DESTAQUE if ativo else BRANCO, (bx + 115, by + 23), "center")
        apresentar()
        RELOGIO.tick(60)


# ==========================================
# MENUS
# ==========================================
def desenhar_nave_vitrine(surf, rec, idx, cx, cy, t, bloqueada=False, cor_rastro=None):
    img = rec.naves_escuras[idx] if bloqueada else rec.naves_vitrine[idx]
    flutua = math.sin(t * 0.05) * 8
    pygame.draw.ellipse(surf, (20, 60, 80), (cx - 120, cy + 105, 240, 40), 2)
    desenhar_glow(surf, cx, cy + 125, 90, (0, 50, 70))
    if not bloqueada:
        cor = cor_rastro or NAVES[idx]["cor"]
        desenhar_glow(surf, cx, cy + img.get_height() / 2 + flutua - 10, int(34 + 6 * math.sin(t * 0.4)),
                      escurecer(cor, 0.9))
    surf.blit(img, (cx - img.get_width() // 2, int(cy - img.get_height() // 2 + flutua)))
    if bloqueada:
        blit_txt(surf, "BLOQUEADA", 22, (160, 170, 190), (cx, cy + flutua), "center")


def menu_principal(rec, fundo):
    itens = ["JOGAR", "HANGAR", "MELHORIAS", "CONQUISTAS", "OPÇÕES", "SAIR"]
    modos = ["CAMPANHA", "BOSS RUSH"]
    sel = 0
    modo = SAVE.get("modo", 0) % 2
    t = 0
    pygame.mouse.set_visible(True)
    while True:
        t += 1
        for ev in pygame.event.get():
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in K_CIMA:
                    sel = (sel - 1) % len(itens)
                    AUDIO.tocar("menu")
                elif ev.key in K_BAIXO:
                    sel = (sel + 1) % len(itens)
                    AUDIO.tocar("menu")
                elif ev.key in K_ESQ + K_DIR and sel == 0:
                    modo = 1 - modo
                    AUDIO.tocar("menu")
                elif ev.key == pygame.K_ESCAPE:
                    sel = len(itens) - 1
                elif ev.key in K_OK:
                    AUDIO.tocar("ok")
                    escolha = itens[sel]
                    if escolha == "JOGAR":
                        SAVE["modo"] = modo
                        return modo
                    elif escolha == "HANGAR":
                        tela_hangar(rec, fundo)
                    elif escolha == "MELHORIAS":
                        tela_melhorias(rec, fundo)
                    elif escolha == "CONQUISTAS":
                        tela_conquistas(fundo)
                    elif escolha == "OPÇÕES":
                        tela_opcoes(fundo)
                    elif escolha == "SAIR":
                        sair()
        fundo.atualizar()
        fundo.desenhar(CANVAS)
        titulo_brilhante(CANVAS, "ASTER", 120, AMARELO, (330, 120), True)
        for i, it in enumerate(itens):
            y = 270 + i * 58
            ativo = i == sel
            texto = it
            if it == "JOGAR":
                texto = f"JOGAR   <  {modos[modo]}  >"
            if ativo:
                pulso = 0.5 + 0.5 * math.sin(t * 0.12)
                pygame.draw.rect(CANVAS, (0, 50, 55), (120, y - 22, 420, 44), border_radius=10)
                pygame.draw.rect(CANVAS, misturar(COR_DESTAQUE, BRANCO, pulso * 0.3), (120, y - 22, 420, 44), 2,
                                 border_radius=10)
                pygame.draw.polygon(CANVAS, COR_DESTAQUE, [(134, y - 7), (146, y), (134, y + 7)])
            blit_txt(CANVAS, texto, 24 if ativo else 21, COR_DESTAQUE if ativo else BRANCO, (162, y), "midleft")
        if sel == 0:
            desc = "Atravesse setores, enfrente ondas e derrote o chefe de cada setor." if modo == 0 else \
                "Somente chefes, um atrás do outro. Quanto você aguenta?"
            blit_txt(CANVAS, desc, 14, COR_SUAVE, (130, 270 + len(itens) * 58 + 6))
        idx = SAVE["nave_sel"]
        desenhar_nave_vitrine(CANVAS, rec, idx, 930, 300, t, False, CORES_RASTRO[SAVE["rastro"] % len(CORES_RASTRO)][1])
        blit_txt(CANVAS, NAVES[idx]["nome"], 26, COR_DESTAQUE, (930, 470), "center")
        blit_txt(CANVAS, f"ESPECIAL: {NAVES[idx]['esp_nome']}", 15, NAVES[idx]["cor"], (930, 502), "center")
        desenhar_painel(CANVAS, (14, ALTURA - 62, LARGURA - 28, 48), AZUL_CLARO, 170, False)
        desenhar_diamante(CANVAS, 40, ALTURA - 38, 10, (80, 230, 255))
        blit_txt(CANVAS, f"{formatar(SAVE['creditos'])} créditos", 17, (150, 240, 255), (58, ALTURA - 38), "midleft")
        blit_txt(CANVAS, f"RECORDE  {formatar(SAVE['recorde'])}", 17, AMARELO, (LARGURA // 2 - 120, ALTURA - 38),
                 "center")
        blit_txt(CANVAS, f"CHEFES  {SAVE['chefes_derrotados']}", 17, (255, 140, 160), (LARGURA // 2 + 110, ALTURA - 38),
                 "center")
        blit_txt(CANVAS, f"CONQUISTAS  {len(SAVE['conquistas'])}/{len(CONQUISTAS)}", 17, COR_DESTAQUE,
                 (LARGURA - 34, ALTURA - 38), "midright")
        apresentar()
        RELOGIO.tick(60)


def tela_hangar(rec, fundo):
    idx = SAVE["nave_sel"]
    t = 0
    msg, msg_t = "", 0
    while True:
        t += 1
        possui = idx in SAVE["naves"]
        cfg = NAVES[idx]
        for ev in pygame.event.get():
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in K_ESQ:
                    idx = (idx - 1) % len(NAVES)
                    AUDIO.tocar("menu")
                elif ev.key in K_DIR:
                    idx = (idx + 1) % len(NAVES)
                    AUDIO.tocar("menu")
                elif ev.key == pygame.K_TAB or ev.key in K_CIMA + K_BAIXO:
                    d = -1 if ev.key in K_CIMA else 1
                    SAVE["rastro"] = (SAVE["rastro"] + d) % len(CORES_RASTRO)
                    AUDIO.tocar("menu")
                elif ev.key in K_VOLTAR:
                    gravar_save()
                    return
                elif ev.key in K_OK:
                    possui = idx in SAVE["naves"]
                    cfg = NAVES[idx]
                    if possui:
                        SAVE["nave_sel"] = idx
                        gravar_save()
                        AUDIO.tocar("ok")
                        msg, msg_t = f"{cfg['nome']} equipada!", 90
                    elif SAVE["creditos"] >= cfg["preco"]:
                        SAVE["creditos"] -= cfg["preco"]
                        SAVE["naves"] = sorted(set(SAVE["naves"] + [idx]))
                        SAVE["nave_sel"] = idx
                        AUDIO.tocar("vida")
                        msg, msg_t = f"{cfg['nome']} adquirida!", 120
                        verificar_conquistas()
                        gravar_save()
                    else:
                        AUDIO.tocar("erro")
                        msg, msg_t = "Créditos insuficientes. Jogue para ganhar mais!", 120
        fundo.atualizar()
        fundo.desenhar(CANVAS)
        titulo_brilhante(CANVAS, "HANGAR", 44, CIANO, (LARGURA // 2, 50), False)
        desenhar_nave_vitrine(CANVAS, rec, idx, 330, 300, t, not possui,
                              CORES_RASTRO[SAVE["rastro"] % len(CORES_RASTRO)][1])
        pygame.draw.polygon(CANVAS, COR_DESTAQUE, [(120, 300), (140, 285), (140, 315)])
        pygame.draw.polygon(CANVAS, COR_DESTAQUE, [(540, 300), (520, 285), (520, 315)])
        # miniaturas
        for i in range(len(NAVES)):
            mx = 330 - 4 * 52 + i * 52
            my = 520
            ic = rec.icones[i]
            pygame.draw.rect(CANVAS, (0, 60, 60) if i == idx else (20, 26, 40), (mx - 22, my - 22, 44, 44),
                             border_radius=8)
            pygame.draw.rect(CANVAS, COR_DESTAQUE if i == idx else (60, 70, 90), (mx - 22, my - 22, 44, 44),
                             2 if i == idx else 1, border_radius=8)
            ic2 = ic if i in SAVE["naves"] else rec.icones_escuros[i]
            CANVAS.blit(ic2, (mx - ic.get_width() // 2, my - ic.get_height() // 2))
            if i == SAVE["nave_sel"]:
                pygame.draw.circle(CANVAS, AMARELO, (mx + 16, my - 16), 4)
        # painel de informações
        px, py, pw, ph = 640, 100, 600, 500
        desenhar_painel(CANVAS, (px, py, pw, ph), cfg["cor"], 205)
        blit_txt(CANVAS, cfg["nome"], 30, cfg["cor"], (px + 30, py + 22))
        blit_txt(CANVAS, cfg["desc"], 15, COR_TEXTO, (px + 30, py + 64))
        stats = [("VELOCIDADE", cfg["vel"] / 8.0), ("BLINDAGEM", cfg["vidas"] / 5.0),
                 ("PODER DE FOGO", cfg["dano"] / 1.4), ("CADÊNCIA", 7.0 / cfg["cad"])]
        for i, (nome, v) in enumerate(stats):
            y = py + 104 + i * 32
            blit_txt(CANVAS, nome, 13, COR_SUAVE, (px + 30, y))
            desenhar_barra(CANVAS, px + 170, y + 3, 270, 10, v, cfg["cor"])
        blit_txt(CANVAS, f"{cfg['vidas']} vidas", 13, BRANCO, (px + 456, py + 136))
        y = py + 246
        blit_txt(CANVAS, "ESPECIAL [E]", 13, COR_SUAVE, (px + 30, y))
        blit_txt(CANVAS, cfg["esp_nome"], 22, misturar(cfg["cor"], BRANCO, 0.3), (px + 30, y + 20))
        for li, linha in enumerate(quebrar_texto(cfg["esp_desc"], 15, pw - 60)):
            blit_txt(CANVAS, linha, 15, COR_TEXTO, (px + 30, y + 52 + li * 21))
        y = py + 350
        nome_r, cor_r = CORES_RASTRO[SAVE["rastro"] % len(CORES_RASTRO)]
        blit_txt(CANVAS, "RASTRO DO MOTOR  [TAB / CIMA / BAIXO]", 13, COR_SUAVE, (px + 30, y))
        for i, (_, c) in enumerate(CORES_RASTRO):
            cx = px + 42 + i * 34
            pygame.draw.circle(CANVAS, c, (cx, y + 34), 11)
            if c == cor_r:
                pygame.draw.circle(CANVAS, BRANCO, (cx, y + 34), 14, 2)
        blit_txt(CANVAS, nome_r, 15, cor_r, (px + 260, y + 26))
        by = py + ph - 74
        if possui:
            if SAVE["nave_sel"] == idx:
                blit_txt(CANVAS, "EQUIPADA", 22, AMARELO, (px + pw // 2, by + 24), "center")
            else:
                pygame.draw.rect(CANVAS, (0, 60, 60), (px + 150, by, 300, 48), border_radius=10)
                pygame.draw.rect(CANVAS, COR_DESTAQUE, (px + 150, by, 300, 48), 2, border_radius=10)
                blit_txt(CANVAS, "ENTER  ·  EQUIPAR", 19, COR_DESTAQUE, (px + pw // 2, by + 24), "center")
        else:
            pode = SAVE["creditos"] >= cfg["preco"]
            cor = (150, 240, 255) if pode else (200, 90, 100)
            pygame.draw.rect(CANVAS, (20, 40, 60) if pode else (40, 20, 26), (px + 130, by, 340, 48), border_radius=10)
            pygame.draw.rect(CANVAS, cor, (px + 130, by, 340, 48), 2, border_radius=10)
            desenhar_diamante(CANVAS, px + 200, by + 24, 10, cor)
            blit_txt(CANVAS, f"COMPRAR  {formatar(cfg['preco'])}", 20, cor, (px + 218, by + 24), "midleft")
        desenhar_painel(CANVAS, (14, ALTURA - 62, LARGURA - 28, 48), AZUL_CLARO, 170, False)
        desenhar_diamante(CANVAS, 40, ALTURA - 38, 10, (80, 230, 255))
        blit_txt(CANVAS, f"{formatar(SAVE['creditos'])} créditos", 17, (150, 240, 255), (58, ALTURA - 38), "midleft")
        if msg_t > 0:
            msg_t -= 1
            blit_txt(CANVAS, msg, 17, AMARELO, (LARGURA // 2, ALTURA - 38), "center")
        else:
            blit_txt(CANVAS, "ESQ/DIR trocar nave  ·  ENTER equipar/comprar  ·  ESC voltar", 15, AZUL_CLARO,
                     (LARGURA // 2 + 80, ALTURA - 38), "center")
        apresentar()
        RELOGIO.tick(60)


def tela_melhorias(rec, fundo):
    sel = 0
    msg, msg_t = "", 0
    while True:
        for ev in pygame.event.get():
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in K_CIMA:
                    sel = (sel - 1) % len(UPGRADES)
                    AUDIO.tocar("menu")
                elif ev.key in K_BAIXO:
                    sel = (sel + 1) % len(UPGRADES)
                    AUDIO.tocar("menu")
                elif ev.key in K_VOLTAR:
                    gravar_save()
                    return
                elif ev.key in K_OK:
                    uid, nome, desc, custos = UPGRADES[sel]
                    nv = nivel_upg(uid)
                    if nv >= len(custos):
                        AUDIO.tocar("erro")
                        msg, msg_t = "Esta melhoria já está no nível máximo.", 100
                    elif SAVE["creditos"] < custos[nv]:
                        AUDIO.tocar("erro")
                        msg, msg_t = "Créditos insuficientes.", 100
                    else:
                        SAVE["creditos"] -= custos[nv]
                        SAVE["upgrades"][uid] = nv + 1
                        AUDIO.tocar("powerup")
                        msg, msg_t = f"{nome} melhorado para o nível {nv + 1}!", 100
                        verificar_conquistas()
                        gravar_save()
        fundo.atualizar()
        fundo.desenhar(CANVAS)
        titulo_brilhante(CANVAS, "MELHORIAS PERMANENTES", 40, AMARELO, (LARGURA // 2, 50), False)
        blit_txt(CANVAS, "Valem para todas as naves e todas as partidas", 15, COR_SUAVE, (LARGURA // 2, 88), "center")
        px, pw = LARGURA // 2 - 480, 960
        for i, (uid, nome, desc, custos) in enumerate(UPGRADES):
            y = 116 + i * 64
            ativo = i == sel
            nv = nivel_upg(uid)
            desenhar_painel(CANVAS, (px, y, pw, 56), COR_DESTAQUE if ativo else (70, 80, 110), 200 if ativo else 160,
                            ativo)
            blit_txt(CANVAS, nome, 20, COR_DESTAQUE if ativo else BRANCO, (px + 24, y + 7))
            blit_txt(CANVAS, desc, 14, COR_SUAVE, (px + 24, y + 33))
            for k in range(len(custos)):
                cor = AMARELO if k < nv else (50, 56, 74)
                pygame.draw.rect(CANVAS, cor, (px + 470 + k * 34, y + 20, 28, 14), border_radius=3)
            if nv >= len(custos):
                blit_txt(CANVAS, "MÁXIMO", 18, AMARELO, (px + pw - 28, y + 28), "midright")
            else:
                pode = SAVE["creditos"] >= custos[nv]
                cor = (150, 240, 255) if pode else (200, 90, 100)
                desenhar_diamante(CANVAS, px + pw - 140, y + 28, 9, cor)
                blit_txt(CANVAS, formatar(custos[nv]), 19, cor, (px + pw - 124, y + 28), "midleft")
        desenhar_painel(CANVAS, (14, ALTURA - 62, LARGURA - 28, 48), AZUL_CLARO, 170, False)
        desenhar_diamante(CANVAS, 40, ALTURA - 38, 10, (80, 230, 255))
        blit_txt(CANVAS, f"{formatar(SAVE['creditos'])} créditos", 17, (150, 240, 255), (58, ALTURA - 38), "midleft")
        if msg_t > 0:
            msg_t -= 1
            blit_txt(CANVAS, msg, 17, AMARELO, (LARGURA // 2 + 60, ALTURA - 38), "center")
        else:
            blit_txt(CANVAS, "CIMA/BAIXO escolher  ·  ENTER comprar  ·  ESC voltar", 15, AZUL_CLARO,
                     (LARGURA // 2 + 60, ALTURA - 38), "center")
        apresentar()
        RELOGIO.tick(60)


def tela_conquistas(fundo):
    scroll = 0.0
    alvo = 0
    alt_item = 62
    visiveis = 8
    while True:
        max_scroll = max(0, len(CONQUISTAS) - visiveis)
        for ev in pygame.event.get():
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in K_VOLTAR + K_OK:
                    return
                if ev.key in K_CIMA:
                    alvo = max(0, alvo - 1)
                elif ev.key in K_BAIXO:
                    alvo = min(max_scroll, alvo + 1)
                elif ev.key == pygame.K_PAGEDOWN:
                    alvo = min(max_scroll, alvo + visiveis)
                elif ev.key == pygame.K_PAGEUP:
                    alvo = max(0, alvo - visiveis)
            if ev.type == pygame.MOUSEWHEEL:
                alvo = int(clamp(alvo - ev.y, 0, max_scroll))
        scroll += (alvo - scroll) * 0.25
        fundo.atualizar()
        fundo.desenhar(CANVAS)
        feitas = len(SAVE["conquistas"])
        titulo_brilhante(CANVAS, "CONQUISTAS", 42, AMARELO, (LARGURA // 2, 46), False)
        blit_txt(CANVAS, f"{feitas} de {len(CONQUISTAS)} desbloqueadas", 15, COR_SUAVE, (LARGURA // 2, 84), "center")
        desenhar_barra(CANVAS, LARGURA // 2 - 200, 102, 400, 8, feitas / len(CONQUISTAS), AMARELO)
        px, pw = LARGURA // 2 - 470, 940
        area = pygame.Rect(px, 124, pw, visiveis * alt_item)
        CANVAS.set_clip(area)
        for i, (cid, nome, desc, rec_c, chave, meta) in enumerate(CONQUISTAS):
            y = int(124 + (i - scroll) * alt_item)
            if y < 124 - alt_item or y > area.bottom:
                continue
            ok = cid in SAVE["conquistas"]
            cor = AMARELO if ok else (90, 100, 125)
            desenhar_painel(CANVAS, (px, y + 3, pw, alt_item - 8), cor, 190 if ok else 150, ok)
            desenhar_diamante(CANVAS, px + 30, y + alt_item // 2, 13, cor if ok else (40, 45, 60), cor)
            blit_txt(CANVAS, nome, 19, AMARELO if ok else BRANCO, (px + 58, y + 10))
            blit_txt(CANVAS, desc, 14, COR_SUAVE, (px + 58, y + 34))
            if ok:
                blit_txt(CANVAS, "CONCLUÍDA", 15, COR_DESTAQUE, (px + pw - 24, y + 14), "topright")
            else:
                atual = min(valor_conquista(chave), meta)
                desenhar_barra(CANVAS, px + pw - 290, y + 20, 170, 8, atual / meta, (120, 160, 220))
                blit_txt(CANVAS, f"{formatar(atual)}/{formatar(meta)}", 13, COR_SUAVE, (px + pw - 110, y + 14))
            blit_txt(CANVAS, f"+{rec_c}", 13, (150, 240, 255), (px + pw - 24, y + 36), "topright")
        CANVAS.set_clip(None)
        blit_txt(CANVAS, "CIMA/BAIXO rolar  ·  ESC voltar", 15, AZUL_CLARO, (LARGURA // 2, ALTURA - 50), "center")
        apresentar()
        RELOGIO.tick(60)


def tela_opcoes(fundo):
    sel = 0
    cfg = SAVE["config"]
    while True:
        itens = [
            ("Volume da música", f"{int(cfg['vol_musica'] * 100)}%", "vol_musica"),
            ("Volume dos efeitos", f"{int(cfg['vol_sfx'] * 100)}%", "vol_sfx"),
            ("Tela cheia", "LIGADA" if cfg.get("tela_cheia") else "DESLIGADA", "tela_cheia"),
            ("Tremor de tela", "LIGADO" if cfg.get("tremor", True) else "DESLIGADO", "tremor"),
            ("Tiro automático", "LIGADO" if cfg.get("auto_tiro") else "DESLIGADO", "auto_tiro"),
            ("Números de pontos", "LIGADO" if cfg.get("numeros", True) else "DESLIGADO", "numeros"),
            ("Mostrar FPS", "LIGADO" if cfg.get("fps") else "DESLIGADO", "fps"),
            ("Voltar", "", None),
        ]
        for ev in pygame.event.get():
            if evento_global(ev):
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in K_CIMA:
                    sel = (sel - 1) % len(itens)
                    AUDIO.tocar("menu")
                elif ev.key in K_BAIXO:
                    sel = (sel + 1) % len(itens)
                    AUDIO.tocar("menu")
                elif ev.key in K_VOLTAR:
                    gravar_save()
                    return
                elif ev.key in K_ESQ + K_DIR + K_OK:
                    chave = itens[sel][2]
                    if chave is None:
                        if ev.key in K_OK:
                            gravar_save()
                            return
                        continue
                    if chave.startswith("vol"):
                        d = -0.1 if ev.key in K_ESQ else 0.1
                        cfg[chave] = round(clamp(cfg[chave] + d, 0, 1), 2)
                        AUDIO.atualizar_volume()
                    elif chave == "tela_cheia":
                        alternar_tela_cheia()
                    else:
                        cfg[chave] = not cfg.get(chave, chave in ("tremor", "numeros"))
                    AUDIO.tocar("menu")
        fundo.atualizar()
        fundo.desenhar(CANVAS)
        titulo_brilhante(CANVAS, "OPÇÕES", 44, CIANO, (LARGURA // 2, 70), False)
        px, pw = LARGURA // 2 - 340, 680
        for i, (nome, valor, chave) in enumerate(itens):
            y = 140 + i * 60
            ativo = i == sel
            desenhar_painel(CANVAS, (px, y, pw, 50), COR_DESTAQUE if ativo else (70, 80, 110), 195 if ativo else 150,
                            ativo)
            blit_txt(CANVAS, nome, 20, COR_DESTAQUE if ativo else BRANCO, (px + 26, y + 25), "midleft")
            if valor:
                blit_txt(CANVAS, f"<  {valor}  >" if ativo else valor, 19, AMARELO, (px + pw - 26, y + 25), "midright")
        blit_txt(CANVAS, "CIMA/BAIXO escolher  ·  ESQ/DIR alterar  ·  ESC voltar", 15, AZUL_CLARO,
                 (LARGURA // 2, ALTURA - 50), "center")
        apresentar()
        RELOGIO.tick(60)


def tela_carregamento(frac, texto):
    pygame.event.pump()
    CANVAS.fill(PRETO)
    titulo_brilhante(CANVAS, "ASTER", 110, AMARELO, (LARGURA // 2, ALTURA // 2 - 70), True)
    desenhar_barra(CANVAS, LARGURA // 2 - 250, ALTURA // 2 + 40, 500, 10, frac, COR_DESTAQUE)
    blit_txt(CANVAS, texto, 16, COR_SUAVE, (LARGURA // 2, ALTURA // 2 + 75), "center")
    TELA.blit(CANVAS, (0, 0))
    pygame.display.flip()


# ==========================================
# PRINCIPAL
# ==========================================
def main():
    if SAVE["config"].get("tela_cheia"):
        try:
            pygame.display.toggle_fullscreen()
        except Exception:
            SAVE["config"]["tela_cheia"] = False
    tela_carregamento(0.02, "Iniciando sistemas...")
    rec = Recursos(tela_carregamento)
    AUDIO.gerar(tela_carregamento)
    tela_carregamento(0.97, "Gerando nebulosas...")
    fundo = Fundo()
    for cor in ((255, 30, 40), (200, 20, 30)):
        vinheta(cor)
    tela_carregamento(1.0, "Pronto!")
    AUDIO.iniciar_musica()
    bonus = SAVE.pop("bonus_veterano", None)
    if bonus:
        NOTIF.adicionar("BÔNUS DE VETERANO", f"+{bonus} créditos pelo seu progresso anterior!", COR_DESTAQUE, "vida")
    verificar_conquistas()
    gravar_save()
    while True:
        modo = menu_principal(rec, fundo)
        while True:
            partida = Partida(rec, fundo, SAVE["nave_sel"], modo)
            partida.rodar()
            r = tela_resultado(partida, fundo)
            fundo.definir_setor(1)
            if r != "repetir":
                break


if __name__ == "__main__":
    main()
