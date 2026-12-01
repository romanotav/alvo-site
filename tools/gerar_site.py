#!/usr/bin/env python3
"""
Gera as páginas públicas de provas do Alvø (SEO) a partir do Supabase.

  python3 tools/gerar_site.py                 -> busca no Supabase e gera tudo
  python3 tools/gerar_site.py --json dados.json  -> usa um arquivo local (teste)

Saída (na raiz do alvo-site):
  prova/<slug>-<id>.html          uma página por prova
  corridas/<uf>/<cidade>.html     uma página por cidade
  corridas/index.html             índice por estado
  sitemap.xml
Só usa biblioteca padrão do Python.
"""
import json, os, re, sys, html, unicodedata, urllib.request
from datetime import date, datetime

SUPABASE = "https://smibeuvxyrvtezktqsqq.supabase.co"
ANON = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InNtaWJldXZ4eXJ2dGV6a3Rxc3FxIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzgxMTA2MDEsImV4cCI6MjA5MzY4NjYwMX0."
        "qEUXzWW0DGui-BXSCflSeu9dyBiRuntiwStfYM74_tw")
SITE = "https://alvoapp.com.br"
APPSTORE = "https://apps.apple.com/app/id6780298704"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOJE = date.today()

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
MES3 = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
UFS = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
       "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
       "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
       "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
       "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina",
       "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
TIPO_LABEL = {"corrida_5k": "5 km", "corrida_10k": "10 km", "corrida_meia": "Meia maratona",
              "corrida_maratona": "Maratona", "corrida_trail": "Trail", "trail": "Trail",
              "ultra_trail": "Ultra", "triathlon_sprint": "Triathlon", "triathlon_olimpico": "Triathlon",
              "triathlon_meio": "Triathlon 70.3", "triathlon_ironman": "Ironman", "duathlon": "Duathlon",
              "aquathlon": "Aquathlon", "natacao": "Natação", "ciclismo": "Ciclismo", "outro": "Corrida"}
FILTRO = {"corrida_5k": "5k", "corrida_10k": "10k", "corrida_meia": "21k", "corrida_maratona": "42k",
          "corrida_trail": "trail", "trail": "trail", "ultra_trail": "trail"}

esc = lambda s: html.escape(str(s or ""), quote=True)


def slug(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70] or "prova"


def bonito(nome):
    """Arruma nomes TODOS EM MAIÚSCULAS."""
    nome = re.sub(r"\s+", " ", nome or "").strip()
    letras = [c for c in nome if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) > 0.8:
        pequenas = {"de", "da", "do", "das", "dos", "e", "em", "a", "o", "na", "no", "para", "por"}
        out = []
        for i, w in enumerate(nome.lower().split(" ")):
            if re.fullmatch(r"[ivxlc]+", w) and len(w) <= 5:
                out.append(w.upper())
            elif i and w in pequenas:
                out.append(w)
            else:
                out.append(w[:1].upper() + w[1:])
        nome = " ".join(out)
    return nome


def uf_de(p):
    m = re.search(r"[–-]\s*([A-Z]{2})\s*$", p.get("local") or "")
    return m.group(1) if m and m.group(1) in UFS else ""


def d(s):
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


def data_longa(p):
    a, b = d(p["data"]), d(p.get("data_fim"))
    txt = f"{DIAS[a.weekday()]}, {a.day} de {MESES[a.month - 1]} de {a.year}"
    if b and b != a:
        txt = f"{a.day} a {b.day} de {MESES[b.month - 1]} de {b.year}" if a.month == b.month \
            else f"{a.day}/{a.month:02d} a {b.day}/{b.month:02d}/{b.year}"
    return txt


def distancias(p):
    m = re.search(r"Distâncias?:\s*([^.]+)", p.get("obs") or "")
    if m:
        partes = re.split(r"[,/]\s*|\s+e\s+", m.group(1))
        km = []
        for x in partes:
            x = x.strip().replace("km", "").replace(",", ".").strip()
            if re.fullmatch(r"\d+(\.\d+)?", x):
                km.append(x.replace(".", ",") + " km")
        if km:
            return km
    return [TIPO_LABEL.get(t, "") for t in (p.get("tipos") or [p.get("tipo")]) if TIPO_LABEL.get(t)]


