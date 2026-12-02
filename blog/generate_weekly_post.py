#!/usr/bin/env python3
"""Generador semanal automático de artículos clínicos para ABR Nutrition.

Flujo:
  1. Lee blog/posts.json para evitar repetir temas ya publicados.
  2. Selecciona un tema de alta demanda nutricional en Puerto Rico (o usa CUSTOM_TOPIC).
  3. Consulta artículos revisados por pares en NIH PubMed (eutils.ncbi.nlm.nih.gov)
     para anclar referencias clínicas reales (autores, revista, año, PMID/DOI).
  4. Llama a Gemini API (usando GEMINI_API_KEY de Google AI Studio) con Google Search
     grounding cuando está disponible y respaldo con los abstracts reales de PubMed.
  5. Valida estrictamente el esquema JSON, actualiza blog/posts.json y ejecuta
     blog/build_seo.py para regenerar las páginas HTML estáticas y sitemap.xml.
  6. Genera un resumen legible en Markdown para el cuerpo del Pull Request de aprobación.

No modifica el archivo index.html raíz de www.abrnutrition.com.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BLOG_DIR = REPO_ROOT / "blog"
POSTS_JSON = BLOG_DIR / "posts.json"
BUILD_SEO_SCRIPT = BLOG_DIR / "build_seo.py"

FULLSCRIPT_URL = "https://us.fullscript.com/s/abrnutrition/shop"
DEFAULT_MODELS = [
    os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.8-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
]

# Temas priorizados según Google Search Console de ABR Nutrition y epidemiología en Puerto Rico
PRIORITY_TOPICS: list[dict[str, str]] = [
    {
        "key": "nutricion-deportiva",
        "topic": "Nutrición deportiva y recuperación muscular en el clima tropical de Puerto Rico: proteína, hidratación y electrolitos basados en evidencia",
        "category": "Nutrición Preventiva",
        "pubmed_query": "(sports nutrition[Title/Abstract] OR resistance training protein[Title/Abstract]) AND (electrolytes OR hydration OR creatine OR protein intake) AND (systematic review[Publication Type] OR guideline[Publication Type] OR randomized controlled trial[Publication Type])",
        "supplement_hint": "Evaluar proteína de suero aislada/vegetal de grado clínico, creatina monohidratada y electrolitos sin azúcar si clínicamente aplica.",
    },
    {
        "key": "salud-digestiva-ibs",
        "topic": "Síndrome de Intestino Irritable (IBS), inflamación y salud digestiva en Puerto Rico: guía clínica basada en evidencia",
        "category": "Nutrición Preventiva",
        "pubmed_query": "(irritable bowel syndrome[Title/Abstract] AND (low FODMAP[Title/Abstract] OR soluble fiber[Title/Abstract] OR probiotics[Title/Abstract])) AND (guideline[Publication Type] OR systematic review[Publication Type] OR randomized controlled trial[Publication Type])",
        "supplement_hint": "Evaluar fibra soluble (psyllium/PHGG), probióticos con cepas estudiadas o enzimas digestivas si clínicamente aplica.",
    },
    {
        "key": "higado-graso-masld",
        "topic": "Hígado graso metabólico (MASLD) en Puerto Rico: cómo revertir la acumulación de grasa hepática con nutrición clínica",
        "category": "Nutrición Preventiva",
        "pubmed_query": "(MASLD[Title/Abstract] OR NAFLD[Title/Abstract] OR nonalcoholic fatty liver[Title/Abstract]) AND (Mediterranean diet OR weight loss OR omega-3) AND (guideline[Publication Type] OR randomized controlled trial[Publication Type])",
        "supplement_hint": "Evaluar omega-3 EPA/DHA purificado o vitamina E solo bajo evaluación clínica y laboratorios hepáticos.",
    },
    {
        "key": "colesterol-trigliceridos-omega3",
        "topic": "Colesterol LDL y triglicéridos altos en Puerto Rico: estrategias nutricionales cardioprotectoras y evidencia del Omega-3",
        "category": "Salud Cardiovascular",
        "pubmed_query": "(hypertriglyceridemia[Title/Abstract] OR LDL cholesterol[Title/Abstract]) AND (soluble fiber OR plant sterols OR omega-3 fatty acids) AND (guideline[Publication Type] OR meta-analysis[Publication Type] OR randomized controlled trial[Publication Type])",
        "supplement_hint": "Evaluar Omega-3 EPA/DHA de grado clínico auditado por terceros y fibra soluble purificada.",
    },
    {
        "key": "tiroides-hipotiroidismo",
        "topic": "Nutrición clínica en hipotiroidismo y salud tiroidea en Puerto Rico: selenio, yodo, hierro y hábitos clave",
        "category": "Micronutrientes",
        "pubmed_query": "(hypothyroidism[Title/Abstract] OR Hashimoto[Title/Abstract]) AND (selenium[Title/Abstract] OR iodine[Title/Abstract] OR vitamin D[Title/Abstract]) AND (systematic review[Publication Type] OR randomized controlled trial[Publication Type])",
        "supplement_hint": "Evaluar selenio orgánico, vitamina D3 o hierro únicamente según laboratorios tiroideos y ferritina, advirtiendo separación de la levotiroxina.",
    },
    {
        "key": "sueno-estres-magnesio",
        "topic": "Estrés crónico, calidad del sueño y metabolismo en Puerto Rico: el papel de la alimentación y el magnesio biodisponible",
        "category": "Micronutrientes",
        "pubmed_query": "(magnesium supplementation[Title/Abstract]) AND (sleep quality[Title/Abstract] OR stress[Title/Abstract] OR anxiety[Title/Abstract]) AND (systematic review[Publication Type] OR randomized controlled trial[Publication Type])",
        "supplement_hint": "Evaluar glicinato de magnesio de grado clínico y L-teanina si aplica clínicamente.",
    },
    {
        "key": "sarcopenia-proteina-adultos-mayores",
        "topic": "Cómo prevenir la pérdida de músculo (sarcopenia) después de los 50 años en Puerto Rico: proteína y fuerza muscular",
        "category": "Nutrición Preventiva",
        "pubmed_query": "(sarcopenia[Title/Abstract]) AND (protein intake[Title/Abstract] OR leucine[Title/Abstract] OR resistance exercise[Title/Abstract]) AND (guideline[Publication Type] OR systematic review[Publication Type])",
        "supplement_hint": "Evaluar proteína aislada rica en leucina, vitamina D3 y creatina monohidratada bajo supervisión clínica.",
    },
    {
        "key": "salud-renal-preventiva",
        "topic": "Protege tus riñones desde la mesa boricua: nutrición preventiva en pacientes con hipertensión o diabetes en Puerto Rico",
        "category": "Salud Cardiovascular",
        "pubmed_query": "(chronic kidney disease[Title/Abstract] AND nutrition[Title/Abstract]) AND (sodium[Title/Abstract] OR plant-based[Title/Abstract] OR KDIGO[Title/Abstract]) AND (guideline[Publication Type] OR systematic review[Publication Type])",
        "supplement_hint": "En salud renal, los suplementos deben individualizarse estrictamente según tasa de filtración glomerular y potasio/fósforo sérico; establecer supplementRecommendation en null si no es seguro recomendar de forma general.",
    },
]

SPANISH_MONTHS = [
    "",
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def pr_today() -> datetime.date:
    # Puerto Rico usa AST (UTC-4) todo el año sin cambio de horario
    utc_now = datetime.datetime.now(datetime.timezone.utc)
    return (utc_now - datetime.timedelta(hours=4)).date()


def format_spanish_date(d: datetime.date) -> str:
    return f"{d.day} de {SPANISH_MONTHS[d.month]} de {d.year}"


def pick_topic(existing_posts: list[dict[str, Any]], custom_topic: str) -> dict[str, str]:
    if custom_topic:
        return {
            "key": "custom",
            "topic": custom_topic,
            "category": "Nutrición Preventiva",
            "pubmed_query": f"({custom_topic}) AND (clinical trial[Publication Type] OR systematic review[Publication Type] OR guideline[Publication Type])",
            "supplement_hint": "Evalúa clínicamente si aplica suplementación respaldada por evidencia; si no aplica, devuelve null.",
        }

    existing_blob = " ".join(
        f"{p.get('slug', '')} {p.get('title', '')}".lower() for p in existing_posts
    )
    generic_words = {"nutricion", "salud", "puerto", "rico", "proteina", "adultos", "mayores", "preventiva"}
    for item in PRIORITY_TOPICS:
        keywords = [w for w in item["key"].split("-") if len(w) >= 3 and w not in generic_words]
        if not any(kw in existing_blob for kw in keywords):
            return item

    # Si todos los temas base ya se cubrieron, rotar por número de semana del año
    week_num = pr_today().isocalendar().week
    return PRIORITY_TOPICS[week_num % len(PRIORITY_TOPICS)]


def fetch_pubmed_studies(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Obtiene estudios reales revisados por pares desde NIH PubMed (sin API key)."""
    studies: list[dict[str, str]] = []
    try:
        search_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?"
            + urllib.parse.urlencode(
                {
                    "db": "pubmed",
                    "term": query,
                    "retmax": str(max_results),
                    "sort": "relevance",
                    "retmode": "json",
                }
            )
        )
        req = urllib.request.Request(
            search_url, headers={"User-Agent": "ABRNutritionBlogBot/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            ids = json.loads(resp.read().decode("utf-8")).get("esearchresult", {}).get("idlist", [])

        if not ids:
            return studies

        summary_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?"
            + urllib.parse.urlencode(
                {"db": "pubmed", "id": ",".join(ids), "retmode": "json"}
            )
        )
        req2 = urllib.request.Request(
            summary_url, headers={"User-Agent": "ABRNutritionBlogBot/1.0"}
        )
        with urllib.request.urlopen(req2, timeout=15) as resp2:
            result = json.loads(resp2.read().decode("utf-8")).get("result", {})

        for pmid in ids:
            rec = result.get(pmid)
            if not isinstance(rec, dict):
                continue
            authors_list = [a.get("name", "") for a in rec.get("authors", [])[:3] if a.get("name")]
            authors = ", ".join(authors_list) + (" et al." if len(rec.get("authors", [])) > 3 else "")
            doi = ""
            for aid in rec.get("articleids", []):
                if aid.get("idtype") == "doi":
                    doi = aid.get("value", "")
                    break
            studies.append(
                {
                    "pmid": pmid,
                    "authors": authors,
                    "title": rec.get("title", "").rstrip("."),
                    "journal": rec.get("fulljournalname") or rec.get("source", ""),
                    "pubdate": rec.get("pubdate", ""),
                    "volume": rec.get("volume", ""),
                    "issue": rec.get("issue", ""),
                    "pages": rec.get("pages", ""),
                    "doi": doi,
                }
            )
    except Exception as exc:
        print(f"Aviso: consulta a PubMed falló ({exc}); continuando con Gemini.", file=sys.stderr)
    return studies


def call_gemini(api_key: str, prompt: str) -> tuple[str, str, bool]:
    """Llama a Gemini API intentando Google Search Grounding primero y con fallback automático."""
    seen_models: list[str] = []
    for m in DEFAULT_MODELS:
        if m and m not in seen_models:
            seen_models.append(m)

    last_error = ""
    for model in seen_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for use_search in (True, False):
            payload: dict[str, Any] = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.4,
                    "maxOutputTokens": 4096,
                },
            }
            if use_search:
                payload["tools"] = [{"google_search": {}}]
            else:
                payload["generationConfig"]["responseMimeType"] = "application/json"

            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                parts = body["candidates"][0]["content"]["parts"]
                text = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
                if text:
                    return text, model, use_search
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")[:300]
                last_error = f"{model} (search={use_search}) HTTP {e.code}: {err_body}"
                print(f"Fallback: {last_error}", file=sys.stderr)
            except Exception as e:
                last_error = f"{model} (search={use_search}): {e}"
                print(f"Fallback: {last_error}", file=sys.stderr)

    raise RuntimeError(f"No se pudo generar el artículo con Gemini API. Último error: {last_error}")


def extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("La respuesta de Gemini no contiene un objeto JSON válido.")
    return json.loads(cleaned[start : end + 1])


def validate_post(post: dict[str, Any], existing_slugs: set[str], today: datetime.date) -> dict[str, Any]:
    # Normalizar slug seguro para URL
    raw_slug = str(post.get("slug", "")).lower().strip()
    slug = re.sub(r"[^a-z0-9-]+", "-", raw_slug).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug or len(slug) < 8:
        raise ValueError(f"Slug inválido: {raw_slug!r}")
    if slug in existing_slugs:
        slug = f"{slug}-{today.strftime('%Y%m%d')}"
    post["slug"] = slug
    post["url"] = f"/blog/articulos/{slug}.html"
    post["date"] = format_spanish_date(today)
    post["isoDate"] = today.isoformat()
    post["author"] = "Lcdo. Angel Belén, LND"

    if post.get("category") not in {"Nutrición Preventiva", "Salud Cardiovascular", "Micronutrientes"}:
        post["category"] = "Nutrición Preventiva"

    for key in ("title", "readTime", "summary"):
        if not isinstance(post.get(key), str) or len(post[key].strip()) < 5:
            raise ValueError(f"Campo requerido inválido: {key}")

    sections = post.get("sections")
    if not isinstance(sections, list) or len(sections) < 2:
        raise ValueError("Se requieren al menos 2 secciones clínicas en 'sections'.")
    for sec in sections:
        if not sec.get("heading") or not isinstance(sec.get("paragraphs"), list) or not sec["paragraphs"]:
            raise ValueError("Cada sección requiere 'heading' y 'paragraphs' no vacíos.")

    recs = post.get("practicalRecommendations")
    if not isinstance(recs, list) or len(recs) < 4 or not all(isinstance(r, str) and r.strip() for r in recs):
        raise ValueError("'practicalRecommendations' debe tener al menos 4 strings.")

    refs = post.get("references")
    if not isinstance(refs, list) or len(refs) < 3 or not all(isinstance(r, str) and r.strip() for r in refs):
        raise ValueError("'references' debe incluir al menos 3 referencias clínicas/regulatorias validadas.")

    sup = post.get("supplementRecommendation")
    if sup is not None:
        if not isinstance(sup, dict):
            raise ValueError("'supplementRecommendation' debe ser un objeto o null.")
        sup["shopUrl"] = FULLSCRIPT_URL
        for skey in ("eyebrow", "title", "clinicalNote", "lossAversionNote", "ctaLabel", "microGuarantee"):
            if not isinstance(sup.get(skey), str) or not sup[skey].strip():
                raise ValueError(f"Campo faltante en supplementRecommendation: {skey}")
        for lkey in ("benefits", "trustBadges"):
            if not isinstance(sup.get(lkey), list) or len(sup[lkey]) < 2:
                raise ValueError(f"Lista faltante en supplementRecommendation: {lkey}")

    return post


