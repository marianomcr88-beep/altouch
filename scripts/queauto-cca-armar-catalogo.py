# Uso: python3 scripts/queauto-cca-armar-catalogo.py guia.json queauto/catalogo.json queauto/catalogo.json "dic 2026"
# Cruza la guía CCA (guia.json, de parse_cca.py) con catalogo.json:
# agrega guiaCCA (mín / mediana / máx por año, en $) y recalcula la depreciación anual de cada modelo.
import json, re, sys, math, statistics as st
guia_json, cat_in, cat_out, mes = sys.argv[1:5]
g = json.load(open(guia_json)); cat = json.load(open(cat_in))
HYB = re.compile(r'HEV|HYBRID|HIBRID|DM-?I|PHEV', re.I)
# catálogo → (marca CCA, modelo CCA, filtro de versión: 'hyb' solo híbridos, 'nohyb' sin híbridos, None todas)
MAPA = {
 'Fiat Cronos': ('FIAT','CRONOS',None), 'Fiat Argo': ('FIAT','ARGO',None), 'Fiat Pulse': ('FIAT','PULSE',None),
 'Fiat 600 Hybrid': ('FIAT','600','hyb'), 'Fiat Palio': ('FIAT','PALIO',None), 'Fiat Uno': ('FIAT','UNO',None),
 'Peugeot 208': ('PEUGEOT','208',None), 'Peugeot 2008': ('PEUGEOT','2008',None), 'Peugeot 308': ('PEUGEOT','308',None),
 'Citroën C3': ('CITROEN','C 3',None), 'Renault Kwid': ('RENAULT','KWID',None), 'Renault Sandero': ('RENAULT','SANDERO',None),
 'Renault Clio': ('RENAULT',['CLIO','CLIO MIO'],None), 'Renault Kardian': ('RENAULT','KARDIAN',None), 'Renault Duster': ('RENAULT','DUSTER',None),
 'Volkswagen Gol Trend': ('VOLKSWAGEN','GOL TREND',None), 'Volkswagen Gol': ('VOLKSWAGEN','GOL',None), 'Volkswagen Polo': ('VOLKSWAGEN','POLO',None),
 'Volkswagen Tera': ('VOLKSWAGEN','TERA',None), 'Volkswagen Nivus': ('VOLKSWAGEN','NIVUS',None), 'Volkswagen T-Cross': ('VOLKSWAGEN','T-CROSS',None),
 'Volkswagen Taos': ('VOLKSWAGEN','TAOS',None), 'Volkswagen Vento': ('VOLKSWAGEN','VENTO',None), 'Volkswagen Amarok': ('VOLKSWAGEN','AMAROK PICK - UP',None),
 'Chevrolet Onix': ('CHEVROLET','ONIX',None), 'Chevrolet Tracker': ('CHEVROLET','TRACKER',None), 'Chevrolet Cruze': ('CHEVROLET','CRUZE',None),
 'Chevrolet Classic': ('CHEVROLET','CLASSIC',None), 'Chevrolet Prisma': ('CHEVROLET','PRISMA',None), 'Chevrolet Spin': ('CHEVROLET','SPIN',None),
 'Ford Ka': ('FORD','KA',None), 'Ford Fiesta': ('FORD',['FIESTA','FIESTA KINETIC DESIGN ATTRACTION'],None), 'Ford Focus': ('FORD',['FOCUS','FOCUS KINETIC DESIGN ATTRACTION'],None), 'Ford EcoSport': ('FORD',['ECOSPORT','ECOSPORT KINETIC DESIGN ATTRACTION'],None),
 'Ford Territory': ('FORD','TERRITORY',None), 'Ford Ranger': ('FORD','RANGER PICK - UP',None),
 'Toyota Etios': ('TOYOTA','ETIOS',None), 'Toyota Yaris Cross HEV': ('TOYOTA','YARIS CROSS','hyb'), 'Toyota Yaris Cross': ('TOYOTA','YARIS CROSS','nohyb'),
 'Toyota Yaris': ('TOYOTA','YARIS',None), 'Toyota Corolla Cross HEV': ('TOYOTA','COROLLA CROSS','hyb'), 'Toyota Corolla Cross': ('TOYOTA','COROLLA CROSS','nohyb'),
 'Toyota Corolla HEV': ('TOYOTA','COROLLA','hyb'), 'Toyota Corolla': ('TOYOTA','COROLLA','nohyb'), 'Toyota Hilux': ('TOYOTA','HILUX PICK - UP',None),
 'BYD Dolphin Mini': ('BYD','DOLPHIN MINI',None), 'BYD Yuan Pro': ('BYD','YUAN PRO',None), 'BYD Atto 2 DM-i': ('BYD','ATTO 2',None),
 'BYD Song Pro DM-i': ('BYD','SONG PRO DM-i',None), 'Chery Tiggo 2 Pro Max': ('CHERY','TIGGO 2',None), 'Chery Tiggo 4 Hybrid': ('CHERY','TIGGO 4','hyb'),
 'Chery Tiggo 7 Pro Hybrid': ('CHERY','TIGGO 7','hyb'), 'Haval Jolion Pro HEV': ('HAVAL','JOLION','hyb'), 'Haval H6 HEV': ('HAVAL','H 6','hyb'),
 'MG ZS HEV': ('MG','ZS','hyb'), 'MG 3 HEV': ('MG','3','hyb'), 'BAIC X35': ('BAIC','X35 CROSSOVER',None), 'BAIC BJ30 HEV': ('BAIC','BJ30',None),
}
anio_guia = int(mes.split()[-1])
guia_out, informe = {}, []
for m in cat['modelos']:
    n = m['nombre']; mp = MAPA.get(n)
    mods = ([mp[1]] if isinstance(mp[1], str) else mp[1]) if mp else []
    if not mp or mp[0] not in g or not any(x in g[mp[0]] for x in mods): informe.append((n, 'sin datos en la guía')); continue
    vs = [v for x in mods for v in g[mp[0]].get(x, [])]
    if mp[2] == 'hyb': vs = [v for v in vs if HYB.search(v['version'])]
    if mp[2] == 'nohyb': vs = [v for v in vs if not HYB.search(v['version'])]
    por = {}
    for v in vs:
        for y, p in v['precios'].items(): por.setdefault(y, []).append(p * 1000)
    if not por: informe.append((n, 'sin datos en la guía')); continue
    guia_out[n] = {y: [min(ps), round(st.median(ps)), max(ps)] for y, ps in sorted(por.items())}
    # depreciación anual: para cada versión con 3 o más años usados, pendiente del log del precio
    # contra la antigüedad; se toma la mediana entre versiones (así no se mezclan versiones caras y baratas)
    pend = []
    for v in vs:
        pts = [(anio_guia - int(y), math.log(p)) for y, p in v['precios'].items() if y != '0km' and 1 <= anio_guia - int(y) <= 10]
        if len(pts) >= 3:
            xs, ys = zip(*pts); mx, my = st.mean(xs), st.mean(ys)
            pend.append(sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x in xs))
    dep_txt = 'se mantiene ' + str(round(m['dep'] * 100)) + '% (pocos años en la guía)'
    if len(pend) >= 2:
        d = min(0.18, max(0.03, 1 - math.exp(st.median(pend))))
        dep_txt = f"{round(m['dep']*100)}% → {round(d*100)}% ({len(pend)} versiones)"
        m['dep'] = round(d, 3); m['depFuente'] = 'guía CCA ' + mes
    informe.append((n, f"{len(vs)} versiones, años {min(guia_out[n])}–{max(k for k in guia_out[n] if k!='0km') if any(k!='0km' for k in guia_out[n]) else '0km'}; depreciación {dep_txt}"))
cat['guiaCCA'] = guia_out; cat['guiaMes'] = mes; cat['version'] = cat.get('version')
json.dump(cat, open(cat_out, 'w'), ensure_ascii=False, indent=1)
for r in informe: print(' · '.join(r))