def obs_limpa(p):
    o = re.sub(r"Distâncias?:\s*[^.]+\.?\s*", "", p.get("obs") or "").strip()
    return o


def url_prova(p):
    return f"/prova/{slug(bonito(p['nome']))}-{p['id']}.html"


def url_cidade(uf, cidade):
    return f"/corridas/{uf.lower()}/{slug(cidade)}.html"


def dominio(u):
    m = re.match(r"https?://(www\.)?([^/]+)", u or "")
    return m.group(2) if m else ""


# ---------------------------------------------------------------- layout
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--v:#C0E030;--bg:#0f0f0f;--card:rgba(255,255,255,.045);--bd:rgba(255,255,255,.08);--mut:rgba(255,255,255,.55)}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:#e8e8e8;line-height:1.55;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:860px;margin:0 auto;padding:0 20px}
header{display:flex;align-items:center;justify-content:space-between;max-width:860px;margin:0 auto;padding:18px 20px}
.logo{font-size:20px;font-weight:900;letter-spacing:-.5px;color:#fff}.logo b{color:var(--v)}
.hdr-cta{font-size:13px;font-weight:800;background:var(--v);color:#0a0a0a;padding:9px 14px;border-radius:12px}
.crumbs{font-size:13px;color:var(--mut);margin:6px 0 18px}.crumbs a:hover{color:var(--v)}
.hero{position:relative;border-radius:24px;overflow:hidden;padding:28px 24px;background:radial-gradient(120% 140% at 0% 0%,rgba(192,224,48,.20),transparent 55%),#171717;border:1px solid var(--bd)}
.hero.img{background-size:cover;background-position:center}
.hero.img:before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.25),rgba(0,0,0,.85))}
.hero>*{position:relative}
.datebox{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;width:64px;height:68px;border-radius:16px;background:var(--v);color:#0a0a0a;margin-bottom:16px}
.datebox .dd{font-size:26px;font-weight:900;line-height:1}.datebox .mm{font-size:12px;font-weight:900;letter-spacing:1px}
h1{font-size:clamp(26px,5vw,40px);font-weight:900;color:#fff;letter-spacing:-1px;line-height:1.08;margin-bottom:10px}
.sub{color:rgba(255,255,255,.75);font-size:16px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.chip{font-size:13px;font-weight:700;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.08);border:1px solid var(--bd);color:#fff}
.chip.v{background:rgba(192,224,48,.14);border-color:rgba(192,224,48,.35);color:var(--v)}
.prazo{margin-top:16px;display:none;align-items:center;gap:10px;padding:12px 14px;border-radius:14px;background:rgba(232,184,75,.12);border:1px solid rgba(232,184,75,.35);color:#F2C566;font-weight:700;font-size:14px}
.btns{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0 6px}
.btn{flex:1 1 220px;text-align:center;font-weight:800;font-size:16px;padding:15px 18px;border-radius:16px}
.btn.p{background:var(--v);color:#0a0a0a;box-shadow:0 10px 28px rgba(192,224,48,.22)}
.btn.s{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);color:#fff}
.note{font-size:12px;color:rgba(255,255,255,.38);margin-bottom:26px}
.info{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:8px 0 26px}
@media(max-width:560px){.info{grid-template-columns:1fr}}
.info div{background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:14px 16px}
.info small{display:block;font-size:11px;font-weight:800;letter-spacing:1.2px;text-transform:uppercase;color:var(--mut);margin-bottom:4px}
.info b{color:#fff;font-weight:700}
.txt{color:rgba(255,255,255,.72);margin-bottom:30px}
h2{font-size:20px;font-weight:900;color:#fff;letter-spacing:-.4px;margin:6px 0 14px}
.list{display:flex;flex-direction:column;gap:10px;margin-bottom:30px}
.row{display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--bd);border-radius:18px;padding:12px 14px;transition:border-color .15s}
.row:hover{border-color:rgba(192,224,48,.45)}
.row .db{flex:0 0 50px;height:54px;border-radius:12px;background:rgba(255,255,255,.07);display:flex;flex-direction:column;align-items:center;justify-content:center}
.row .db .dd{font-size:19px;font-weight:900;color:#fff;line-height:1}.row .db .mm{font-size:10px;font-weight:900;color:var(--v);letter-spacing:1px}
.row .nm{color:#fff;font-weight:800;font-size:15px;line-height:1.25}
.row .mt{font-size:12.5px;color:var(--mut);margin-top:3px}
.row .bd{margin-left:auto;font-size:11px;font-weight:800;color:#F2C566;white-space:nowrap}
.mes{font-size:12px;font-weight:900;letter-spacing:1.5px;text-transform:uppercase;color:var(--mut);margin:22px 0 10px}
.filtros{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 4px}
.filtros button{font:inherit;font-size:13px;font-weight:800;padding:8px 14px;border-radius:999px;border:1px solid var(--bd);background:rgba(255,255,255,.05);color:#fff;cursor:pointer}
.filtros button.on{background:var(--v);color:#0a0a0a;border-color:var(--v)}
.promo{margin:10px 0 30px;border-radius:22px;padding:24px;background:linear-gradient(135deg,rgba(192,224,48,.16),rgba(192,224,48,.04));border:1px solid rgba(192,224,48,.3)}
.promo h3{color:#fff;font-size:20px;font-weight:900;margin-bottom:6px}.promo p{color:rgba(255,255,255,.7);margin-bottom:16px;font-size:15px}
.promo a{display:inline-block;background:var(--v);color:#0a0a0a;font-weight:800;padding:12px 20px;border-radius:14px}
footer{border-top:1px solid var(--bd);margin-top:20px;padding:24px 0 40px;font-size:13px;color:rgba(255,255,255,.4)}
footer a{color:rgba(255,255,255,.6);margin-right:16px}
"""

PRAZO_JS = """
<script>
(function(){
  var dia=864e5,hoje=new Date();hoje.setHours(0,0,0,0);
  function dias(s){var p=s.split('-');return Math.round((new Date(+p[0],p[1]-1,+p[2])-hoje)/dia)}
  document.querySelectorAll('[data-prazo]').forEach(function(el){
    var n=dias(el.getAttribute('data-prazo'));
    if(n<0||n>30)return;
    var t=n===0?'Inscrições fecham hoje':n===1?'Inscrições fecham amanhã':'Inscrições fecham em '+n+' dias';
    if(el.classList.contains('prazo')){el.querySelector('span').textContent=t;el.style.display='flex'}
    else{el.textContent=n<=1?t.replace('Inscrições fecham','fecha'):'fecha em '+n+' dias'}
  });
  document.querySelectorAll('[data-passou]').forEach(function(el){if(dias(el.getAttribute('data-passou'))<0)el.style.display='none'});
})();
</script>"""


def pagina(title, desc, canonical, body, jsonld=None, og_img=None):
    og_img = og_img or f"{SITE}/og-home.png"
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}" />
<link rel="canonical" href="{SITE}{canonical}" />
<meta property="og:title" content="{esc(title)}" />
<meta property="og:description" content="{esc(desc)}" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{SITE}{canonical}" />
<meta property="og:image" content="{esc(og_img)}" />
<meta property="og:site_name" content="Alvø" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="apple-itunes-app" content="app-id=6780298704" />
<meta name="theme-color" content="#0f0f0f" />
<style>{CSS}</style>
{ld}
</head>
<body>
<header><a class="logo" href="/">ALV<b>Ø</b></a><a class="hdr-cta" href="{APPSTORE}">Baixar o app</a></header>
<main class="wrap">
{body}
<div class="promo">
  <h3>Todas as corridas num app só</h3>
  <p>Salve provas, receba lembrete antes da inscrição fechar e veja quem dos seus amigos vai correr.</p>
  <a href="{APPSTORE}">Baixar o Alvø grátis</a>
</div>
</main>
<footer><div class="wrap"><a href="/">Alvø</a><a href="/corridas/">Corridas por cidade</a><a href="/privacy.html">Privacidade</a><br><br>As informações vêm dos organizadores. Confirme sempre no site oficial da prova.</div></footer>
{PRAZO_JS}
</body>
</html>"""


def linha(p, mostra_cidade=False):
    a = d(p["data"])
    meta = " · ".join(x for x in [(p["cidade"] + (" – " + uf_de(p) if uf_de(p) else "")) if mostra_cidade else "",
                                   ", ".join(distancias(p))] if x)
    fil = " ".join(sorted({FILTRO[t] for t in (p.get("tipos") or [p.get("tipo")]) if t in FILTRO})) or "outro"
    prazo = p.get("prazo_inscricao")
    bd = f'<span class="bd" data-prazo="{prazo}"></span>' if prazo else ""
    return (f'<a class="row" href="{url_prova(p)}" data-f="{fil}" data-passou="{p["data"]}">'
            f'<div class="db"><span class="dd">{a.day}</span><span class="mm">{MES3[a.month - 1]}</span></div>'
            f'<div><div class="nm">{esc(bonito(p["nome"]))}</div><div class="mt">{esc(meta)}</div></div>{bd}</a>')


def pagina_prova(p, vizinhas):
    nome = bonito(p["nome"])
    a = d(p["data"])
    uf = uf_de(p)
    dist = distancias(p)
    cidade_txt = p["cidade"] + (f" – {uf}" if uf else "")
    tipo_txt = TIPO_LABEL.get(p.get("tipo"), "Corrida")
    title = (nome if str(a.year) in nome else f"{nome} {a.year}") + ": data, distâncias e inscrição | Alvø"
    desc = f"{nome} acontece {data_longa(p)} em {cidade_txt}. " + (f"Distâncias: {', '.join(dist)}. " if dist else "") + "Veja o link oficial de inscrição."
    crumbs = '<a href="/corridas/">Corridas</a>'
    if uf:
        crumbs += f' › <a href="/corridas/#{uf.lower()}">{UFS[uf]}</a> › <a href="{url_cidade(uf, p["cidade"])}">{esc(p["cidade"])}</a>'
    img = p.get("imagem_url")
    hero_cls = 'hero img" style="background-image:url(\'' + esc(img) + '\')' if img else "hero"
    prazo = p.get("prazo_inscricao")
    info = [("Data", data_longa(p)), ("Local", p.get("local") or cidade_txt),
            ("Distâncias", ", ".join(dist) or "Confirme no site oficial"),
            ("Inscrição até", f"{d(prazo).day:02d}/{d(prazo).month:02d}/{d(prazo).year}" if prazo else "Veja no site oficial")]
    if p.get("valor"):
        info.append(("A partir de", f"R$ {float(p['valor']):.0f}"))
    obs = obs_limpa(p)
    viz = "".join(linha(v) for v in vizinhas[:6])
    body = f"""
<div class="crumbs">{crumbs}</div>
<section class="{hero_cls}">
  <div class="datebox"><span class="dd">{a.day}</span><span class="mm">{MES3[a.month - 1]}</span></div>
  <h1>{esc(nome)}</h1>
  <div class="sub">{esc(data_longa(p).capitalize())} · {esc(cidade_txt)}</div>
  <div class="chips"><span class="chip v">{esc(tipo_txt)}</span>{''.join(f'<span class="chip">{esc(x)}</span>' for x in dist)}</div>
  {f'<div class="prazo" data-prazo="{prazo}">⏰ <span></span></div>' if prazo else ''}
</section>
<div class="btns">
  {f'<a class="btn p" href="{esc(p["link"])}" target="_blank" rel="noopener">Fazer inscrição</a>' if p.get("link") else ''}
  <a class="btn s" href="/abrir.html?p={p['id']}">Salvar no app Alvø</a>
</div>
<div class="note">{('Inscrição no site oficial: ' + esc(dominio(p.get('link')))) if p.get('link') else ''}</div>
<div class="info">{''.join(f'<div><small>{k}</small><b>{esc(v)}</b></div>' for k, v in info)}</div>
{f'<p class="txt">{esc(obs)}</p>' if obs else ''}
{f'<h2>Mais corridas em {esc(p["cidade"])}</h2><div class="list">{viz}</div>' if viz else ''}
"""
    ld = {"@context": "https://schema.org", "@type": "SportsEvent", "name": nome, "sport": "Running",
          "startDate": p["data"], "endDate": p.get("data_fim") or p["data"],
          "eventStatus": "https://schema.org/EventScheduled",
          "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
          "location": {"@type": "Place", "name": p.get("local") or cidade_txt,
                       "address": {"@type": "PostalAddress", "addressLocality": p["cidade"],
                                   "addressRegion": uf, "addressCountry": "BR"}},
          "description": desc, "url": SITE + url_prova(p)}
    if img:
        ld["image"] = img
    if p.get("link"):
        ld["offers"] = {"@type": "Offer", "url": p["link"], "availability": "https://schema.org/InStock"}
    return pagina(title, desc, url_prova(p), body, ld, img)


def pagina_cidade(uf, cidade, provas):
    provas = sorted(provas, key=lambda p: p["data"])
    a0, a1 = d(provas[0]["data"]).year, d(provas[-1]["data"]).year
    anos = f"{a0}" if a0 == a1 else f"{a0} e {a1}"
    title = f"Corridas em {cidade} ({uf}) {anos}: calendário completo | Alvø"
    n_mar = sum("corrida_maratona" in (p.get("tipos") or []) for p in provas)
    n_mei = sum("corrida_meia" in (p.get("tipos") or []) for p in provas)
    desc = (f"{len(provas)} corridas de rua em {cidade}, {UFS[uf]}: 5 km, 10 km"
            + (", meias" if n_mei else "") + (" e maratonas" if n_mar else "")
            + ". Datas, distâncias e link oficial de inscrição.")
    grupos, atual = [], None
    for p in provas:
        a = d(p["data"])
        k = f"{MESES[a.month - 1]} de {a.year}"
        if k != atual:
            grupos.append((k, []));
            atual = k
        grupos[-1][1].append(p)
    lista = "".join(f'<div class="grp"><div class="mes">{k}</div><div class="list">{"".join(linha(p) for p in ps)}</div></div>'
                    for k, ps in grupos)
    body = f"""
<div class="crumbs"><a href="/corridas/">Corridas</a> › <a href="/corridas/#{uf.lower()}">{UFS[uf]}</a> › {esc(cidade)}</div>
<section class="hero">
  <h1>Corridas em {esc(cidade)}</h1>
  <div class="sub">{len(provas)} provas marcadas em {esc(cidade)} ({uf}), com data, distâncias e link oficial de inscrição.</div>
  <div class="chips"><span class="chip v">{len(provas)} provas</span>{f'<span class="chip">{n_mei} meias</span>' if n_mei else ''}{f'<span class="chip">{n_mar} maratonas</span>' if n_mar else ''}</div>
</section>
<div class="filtros" id="f">
  <button class="on" data-k="">Todas</button><button data-k="5k">5 km</button><button data-k="10k">10 km</button>
  <button data-k="21k">Meia</button><button data-k="42k">Maratona</button><button data-k="trail">Trail</button>
</div>
<div id="lista">{lista}</div>
<script>
document.getElementById('f').addEventListener('click',function(e){{var b=e.target.closest('button');if(!b)return;
this.querySelectorAll('button').forEach(function(x){{x.classList.toggle('on',x===b)}});var k=b.dataset.k;
document.querySelectorAll('#lista .row').forEach(function(r){{r.style.display=(!k||(' '+r.dataset.f+' ').indexOf(' '+k+' ')>-1)?'':'none'}});
document.querySelectorAll('#lista .grp').forEach(function(g){{g.style.display=[].some.call(g.querySelectorAll('.row'),function(r){{return r.style.display!=='none'}})?'':'none'}});}});
</script>
"""
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Corridas em {cidade}",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + url_prova(p), "name": bonito(p["nome"])}
                              for i, p in enumerate(provas[:100])]}
    return pagina(title, desc, url_cidade(uf, cidade), body, ld)


def pagina_indice(por_uf):
    blocos = []
    for uf in sorted(por_uf, key=lambda u: UFS[u]):
        cidades = sorted(por_uf[uf].items(), key=lambda kv: (-len(kv[1]), kv[0]))
        links = "".join(f'<a class="chip" href="{url_cidade(uf, c)}">{esc(c)} · {len(ps)}</a>' for c, ps in cidades)
        blocos.append(f'<h2 id="{uf.lower()}">{UFS[uf]}</h2><div class="chips" style="margin-bottom:22px">{links}</div>')
    body = f"""<section class="hero"><h1>Corridas de rua no Brasil</h1>
<div class="sub">Calendário por cidade, com data, distâncias e link oficial de inscrição.</div></section>
<div style="margin-top:24px">{''.join(blocos)}</div>"""
    return pagina("Calendário de corridas de rua por cidade | Alvø",
                  "Corridas de rua em todo o Brasil por estado e cidade: 5 km, 10 km, meia maratona, maratona e trail.",
                  "/corridas/", body)


def buscar():
    sel = "id,nome,data,data_fim,cidade,local,tipo,tipos,obs,link,imagem_url,prazo_inscricao,valor"
    out, off = [], 0
    while True:
        url = (f"{SUPABASE}/rest/v1/provas?select={sel}&regiao=eq.brasil&aprovada=eq.true&oculta=eq.false"
               f"&publica=eq.true&data=gte.{HOJE.isoformat()}&order=id&offset={off}&limit=1000")
        req = urllib.request.Request(url, headers={"apikey": ANON, "Authorization": "Bearer " + ANON})
        lote = json.load(urllib.request.urlopen(req, timeout=60))
        out += lote
        if len(lote) < 1000:
            return out
        off += 1000


def salvar(rel, conteudo):
    path = os.path.join(ROOT, rel.lstrip("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(conteudo)


def main():
    if "--json" in sys.argv:
        provas = json.load(open(sys.argv[sys.argv.index("--json") + 1], encoding="utf-8"))
    else:
        provas = buscar()
    provas = [p for p in provas if p.get("data") and p.get("cidade") and d(p["data"]) >= HOJE]
    por_uf = {}
    for p in provas:
        uf = uf_de(p)
        if uf:
            por_uf.setdefault(uf, {}).setdefault(p["cidade"].strip(), []).append(p)
    urls = ["/", "/corridas/"]
    for p in provas:
        uf = uf_de(p)
        viz = [v for v in sorted(por_uf.get(uf, {}).get(p["cidade"].strip(), []), key=lambda x: x["data"]) if v["id"] != p["id"]]
        salvar(url_prova(p), pagina_prova(p, viz))
        urls.append(url_prova(p))
    for uf, cidades in por_uf.items():
        for cidade, ps in cidades.items():
            salvar(url_cidade(uf, cidade), pagina_cidade(uf, cidade, ps))
            urls.append(url_cidade(uf, cidade))
    salvar("/corridas/index.html", pagina_indice(por_uf))
    sm = "".join(f"<url><loc>{SITE}{u}</loc></url>" for u in urls)
    salvar("/sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>')
    print(f"{len(provas)} provas, {sum(len(c) for c in por_uf.values())} cidades, {len(urls)} URLs no sitemap")


if __name__ == "__main__":
    main()