def build_pr_markdown(post: dict[str, Any], model: str, used_search: bool) -> str:
    sections_md = "\n\n".join(
        f"### {sec['heading']}\n\n" + "\n\n".join(sec["paragraphs"])
        for sec in post["sections"]
    )
    recs_md = "\n".join(f"- {r}" for r in post["practicalRecommendations"])
    refs_md = "\n".join(f"{i}. {r}" for i, r in enumerate(post["references"], 1))

    sup = post.get("supplementRecommendation")
    if sup:
        benefits_md = "\n".join(f"- {b}" for b in sup["benefits"])
        sup_md = f"""### Bloque de Suplementación (Fullscript)
**{sup['eyebrow']}**
#### {sup['title']}
{sup['clinicalNote']}

> **Aversión a la pérdida:** {sup['lossAversionNote']}

{benefits_md}

- **CTA:** [{sup['ctaLabel']}]({sup['shopUrl']})
- **Nota:** _{sup['microGuarantee']}_"""
    else:
        sup_md = "_No se incluyó recomendación de suplementación general para este tema clínico._"

    return f"""## Nuevo borrador semanal para tu autorización — ABR Nutrition

> **Este artículo TODAVÍA NO está publicado.**
> Si lo apruebas, haz clic en **Merge pull request** abajo y en ~30 segundos quedará publicado en:
> - Artículo directo: `https://www.abrnutrition.com{post['url']}`
> - Listado del blog: `https://www.abrnutrition.com/blog/`
> - `sitemap.xml` actualizado automáticamente (tu `index.html` principal **no fue modificado**).

---

### Metadatos
- **Título:** {post['title']}
- **Categoría:** {post['category']}
- **Fecha:** {post['date']} (`{post['isoDate']}`)
- **Tiempo de lectura:** {post['readTime']}
- **Motor:** `{model}` (`google_search={used_search}`)

### Resumen
{post['summary']}

---

{sections_md}

### Recomendaciones Nutricionales Prácticas para Puerto Rico
{recs_md}

---

{sup_md}

---

### Referencias Clínicas y Regulatorias Validadas
{refs_md}
"""


