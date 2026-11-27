"""The engravings at full size, for the «+» of the 3D book: for each engraving of the requested pages, the crop
of the original scan in the PDF, at the resolution it was scanned (that of the image embedded in the page), with a
margin of paper, its caption, and its place on the page.

The caption comes with the engraving: the one the reader joined to the image block, the one beside it (a block that
starts with «Fig.»), or the small lines under it that Apple Vision read, down to the first line in the type of the
running text. A caption that belongs to another engraving, or running text taken for a caption, stays out. The paper
margin stops before the next block of text, and never cuts into the engraving or its caption; top and bottom follow
the ink, not only the reader's boxes, and column rules do not count as ink. Decorations without meaning (a vignette
more than five times wider than tall, or under 1 % of the page, with no caption) get no «+»."""
from __future__ import annotations

import re
import time
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as raw

from ..blocos import graficos_como_gravuras
from ..texto import texto as txt


def recortar(pdf_path, mj: dict, saida: Path, a: int, b: int, vision: dict | None = None, listar: bool = False) -> dict:
    """Crops the engravings of pages a..b into ``saida`` (``pNNN-k.jpg``) and returns the index (also written to
    ``saida/ampliadas.json``)."""
    graficos_como_gravuras(mj)
    vision = vision or {}
    doc = pdfium.PdfDocument(str(pdf_path))
    indice: dict = {}
    versao = int(time.time())
    for n in range(a, b + 1):
        p = next((q for q in mj["pages"] if q["page_idx"] == n - 1), None)
        blocos = (p or {}).get("blocks", [])
        caixas, legendas_mineru, legendas_txt = [], [], []
        for blk in blocos:
            if blk["type"] != "image": continue
            corpo = [c["bbox"] for c in blk.get("content", []) if c.get("type") == "image_body"]
            leg = [c["bbox"] for c in blk.get("content", []) if c.get("type") in ("image_caption", "image_footnote") and c.get("bbox")]
            if not leg and any(c.get("type") in ("image_caption", "image_footnote") and txt(c).strip() for c in blk.get("content", [])): leg = ["procurar"]
            leg_t = " ".join(txt(c) for c in blk.get("content", []) if c.get("type") in ("image_caption", "image_footnote")).strip()
            for cb in corpo:
                if (cb[2] - cb[0]) * (cb[3] - cb[1]) > 0.8 and n in (1, len(doc)): continue
                caixas.append(cb); legendas_mineru.append(leg[0] if leg else None); legendas_txt.append(leg_t)
        outros = [blk for blk in blocos if blk["type"] != "image" and blk.get("bbox")]
        if not caixas:
            continue
        todas_imgs = [c["bbox"] for blk in blocos if blk["type"] == "image" for c in blk.get("content", []) if c.get("type") == "image_body" and c.get("bbox")]
        vl = vision.get(str(n), [])
        em = lambda q: (q["bbox"][2] - q["bbox"][0]) / max(1, len(q["t"]))
        _larg = sorted(em(q) for q in vl if len(q["t"]) >= 15); mediana = _larg[len(_larg) // 2] if _larg else 1
        def de_outra(bb, minha, fundo=None):
            """The caption (or line) bb belongs to another engraving: another one lies between, or it is nearer to another."""
            lx0, ly0, lx1, ly1 = bb; gap_nossa = max(0, ly0 - (minha[3] if fundo is None else fundo))
            if gap_nossa < 0.03 and minha[0] <= (lx0 + lx1) / 2 <= minha[2]: return False
            for o in todas_imgs:
                if o == minha or not (o[0] < lx1 and o[2] > lx0): continue
                if o[0] <= (lx0 + lx1) / 2 <= o[2] and o[1] <= (ly0 + ly1) / 2 <= o[3]: return True
                if o[1] >= minha[3] - 0.005 and o[3] <= ly0 + 0.005: return True
                if o[1] >= ly0 - 0.005 and o[1] - ly1 < gap_nossa - 0.01: return True
            return False
        def texto_corrido(bb, t):
            """The «caption» is running text the reader took for a caption: it does not start with «Fig.»/«Est.» and starts in
            lower case, or has two long lines in the type of the running text."""
            if re.match(r"^\W*(fig|est)", t or "", re.I): return False
            if re.search(r"google", t or "", re.I) and len(re.sub(r"\W|\w*google\w*|\w*by\b|di\w*ed", "", t, flags=re.I)) < 3: return True
            minuscula = lambda z: re.match(r"^[^\w(«]*[a-zà-ÿ]", z or "")
            if minuscula(t): return True
            if re.search(r"(^|\n)\W*(fig|est)", t or "", re.I): return False
            x0_, y0_, x1_, y1_ = bb
            dentro = [q for q in vl if len(q["t"]) >= 15 and x0_ - .005 <= (q["bbox"][0] + q["bbox"][2]) / 2 <= x1_ + .005
                      and y0_ - .005 <= (q["bbox"][1] + q["bbox"][3]) / 2 <= y1_ + .005]
            if any(re.match(r"^\W*(fig|est)", q["t"], re.I) for q in dentro): return False
            corridas = [q for q in dentro if em(q) >= 0.82 * mediana]
            return len(corridas) >= 2 or any(minuscula(q["t"]) for q in corridas)
        pg = doc[n - 1]
        if listar: img, W, H = None, 1, 1
        largura = 0 if listar else max((o.get_px_size()[0] for o in pg.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE])), default=0)
        escala = max(2.0, largura / pg.get_width()) if largura else 4.0
        if not listar:
            img = pg.render(scale=escala).to_pil().convert("RGB")
            W, H = img.size
        for k, (x0, y0, x1, y1) in enumerate(caixas, 1):
            cx0, cy0, cx1, cy1 = x0, y0, x1, y1
            legenda = None
            lm = legendas_mineru[k - 1]
            if lm == "procurar" and listar: lm = [x0, y1, x1, y1]
            if lm == "procurar":
                cinza0 = np.asarray(img.convert("L")); xa0, xb0 = int(x0 * W), int(x1 * W)
                tem = lambda y: (cinza0[y, xa0:xb0] < 110).sum() > (xb0 - xa0) * 0.004
                y = int(y1 * H); lim = min(H - 1, int((y1 + 0.08) * H))
                while y < lim and not tem(y): y += 1
                if y < lim and (y - y1 * H) < 0.025 * H:
                    fim, branco = y, 0
                    while y < lim and branco < 0.008 * H:
                        if tem(y): fim, branco = y, 0
                        else: branco += 1
                        y += 1
                    lm = [x0, y1, x1, (fim + 2) / H]
                else: lm = None
            if lm and (de_outra(lm, [x0, y0, x1, y1]) or texto_corrido(lm, legendas_txt[k - 1])): lm = None
            if lm:
                legenda = lm; cx0, cx1, cy1 = min(cx0, lm[0]), max(cx1, lm[2]), max(cy1, lm[3])
            if not lm:
                for blk in outros:
                    bx0, by0, bx1, by1 = blk["bbox"]
                    if not re.match(r"^\s*Fig", txt(blk.get("content", "")), re.I): continue
                    ao_lado = (by0 < y1 + 0.02 and by1 > y0 - 0.02) and (0 <= bx0 - x1 < 0.06 or 0 <= x0 - bx1 < 0.06)
                    por_baixo = 0 <= by0 - y1 < 0.04 and bx0 < x1 and bx1 > x0 and not de_outra(blk["bbox"], [x0, y0, x1, y1])
                    if ao_lado or por_baixo:
                        legenda = blk["bbox"]; cx0, cy0, cx1, cy1 = min(cx0, bx0), min(cy0, by0), max(cx1, bx1), max(cy1, by1)
                        lm = legenda; break
            for blk in ([] if lm else sorted(outros, key=lambda q: q["bbox"][1])):
                bx0, by0, bx1, by1 = blk["bbox"]
                if 0 <= by0 - y1 < 0.025 and by1 - by0 < 0.045 and bx0 >= x0 - 0.02 and bx1 <= x1 + 0.02 \
                        and not de_outra(blk["bbox"], [x0, y0, x1, y1]) and not texto_corrido(blk["bbox"], txt(blk.get("content", ""))):
                    legenda = blk["bbox"]; cx0, cx1, cy1 = min(cx0, bx0), max(cx1, bx1), by1
                    break
            if vl:
                topo_leg = None
                coluna = [q for q in vl if x0 - 0.04 <= (q["bbox"][0] + q["bbox"][2]) / 2 <= x1 + 0.04]
                for l in sorted(vl, key=lambda q: q["bbox"][1]):
                    lx0, ly0, lx1, ly1 = l["bbox"]
                    if ly0 < y1 - 0.005 or ly1 <= cy1 + 0.002: continue
                    if not (x0 - 0.04 <= (lx0 + lx1) / 2 <= x1 + 0.04) or lx1 - lx0 > (x1 - x0) + 0.12: continue
                    if ly0 - cy1 > 0.02 or (len(l["t"]) >= 5 and em(l) >= 0.82 * mediana): break
                    if de_outra(l["bbox"], [x0, y0, x1, y1], cy1): break
                    if any(q["bbox"][0] <= (lx0 + lx1) / 2 <= q["bbox"][2] and q["bbox"][1] <= (ly0 + ly1) / 2 <= q["bbox"][3]
                           and q["bbox"][2] - q["bbox"][0] > (x1 - x0) + 0.12 for q in outros): break
                    meio = (ly0 + ly1) / 2
                    if sum(q["bbox"][1] < meio < q["bbox"][3] for q in coluna) >= 4: break
                    if not re.search(r"[^\W_]{2,}", l["t"]): continue
                    cy1, cx0, cx1 = ly1, min(cx0, lx0), max(cx1, lx1); topo_leg = topo_leg if topo_leg is not None else ly0
                if topo_leg is not None:
                    legenda = [cx0, min(topo_leg, legenda[1]) if legenda else topo_leg, cx1, cy1]
            por_cima = None
            for blk in outros:
                bx0, by0, bx1, by1 = blk["bbox"]; tb = txt(blk.get("content", "")).strip()
                if re.match(r"^\W*(fig(ura)?|est(ampa)?)\b", tb, re.I) and len(tb) <= 24 and -0.005 <= y0 - by1 < 0.03 \
                        and x0 - 0.02 <= (bx0 + bx1) / 2 <= x1 + 0.02:
                    por_cima = blk["bbox"]; cy0, cx0, cx1 = min(cy0, by0), min(cx0, bx0), max(cx1, bx1)
                    legenda = legenda or por_cima
            if not legenda and ((x1 - x0) / max(y1 - y0, 1e-6) > 5 or (x1 - x0) * (y1 - y0) < 0.01):
                if listar: print("decoration", n, k, round((x1 - x0) * (y1 - y0), 4), round((x1 - x0) / max(y1 - y0, 1e-6), 2))
                continue
            if listar: continue
            m = 0.012
            t, b_, e, d = max(0, cy0 - m), min(1, cy1 + m), max(0, cx0 - m), min(1, cx1 + m)
            t_lim, b_lim = 0, 1
            for blk in outros:
                if blk.get("bbox") in (legenda, por_cima): continue
                bx0, by0, bx1, by1 = blk["bbox"]
                sobrepoe_x = bx0 < cx1 and bx1 > cx0
                sobrepoe_y = by0 < cy1 and by1 > cy0
                if sobrepoe_x and by1 <= cy0 + 0.004: t = max(t, by1 + 0.003); t_lim = max(t_lim, by1 + 0.003)
                if sobrepoe_x and by0 >= cy1 - 0.004: b_ = min(b_, by0 - 0.003); b_lim = min(b_lim, by0 - 0.003)
                if sobrepoe_y and bx1 <= cx0 + 0.004: e = max(e, bx1 + 0.003)
                if sobrepoe_y and bx0 >= cx1 - 0.004: d = min(d, bx0 - 0.003)
            t, b_, e, d = min(t, cy0), max(b_, cy1 + 0.002), min(e, cx0), max(d, cx1)
            cinza = np.asarray(img.convert("L"))
            xa, xb = int(e * W), int(d * W); lim = max(3, (xb - xa) * 0.002)
            def _fx(ya, yb):
                """Columns of a rule: ink in more than 85 % of the band (none when the band falls off the page)."""
                banda = cinza[max(0, ya):max(0, min(H, yb)), xa:xb]
                return (banda < 110).mean(axis=0) > 0.85 if yb - ya > 20 and banda.shape[0] else np.zeros(xb - xa, bool)
            filete = _fx(int(cy1 * H), int((cy1 + 0.06) * H)) | _fx(int((cy0 - 0.06) * H), int(cy0 * H))
            if n in (1, len(doc)): filete[:] = False
            tinta = lambda y: (cinza[y, xa:xb][~filete] < 110).sum()
            def papel(y, passo):
                while 0 < y < H - 1 and tinta(y) > lim: y += passo
                ini = y
                while 0 < y < H - 1 and tinta(y) <= lim and abs(y - ini) < 0.03 * H: y += passo
                return (ini + y) // 2
            t, b_ = papel(int(cy0 * H), -1) / H, papel(int(cy1 * H), 1) / H
            if n not in (1, len(doc)):
                if t < t_lim - 0.02: t = min(t_lim, cy0 - 0.005)
                if b_ > b_lim + 0.01: b_ = max(b_lim, cy1 + 0.005)
            corte = img.crop((int(e * W), int(t * H), int(d * W), int(b_ * H)))
            if (np.asarray(corte.convert("L")) < 110).mean() < 0.004:
                print(n, "no ink: left out", flush=True); continue
            nome = f"p{n:03d}-{k}.jpg"
            corte.save(saida / nome, quality=92)
            indice.setdefault(n, []).append({"img": nome, "bbox": [x0, y0, x1, y1], "px": list(corte.size), "v": versao})
            print(n, nome, corte.size, flush=True)
    if not listar:
        import json
        with open(saida / "ampliadas.json", "w") as f:
            json.dump(indice, f, indent=1)
    return indice
