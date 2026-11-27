"""The column rules, as they are on the scan: a rule is a thin, long, continuous straight line in the middle band of
the page. The sheet was not scanned straight, so small slopes are tried in each stretch between engravings that cross
the page, and the one that follows the most continuous ink wins. Stretches are drawn with the height they have on the
paper; with no rule, nothing."""
from __future__ import annotations

import numpy as np


def _corridas(m, longo):
    """Per column, the sum of the vertical runs of dark points at least `longo` long, with gaps of 3 points closed."""
    f = m.copy()
    for k in (1, 2, 3):
        f[k:-k] |= m[:-2 * k] & m[2 * k:]
    corrida = np.zeros(f.shape[1], int); total = np.zeros(f.shape[1], int)
    for linha in f:
        acabou = ~linha & (corrida >= longo)
        total[acabou] += corrida[acabou]
        corrida = np.where(linha, corrida + 1, 0)
    return total + np.where(corrida >= longo, corrida, 0), f


def filetes(pg, blocos):
    """The rules between columns on the page `pg` (a pypdfium2 page), as (x, top, bottom) in fractions of the page."""
    g = np.asarray(pg.render(scale=2600 / pg.get_size()[1]).to_pil().convert("L"), dtype=np.float64)
    h, w = g.shape
    x0 = int(0.38 * w)
    faixa = g[:, x0:int(0.62 * w)]
    escuro = faixa < np.percentile(faixa, 90) * 0.75
    # Thin: the dark stroke is at most 5 points wide, side to side.
    esq_ = np.zeros(escuro.shape, int); dir_ = np.zeros(escuro.shape, int)
    for x in range(escuro.shape[1]):
        esq_[:, x] = np.where(escuro[:, x], (esq_[:, x - 1] if x else 0) + 1, 0)
    for x in range(escuro.shape[1] - 1, -1, -1):
        dir_[:, x] = np.where(escuro[:, x], (dir_[:, x + 1] if x + 1 < escuro.shape[1] else 0) + 1, 0)
    escuro &= (esq_ + dir_ - 1 <= 5)
    coberto = np.zeros(h, bool)
    for bl in blocos:
        if bl["type"] == "image" and bl["bbox"][0] < 0.45 and bl["bbox"][2] > 0.55:
            coberto[max(0, int(bl["bbox"][1] * h) - 4):int(bl["bbox"][3] * h) + 5] = True
    bandas, ini = [], None
    for y in range(h + 1):
        livre = y < h and not coberto[y]
        if livre and ini is None: ini = y
        if not livre and ini is not None:
            if y - ini >= 0.05 * h: bandas.append((ini, y))
            ini = None
    longo, folga, fora = int(0.02 * h), int(0.012 * h), []
    for ya, yb in bandas:
        sub = escuro[ya:yb].copy(); n, largura = sub.shape
        # Up to three lines per stretch: near the spine the rule curves, and each line takes its part; a drawn one
        # leaves the search.
        for _ in range(3):
            melhor = None
            for inc in np.arange(-0.02, 0.02001, 0.001):
                desvio = np.round(inc * np.arange(n)).astype(int)
                col = np.arange(largura)[None, :] + desvio[:, None]
                valido = (col >= 0) & (col < largura)
                recta = np.where(valido, sub[np.arange(n)[:, None], np.clip(col, 0, largura - 1)], False)
                total, f = _corridas(recta, longo)
                if melhor is None or total.max() > melhor[0]:
                    melhor = (total.max(), inc, int(total.argmax()), f)
            soma, inc, xc, f = melhor
            if soma < 0.08 * h:
                break
            coluna = f[:, max(0, xc - 2):xc + 3].any(axis=1)
            t0, falha = None, 0
            for y in range(n + 1):
                d = y < n and coluna[y]
                if d:
                    if t0 is None: t0 = y
                    falha = 0
                elif t0 is not None:
                    falha += 1
                    if falha > folga or y == n:
                        t1 = y - falha
                        if t1 - t0 >= 0.03 * h:
                            meio = (t0 + t1) / 2
                            fora.append(((x0 + xc + inc * meio + 0.5) / w, (ya + t0) / h, (ya + t1) / h))
                        sub[t0:t1 + 1, :] = False
                        t0, falha = None, 0
    # On paper the rule is straight: consecutive stretches at nearly the same place (the curve of the scan) become
    # one line, at the mean position.
    fora.sort(key=lambda t: t[1])
    juntos = []
    for x, t0, t1 in fora:
        if juntos and abs(juntos[-1][0] - x) < 0.01 and t0 - juntos[-1][2] < 0.02:
            xa, a0, a1 = juntos[-1]
            la, lb = a1 - a0, t1 - t0
            juntos[-1] = ((xa * la + x * lb) / (la + lb), a0, max(a1, t1))
        else:
            juntos.append((x, t0, t1))
    return juntos