def main() -> None:
    if "--self-test" in sys.argv:
        posts = json.loads(POSTS_JSON.read_text(encoding="utf-8"))
        chosen = pick_topic(posts, "")
        studies = fetch_pubmed_studies(chosen["pubmed_query"], max_results=3)
        print(f"Self-test OK | Next topic: {chosen['topic']} | PubMed hits: {len(studies)}")
        return

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("Falta el secret GEMINI_API_KEY en GitHub Actions.")

    today = pr_today()
    posts = json.loads(POSTS_JSON.read_text(encoding="utf-8"))
    existing_slugs = {p["slug"] for p in posts}
    existing_titles = [p["title"] for p in posts]

    custom_topic = os.environ.get("CUSTOM_TOPIC", "").strip()
    topic_info = pick_topic(posts, custom_topic)
    pubmed_studies = fetch_pubmed_studies(topic_info["pubmed_query"], max_results=5)

    pubmed_context = json.dumps(pubmed_studies, ensure_ascii=False, indent=2) if pubmed_studies else "[]"

    prompt = f"""Eres el editor clínico de ABR Nutrition (www.abrnutrition.com/blog/), dirigido por el Lcdo. Angel Belén, LND en Puerto Rico.
Redacta UN artículo nuevo de blog de nutrición clínica en español profesional y claro para pacientes en Puerto Rico.

TEMA SELECCIONADO:
{topic_info['topic']}

CATEGORÍA SUGERIDA (elige exactamente una de estas tres: "Nutrición Preventiva", "Salud Cardiovascular", "Micronutrientes"):
{topic_info['category']}

ARTÍCULOS YA PUBLICADOS (NO repetir):
{json.dumps(existing_titles, ensure_ascii=False)}

ESTUDIOS REALES OBTENIDOS DE NIH PUBMED (puedes citarlos exactamente y complementarlos con guías oficiales reales de CDC, NIH/ODS, FDA, ADA, AHA/ACC, Endocrine Society, Departamento de Salud de PR):
{pubmed_context}

REGLAS ESTRICTAS:
1. Usa ÚNICAMENTE fuentes clínicas revisadas por pares y agencias regulatorias validadas. Prohibido inventar estudios, DOIs o estadísticas.
2. Cita las referencias dentro de los párrafos usando [1], [2], [3] correspondiendo exactamente al orden del arreglo "references".
3. Optimización SEO en español para Puerto Rico:
   - "title": idealmente entre 50 y 65 caracteres (máximo 72), incluyendo la palabra clave principal y "Puerto Rico" de forma natural para que Google no lo corte en los resultados.
   - "summary" (se usa como meta description): entre 140 y 158 caracteres, claro, informativo y con intención de clic.
   - "slug": corto y limpio (4 a 7 palabras clave en minúsculas separadas por guiones, sin acentos ni palabras de relleno).
   - "sections": 2 o 3 secciones clínicas con subtítulos ("heading") formulados con términos reales que buscan los pacientes en Google en Puerto Rico.
4. Calidad lingüística y contexto culinario real de Puerto Rico:
   - Redacta en español clínico impecable y natural (sin anglicismos ni palabras inexistentes como "sabotizan").
   - Incluye 4 o 5 "practicalRecommendations" (cada elemento debe ser un string simple iniciando con <strong>Título corto:</strong> descripción) usando únicamente alimentos e ingredientes culinarios reales disponibles en supermercados de Puerto Rico (p. ej. aceite de oliva extra virgen, aguacate del país, pescado fresco, pechuga de pollo, huevos, yogur griego, avena, habichuelas, gandules, chayote, calabaza, viandas).
5. Orientación de suplementación: {topic_info['supplement_hint']}
   - Si clínicamente aplica suplementación, completa "supplementRecommendation" usando psicología de conversión ética (titular poderoso, nota clínica con citas, aversión a la pérdida realista sobre suplementos genéricos de baja biodisponibilidad, 3 beneficios concretos con grado clínico USP/NSF/cGMP y envío directo a Puerto Rico, 3 trustBadges, ctaLabel en acción con flecha "→", microGuarantee responsable y shopUrl exactamente "{FULLSCRIPT_URL}").
   - Si NO es seguro o recomendable sugerir suplementación general, establece "supplementRecommendation": null.
6. Devuelve ÚNICAMENTE un objeto JSON válido (sin texto adicional) con esta estructura exacta:
{{
  "slug": "slug-corto-palabras-clave-puerto-rico",
  "category": "Nutrición Preventiva",
  "title": "Título SEO de 50 a 65 caracteres para Puerto Rico",
  "date": "{format_spanish_date(today)}",
  "isoDate": "{today.isoformat()}",
  "readTime": "6 min de lectura",
  "author": "Lcdo. Angel Belén, LND",
  "summary": "Meta descripción clara de 140 a 158 caracteres enfocada en Puerto Rico.",
  "url": "/blog/articulos/slug.html",
  "sections": [
    {{"heading": "...", "paragraphs": ["...", "..."]}},
    {{"heading": "...", "paragraphs": ["...", "..."]}}
  ],
  "practicalRecommendations": [
    "<strong>...:</strong> ...",
    "<strong>...:</strong> ...",
    "<strong>...:</strong> ...",
    "<strong>...:</strong> ..."
  ],
  "supplementRecommendation": {{
    "eyebrow": "Protocolo Oficial Seleccionado • Lcdo. Angel Belén, LND",
    "title": "...",
    "clinicalNote": "...",
    "lossAversionNote": "...",
    "benefits": ["...", "...", "..."],
    "trustBadges": ["Grado Clínico Verificado", "Envío Directo a Puerto Rico", "Selección Oficial ABR Nutrition"],
    "ctaLabel": "... →",
    "microGuarantee": "...",
    "shopUrl": "{FULLSCRIPT_URL}"
  }},
  "references": [
    "Cita clínica/regulatoria completa 1.",
    "Cita clínica/regulatoria completa 2.",
    "Cita clínica/regulatoria completa 3."
  ]
}}"""

    raw_response, model_used, used_search = call_gemini(api_key, prompt)
    post = extract_json_object(raw_response)
    post = validate_post(post, existing_slugs, today)

    posts.insert(0, post)
    POSTS_JSON.write_text(
        json.dumps(posts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    subprocess.run([sys.executable, str(BUILD_SEO_SCRIPT)], check=True)

    pr_body_path = Path(os.environ.get("PR_BODY_PATH", "/tmp/pr_body.md"))
    pr_body_path.write_text(build_pr_markdown(post, model_used, used_search), encoding="utf-8")

    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as out:
            out.write(f"slug={post['slug']}\n")
            out.write(f"title={post['title']}\n")
            out.write(f"iso_date={post['isoDate']}\n")

    print(f"Artículo generado correctamente: {post['title']} ({post['slug']})")


if __name__ == "__main__":
    main()
