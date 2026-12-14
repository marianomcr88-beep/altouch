# Uso: python3 scripts/queauto-cca-leer-pdf.py "Diciembre 2026.pdf" guia.json   (requiere: pip install pdfplumber)
# Lee la guía de precios CCA (PDF) y la pasa a JSON: marca > modelo > versiones con precio por año (miles de $)
import pdfplumber, re, json, sys
src, out = sys.argv[1], sys.argv[2]
pdf = pdfplumber.open(src)
data, brand, model = {}, None, None
num = re.compile(r'^\d{1,3}(,\d{3})?$|^\d{4,7}$')
for pi, p in enumerate(pdf.pages):
    ws = p.extract_words(extra_attrs=['fontname'])
    # columnas: fila de encabezado "0 Km 2025 ... 2012"
    head = [w for w in ws if re.fullmatch(r'20\d\d|Km', w['text']) and 125 < w['top'] < 145]
    cols = []
    for w in head:
        lab = '0km' if w['text'] == 'Km' else w['text']
        cx = (w['x0'] + w['x1']) / 2 if lab != '0km' else (w['x0'] - 8 + w['x1']) / 2
        cols.append((lab, cx))
    if len(cols) < 10:
        continue
    # agrupa palabras en renglones (tolerancia de 4 pt en la altura)
    filas = []
    for w in sorted([w for w in ws if w['top'] >= 145], key=lambda w: w['top']):
        if filas and abs(filas[-1][0] - w['top']) <= 4: filas[-1][1].append(w)
        else: filas.append([w['top'], [w]])
    for top, lw in filas:
        lw = sorted(lw, key=lambda w: w['x0'])
        txt = [w for w in lw if w['x1'] < cols[0][1] - 15]
        vals = [w for w in lw if w['x0'] >= cols[0][1] - 25 and num.match(w['text'])]
        label = ' '.join(w['text'] for w in txt).strip()
        if not label: continue
        italic = any('Italic' in w['fontname'] for w in txt)
        if not vals:
            if italic: model = label; data.setdefault(brand, {}).setdefault(model, [])
            elif not re.search(r'\d|/', label) and not re.match(r'(FURGON|VAN|MINIBUS|CHASIS|PICK)', label): brand = label; model = None
            continue  # versión sin precios: se saltea
        if brand is None or model is None: continue
        precios = {}
        for w in vals:
            cx = (w['x0'] + w['x1']) / 2
            lab = min(cols, key=lambda c: abs(c[1] - cx))[0]
            precios[lab] = int(w['text'].replace(',', ''))
        data[brand][model].append({'version': label, 'precios': precios})
json.dump(data, open(out, 'w'), ensure_ascii=False)
print('marcas', len(data), 'modelos', sum(len(m) for m in data.values()), 'versiones', sum(len(v) for m in data.values() for v in m.values()))
