#!/usr/bin/env python3
"""Generador SEO estático para el blog de ABR Nutrition (www.abrnutrition.com/blog/).

Lee blog/posts.json y genera automáticamente:
  1. Páginas HTML estáticas SEO-ready en blog/articulos/<slug>.html
  2. blog/index.html con tarjetas pre-renderizadas, meta tags, JSON-LD y GA4
  3. sitemap.xml y robots.txt en la raíz del repositorio

No modifica el archivo index.html principal de www.abrnutrition.com.
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Any

SITE_ORIGIN = "https://www.abrnutrition.com"
BLOG_URL = f"{SITE_ORIGIN}/blog/"
GA_ID = "G-JKYZR77RMW"

REPO_ROOT = Path(__file__).resolve().parent.parent
BLOG_DIR = REPO_ROOT / "blog"
POSTS_JSON = BLOG_DIR / "posts.json"
ARTICLES_DIR = BLOG_DIR / "articulos"

GA_SNIPPET = f"""  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{GA_ID}');
  </script>"""

TAILWIND_HEAD = """  <!-- Tailwind CSS -->
  <script src="https://cdn.tailwindcss.com"></script>
  <!-- Tipografía Inter -->
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet" />
  <script>
    tailwind.config = {
      theme: {
        extend: {
          fontFamily: {
            sans: ['Inter', 'sans-serif'],
          },
          colors: {
            abr: {
              teal: '#00A3B6',
              tealDark: '#008394',
              tealLight: '#E6F7F9',
              dark: '#000000',
              slate: '#0F172A',
            },
          },
        },
      },
    };
  </script>
  <style>
    html {
      scroll-behavior: smooth;
    }
    .article-card {
      transition: transform 0.22s ease, box-shadow 0.22s ease;
    }
    .article-card:hover {
      transform: translateY(-4px);
    }
    .cta-pulse {
      box-shadow: 0 10px 25px -5px rgba(0, 163, 182, 0.45);
    }
    .cta-pulse:hover {
      box-shadow: 0 14px 30px -5px rgba(0, 163, 182, 0.65);
    }
  </style>"""

LOGO_SVG_HEADER = """        <svg viewBox="0 0 380 120" class="h-12 sm:h-14 w-auto" role="img" aria-label="ABR Nutrition">
          <path d="M 16 74 L 54 12 L 64 12 L 102 74 L 90 74 L 80 57 L 38 57 L 28 74 Z M 43 48 L 75 48 L 59 22 Z" fill="#000000" />
          <path d="M 134 12 L 188 12 C 206 12 217 20 217 31 C 217 39 211 45 202 48 C 213 50 220 57 220 66 C 220 78 208 86 188 86 L 134 86 L 134 12 Z M 145 21 L 145 77 L 187 77 C 201 77 209 72 209 64 C 209 56 201 52 187 52 L 154 52 L 154 43 L 186 43 C 199 43 206 39 206 32 C 206 25 199 21 186 21 L 145 21 Z" fill="#000000" transform="scale(1, 0.84)" />
          <path d="M 252 12 L 306 12 C 325 12 337 21 337 35 C 337 47 328 55 314 57 L 340 86 L 326 86 L 301 58 L 268 58 L 268 49 L 305 49 C 318 49 326 44 326 35 C 326 26 318 21 305 21 L 263 21 L 263 86 L 252 86 Z" fill="#000000" transform="scale(1, 0.84)" />
          <text x="16" y="105" fill="#00A3B6" font-family="Inter, Arial, sans-serif" font-weight="500" font-size="25" textLength="324" lengthAdjust="spacing">NUTRITION</text>
        </svg>"""

LOGO_SVG_FOOTER = """          <svg viewBox="0 0 380 120" class="h-10 w-auto" role="img" aria-label="ABR Nutrition">
            <path d="M 16 74 L 54 12 L 64 12 L 102 74 L 90 74 L 80 57 L 38 57 L 28 74 Z M 43 48 L 75 48 L 59 22 Z" fill="#000000" />
            <path d="M 134 12 L 188 12 C 206 12 217 20 217 31 C 217 39 211 45 202 48 C 213 50 220 57 220 66 C 220 78 208 86 188 86 L 134 86 L 134 12 Z M 145 21 L 145 77 L 187 77 C 201 77 209 72 209 64 C 209 56 201 52 187 52 L 154 52 L 154 43 L 186 43 C 199 43 206 39 206 32 C 206 25 199 21 186 21 L 145 21 Z" fill="#000000" transform="scale(1, 0.84)" />
            <path d="M 252 12 L 306 12 C 325 12 337 21 337 35 C 337 47 328 55 314 57 L 340 86 L 326 86 L 301 58 L 268 58 L 268 49 L 305 49 C 318 49 326 44 326 35 C 326 26 318 21 305 21 L 263 21 L 263 86 L 252 86 Z" fill="#000000" transform="scale(1, 0.84)" />
            <text x="16" y="105" fill="#00A3B6" font-family="Inter, Arial, sans-serif" font-weight="500" font-size="25" textLength="324" lengthAdjust="spacing">NUTRITION</text>
          </svg>"""

HEADER_HTML = f"""  <!-- Navegación principal con el logotipo oficial exacto de ABR Nutrition -->
  <header class="bg-white/95 backdrop-blur-md sticky top-0 z-40 border-b border-slate-200/80">
    <div class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-24 flex items-center justify-between">
      <a href="{SITE_ORIGIN}/" class="flex items-center group focus:outline-none" aria-label="ABR Nutrition Inicio">
{LOGO_SVG_HEADER}
      </a>

      <nav class="hidden md:flex items-center gap-8 text-sm font-medium text-slate-600" aria-label="Navegación principal">
        <a href="{SITE_ORIGIN}/" class="hover:text-abr-teal transition py-2">Inicio</a>
        <a href="{SITE_ORIGIN}/#servicios" class="hover:text-abr-teal transition py-2">Servicios</a>
        <a href="{SITE_ORIGIN}/#nosotros" class="hover:text-abr-teal transition py-2">Sobre Mí</a>
        <a href="{SITE_ORIGIN}/#cita" class="hover:text-abr-teal transition py-2">Contacto</a>
        <a href="/blog/" class="text-abr-teal font-semibold border-b-2 border-abr-teal py-2" aria-current="page">Blog</a>
      </nav>

      <button
        onclick="toggleMobileMenu()"
        class="md:hidden p-2.5 rounded-xl text-slate-700 hover:bg-slate-100 focus:outline-none"
        aria-label="Abrir menú"
      >
        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>
    </div>

    <div id="mobileMenu" class="hidden md:hidden bg-white border-t border-slate-100 px-4 pt-2 pb-4 space-y-1">
      <a href="{SITE_ORIGIN}/" class="block px-3 py-2.5 rounded-xl text-slate-600 hover:bg-slate-50">Inicio</a>
      <a href="{SITE_ORIGIN}/#servicios" class="block px-3 py-2.5 rounded-xl text-slate-600 hover:bg-slate-50">Servicios</a>
      <a href="{SITE_ORIGIN}/#nosotros" class="block px-3 py-2.5 rounded-xl text-slate-600 hover:bg-slate-50">Sobre Mí</a>
      <a href="{SITE_ORIGIN}/#cita" class="block px-3 py-2.5 rounded-xl text-slate-600 hover:bg-slate-50">Contacto</a>
      <a href="/blog/" class="block px-3 py-2.5 rounded-xl bg-abr-tealLight text-abr-tealDark font-semibold">Blog</a>
    </div>
  </header>"""

FOOTER_HTML = f"""  <!-- Pie de página consistente con www.abrnutrition.com -->
  <footer class="bg-white border-t border-slate-200 py-10 px-4 sm:px-6 lg:px-8">
    <div class="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-6">
      <div class="flex flex-col sm:flex-row items-center gap-4 text-center sm:text-left">
        <a href="{SITE_ORIGIN}/" aria-label="ABR Nutrition Inicio">
{LOGO_SVG_FOOTER}
        </a>
        <div class="text-xs text-slate-500">
          <p class="font-semibold text-slate-700">Lcdo. Angel Belén, LND • Nutrición Clínica Especializada</p>
          <p>Contenido educativo basado en evidencia científica para Puerto Rico.</p>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-center gap-5 text-xs text-slate-500">
        <a href="{SITE_ORIGIN}/" class="hover:text-abr-teal transition">Inicio</a>
        <a href="{SITE_ORIGIN}/#servicios" class="hover:text-abr-teal transition">Servicios</a>
        <a href="{SITE_ORIGIN}/#nosotros" class="hover:text-abr-teal transition">Sobre Mí</a>
        <a href="{SITE_ORIGIN}/#cita" class="hover:text-abr-teal transition">Contacto</a>
        <a href="/blog/" class="hover:text-abr-teal transition">Blog</a>
        <a href="https://us.fullscript.com/s/abrnutrition/shop" target="_blank" rel="noopener noreferrer" class="hover:text-abr-teal font-medium transition">Tienda Fullscript</a>
        <span>© 2026 ABR Nutrition. Todos los derechos reservados.</span>
      </div>
    </div>
  </footer>"""

PUBLISHER_SCHEMA = {
    "@type": "MedicalBusiness",
    "name": "ABR Nutrition",
    "url": f"{SITE_ORIGIN}/",
    "telephone": "+1-939-213-5748",
    "email": "abrnutritionpr@gmail.com",
    "address": {
        "@type": "PostalAddress",
        "streetAddress": "111 Calle Dufresne",
        "addressLocality": "Humacao",
        "addressRegion": "PR",
        "postalCode": "00791",
        "addressCountry": "US",
    },
    "sameAs": [
        "https://www.instagram.com/abrnutritionpr",
        "https://www.facebook.com/abrnutritionpr/",
    ],
}

AUTHOR_SCHEMA = {
    "@type": "Person",
    "name": "Lcdo. Ángel J. Belén Rivera, LND, MS",
    "alternateName": "Lcdo. Angel Belén, LND",
    "jobTitle": "Nutricionista Dietista Licenciado",
    "url": f"{SITE_ORIGIN}/#nosotros",
    "worksFor": {
        "@type": "MedicalBusiness",
        "name": "ABR Nutrition",
        "url": f"{SITE_ORIGIN}/",
    },
}


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def safe_inline_html(value: str) -> str:
    """Escapa HTML excepto etiquetas <strong> y <em> intencionales."""
    escaped = html.escape(str(value), quote=False)
    for tag in ("strong", "em"):
        escaped = escaped.replace(f"&lt;{tag}&gt;", f"<{tag}>").replace(
            f"&lt;/{tag}&gt;", f"</{tag}>"
        )
    return escaped


def json_ld_script(data: dict[str, Any]) -> str:
    raw = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'  <script type="application/ld+json">\n{raw}\n  </script>'


def article_path(post: dict[str, Any]) -> str:
    return f"/blog/articulos/{post['slug']}.html"


def article_full_url(post: dict[str, Any]) -> str:
    return f"{SITE_ORIGIN}{article_path(post)}"


def render_card_html(post: dict[str, Any]) -> str:
    href = esc(article_path(post))
    category = esc(post["category"])
    read_time = esc(post["readTime"])
    title = esc(post["title"])
    summary = esc(post["summary"])
    author = esc(post["author"])
    date_label = esc(post["date"])
    iso_date = esc(post["isoDate"])
    return f"""        <article data-category="{category}" class="article-card bg-white rounded-3xl border border-slate-200/90 shadow-sm hover:shadow-xl overflow-hidden flex flex-col justify-between">
          <div>
            <div class="h-2 bg-gradient-to-r from-abr-slate via-abr-teal to-abr-tealDark"></div>
            <div class="p-5 sm:p-7">
              <div class="flex flex-wrap items-center justify-between gap-2 text-xs mb-4">
                <span class="px-3 py-1 rounded-full bg-abr-tealLight text-abr-tealDark font-semibold">{category}</span>
                <span class="text-slate-400 font-medium">{read_time}</span>
              </div>
              <h2 class="text-xl font-bold text-abr-slate leading-snug">
                <a href="{href}" class="hover:text-abr-teal transition">{title}</a>
              </h2>
              <p class="mt-3 text-sm text-slate-600 leading-relaxed line-clamp-3">{summary}</p>
            </div>
          </div>
          <div class="px-5 sm:px-7 pb-6 pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p class="text-xs font-semibold text-slate-800">{author}</p>
              <time datetime="{iso_date}" class="block text-[11px] text-slate-400">{date_label}</time>
            </div>
            <a href="{href}" class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-abr-slate hover:bg-abr-teal text-white text-xs font-semibold transition">
              Leer artículo
              <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
              </svg>
            </a>
          </div>
        </article>"""


def render_article_page(post: dict[str, Any], all_posts: list[dict[str, Any]]) -> str:
    canonical = article_full_url(post)
    title = esc(post["title"])
    summary = esc(post["summary"])
    category = esc(post["category"])
    author = esc(post["author"])
    date_label = esc(post["date"])
    iso_date = esc(post["isoDate"])
    read_time = esc(post["readTime"])

    sections_html = "\n".join(
        f"""          <section class="mt-8">
            <h2 class="text-xl sm:text-2xl font-bold text-abr-slate mb-3">{esc(sec["heading"])}</h2>
{chr(10).join(f'            <p class="text-slate-700 leading-relaxed mb-4 text-base">{safe_inline_html(p)}</p>' for p in sec["paragraphs"])}
          </section>"""
        for sec in post.get("sections", [])
    )

    recs = post.get("practicalRecommendations") or []
    practical_html = ""
    if recs:
        rec_items = "\n".join(
            f"""              <li class="flex items-start gap-3">
                <span class="w-2 h-2 rounded-full bg-abr-teal mt-2 shrink-0"></span>
                <span>{safe_inline_html(rec)}</span>
              </li>"""
            for rec in recs
        )
        practical_html = f"""          <section class="mt-9 bg-abr-tealLight/55 border border-abr-teal/25 rounded-2xl p-6 sm:p-7">
            <div class="flex items-center gap-2.5 mb-4">
              <span class="w-8 h-8 rounded-xl bg-abr-teal text-white flex items-center justify-center shrink-0">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" />
                </svg>
              </span>
              <h2 class="text-lg sm:text-xl font-bold text-abr-slate">Recomendaciones Nutricionales Prácticas para Puerto Rico</h2>
            </div>
            <ul class="space-y-3 text-sm sm:text-base text-slate-700 leading-relaxed">
{rec_items}
            </ul>
          </section>"""

    sup = post.get("supplementRecommendation")
    supplement_html = ""
    if sup:
        benefits_html = "\n".join(
            f"""                <li class="flex items-start gap-2.5 text-sm text-slate-800 font-medium">
                  <svg class="w-5 h-5 text-abr-teal shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span>{esc(b)}</span>
                </li>"""
            for b in sup.get("benefits", [])
        )
        badges_html = "\n".join(
            f"""                <span class="px-3 py-1 rounded-full bg-white border border-slate-200 text-slate-700 text-xs font-semibold">✓ {esc(badge)}</span>"""
            for badge in sup.get("trustBadges", [])
        )
        supplement_html = f"""          <section class="mt-10 rounded-3xl overflow-hidden border-2 border-abr-teal shadow-xl bg-white">
            <div class="bg-abr-slate px-6 py-4 sm:px-8 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800">
              <div class="flex items-center gap-2">
                <span class="inline-block w-2.5 h-2.5 rounded-full bg-abr-teal"></span>
                <span class="text-xs font-bold uppercase tracking-wider text-abr-teal">{esc(sup["eyebrow"])}</span>
              </div>
              <span class="px-3 py-1 rounded-full bg-white/10 text-white text-[11px] font-semibold">
                Dispensario Oficial Fullscript
              </span>
            </div>

            <div class="p-6 sm:p-8 bg-gradient-to-br from-white via-slate-50 to-abr-tealLight/45">
              <h2 class="text-xl sm:text-2xl font-extrabold text-abr-slate leading-snug">{esc(sup["title"])}</h2>
              <p class="mt-3 text-sm sm:text-base text-slate-700 leading-relaxed">{esc(sup["clinicalNote"])}</p>

              <div class="mt-4 p-4 rounded-2xl bg-amber-50/90 border border-amber-200/90 flex items-start gap-3">
                <svg class="w-5 h-5 text-amber-600 shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                <p class="text-xs sm:text-sm text-amber-950 font-medium leading-relaxed">{esc(sup["lossAversionNote"])}</p>
              </div>

              <ul class="mt-5 space-y-2.5">
{benefits_html}
              </ul>

              <div class="mt-5 flex flex-wrap gap-2">
{badges_html}
              </div>

              <div class="mt-7 flex flex-col sm:flex-row sm:items-center gap-4">
                <a
                  href="{esc(sup["shopUrl"])}"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="cta-pulse w-full sm:w-auto inline-flex items-center justify-center text-center gap-2.5 px-6 sm:px-7 py-4 rounded-2xl bg-abr-teal hover:bg-abr-tealDark text-white font-extrabold text-sm sm:text-base transition transform hover:-translate-y-0.5"
                >
                  <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
                  </svg>
                  <span>{esc(sup["ctaLabel"])}</span>
                </a>
              </div>
              <p class="mt-3 text-xs text-slate-500 font-medium">{esc(sup["microGuarantee"])}</p>
            </div>
          </section>"""

    references_html = "\n".join(
        f'            <li class="pl-1">{esc(ref)}</li>' for ref in post.get("references", [])
    )

    related = [p for p in all_posts if p["slug"] != post["slug"]][:3]
    related_html = ""
    if related:
        related_cards = "\n".join(
            f"""          <a href="{esc(article_path(r))}" class="block bg-white rounded-2xl p-5 border border-slate-200/90 hover:border-abr-teal/60 hover:shadow-md transition">
            <span class="inline-block px-2.5 py-0.5 rounded-full bg-abr-tealLight text-abr-tealDark text-[11px] font-semibold">{esc(r["category"])}</span>
            <h3 class="mt-2.5 text-sm font-bold text-abr-slate leading-snug">{esc(r["title"])}</h3>
            <p class="mt-2 text-xs text-slate-500">{esc(r["date"])} • {esc(r["readTime"])}</p>
          </a>"""
            for r in related
        )
        related_html = f"""      <section class="mt-12" aria-labelledby="related-heading">
        <h2 id="related-heading" class="text-lg sm:text-xl font-bold text-abr-slate mb-4">Otras guías clínicas de ABR Nutrition</h2>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
{related_cards}
        </div>
      </section>"""

    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": ["MedicalWebPage", "BlogPosting"],
                "@id": f"{canonical}#article",
                "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
                "headline": post["title"],
                "description": post["summary"],
                "inLanguage": "es-PR",
                "articleSection": post["category"],
                "datePublished": post["isoDate"],
                "dateModified": post["isoDate"],
                "author": AUTHOR_SCHEMA,
                "reviewedBy": AUTHOR_SCHEMA,
                "publisher": PUBLISHER_SCHEMA,
                "audience": {
                    "@type": "PeopleAudience",
                    "geographicArea": {
                        "@type": "AdministrativeArea",
                        "name": "Puerto Rico",
                    },
                },
                "citation": post.get("references", []),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Inicio",
                        "item": f"{SITE_ORIGIN}/",
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Blog",
                        "item": BLOG_URL,
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": post["title"],
                        "item": canonical,
                    },
                ],
            },
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="es-PR">
<head>
{GA_SNIPPET}
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} | ABR Nutrition</title>
  <meta name="description" content="{summary}" />
  <meta name="author" content="{author}" />
  <meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large" />
  <link rel="canonical" href="{esc(canonical)}" />
  <meta property="og:type" content="article" />
  <meta property="og:locale" content="es_PR" />
  <meta property="og:site_name" content="ABR Nutrition" />
  <meta property="og:title" content="{title} | ABR Nutrition" />
  <meta property="og:description" content="{summary}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="article:published_time" content="{iso_date}" />
  <meta property="article:section" content="{category}" />
  <meta property="article:author" content="{author}" />
  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content="{title} | ABR Nutrition" />
  <meta name="twitter:description" content="{summary}" />
{json_ld_script(schema)}
{TAILWIND_HEAD}
</head>
<body class="bg-slate-50 text-slate-800 font-sans antialiased overflow-x-hidden selection:bg-abr-teal/20 selection:text-abr-slate">

{HEADER_HTML}

  <main class="pb-20 pt-8 px-4 sm:px-6 lg:px-8">
    <div class="max-w-3xl mx-auto">
      <nav aria-label="Ruta de navegación" class="flex flex-wrap items-center gap-2 text-xs text-slate-500 mb-4">
        <a href="{SITE_ORIGIN}/" class="hover:text-abr-teal transition">Inicio</a>
        <span>/</span>
        <a href="/blog/" class="hover:text-abr-teal transition">Blog</a>
        <span>/</span>
        <span class="text-slate-700 font-medium">{category}</span>
      </nav>

      <a
        href="/blog/"
        class="inline-flex items-center gap-2 text-sm font-semibold text-abr-tealDark hover:text-abr-teal mb-6"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
        </svg>
        Volver al listado del blog
      </a>

      <article class="bg-white rounded-3xl p-6 sm:p-10 lg:p-12 shadow-sm border border-slate-200/90">
        <header class="border-b border-slate-200 pb-6">
          <div class="flex flex-wrap items-center gap-3 text-xs font-semibold">
            <span class="px-3 py-1 rounded-full bg-abr-tealLight text-abr-tealDark">{category}</span>
            <time datetime="{iso_date}" class="text-slate-500">{date_label}</time>
            <span class="text-slate-400">•</span>
            <span class="text-slate-500">{read_time}</span>
          </div>
          <h1 class="mt-4 text-2xl sm:text-3xl lg:text-4xl font-extrabold text-abr-slate leading-tight">
            {title}
          </h1>
          <div class="mt-5 flex items-center gap-3">
            <div class="w-10 h-10 shrink-0 rounded-full bg-abr-slate text-white font-bold text-sm flex items-center justify-center">
              AB
            </div>
            <div>
              <p class="text-sm font-bold text-abr-slate">{author}</p>
              <p class="text-xs text-slate-500">Nutrición Clínica Especializada • ABR Nutrition (Puerto Rico)</p>
            </div>
          </div>
        </header>

        <div class="mt-6">
          <p class="text-base sm:text-lg text-slate-700 font-medium leading-relaxed bg-slate-50 p-4 sm:p-5 rounded-2xl border-l-4 border-abr-teal">
            {summary}
          </p>
{sections_html}
{practical_html}
{supplement_html}
        </div>

        <footer class="mt-12 pt-8 border-t border-slate-200">
          <h2 class="text-base font-bold text-abr-slate uppercase tracking-wider mb-3">
            Referencias Clínicas y Regulatorias Validadas
          </h2>
          <ol class="list-decimal list-inside space-y-2.5 text-xs sm:text-sm text-slate-600 leading-relaxed bg-slate-50 p-4 sm:p-5 rounded-2xl border border-slate-200/80 break-words">
{references_html}
          </ol>

          <div class="mt-8 p-6 rounded-2xl bg-abr-slate text-white flex flex-col sm:flex-row items-center justify-between gap-4 text-center sm:text-left">
            <div>
              <p class="text-sm font-bold">¿Deseas un plan nutricional adaptado a tus laboratorios?</p>
              <p class="text-xs text-slate-300 mt-0.5">Agenda tu consulta clínica con el Lcdo. Angel Belén en ABR Nutrition.</p>
            </div>
            <a
              href="{SITE_ORIGIN}/#cita"
              class="shrink-0 px-5 py-2.5 rounded-xl bg-abr-teal hover:bg-abr-tealDark text-white text-xs font-bold transition"
            >
              Ir a Contacto
            </a>
          </div>
        </footer>
      </article>

{related_html}
    </div>
  </main>

{FOOTER_HTML}

  <script>
    function toggleMobileMenu() {{
      const menu = document.getElementById('mobileMenu');
      menu.classList.toggle('hidden');
    }}
  </script>
</body>
</html>
"""


def render_blog_index(posts: list[dict[str, Any]]) -> str:
    categories: list[str] = ["Todas"]
    for post in posts:
        cat = post["category"]
        if cat not in categories:
            categories.append(cat)

    cat_buttons = "\n".join(
        f"""          <button onclick="filterPosts({json.dumps(cat, ensure_ascii=False)})" data-cat="{esc(cat)}" class="cat-btn px-4 py-2 rounded-full text-xs sm:text-sm {'font-semibold bg-abr-slate text-white shadow-sm' if cat == 'Todas' else 'font-medium bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'} transition cursor-pointer">
            {esc(cat)}
          </button>"""
        for cat in categories
    )

    static_cards = "\n".join(render_card_html(p) for p in posts)

    blog_description = (
        "Guías semanales de nutrición clínica basadas en evidencia científica por el "
        "Lcdo. Angel Belén, LND en Puerto Rico: resistencia a la insulina, prediabetes, "
        "terapias GLP-1, hipertensión y micronutrientes."
    )

    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Blog",
                "@id": f"{BLOG_URL}#blog",
                "name": "Blog de Nutrición Clínica | ABR Nutrition",
                "description": blog_description,
                "url": BLOG_URL,
                "inLanguage": "es-PR",
                "publisher": PUBLISHER_SCHEMA,
                "author": AUTHOR_SCHEMA,
                "blogPost": [
                    {
                        "@type": "BlogPosting",
                        "headline": p["title"],
                        "description": p["summary"],
                        "url": article_full_url(p),
                        "datePublished": p["isoDate"],
                        "author": AUTHOR_SCHEMA,
                    }
                    for p in posts
                ],
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Inicio",
                        "item": f"{SITE_ORIGIN}/",
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Blog",
                        "item": BLOG_URL,
                    },
                ],
            },
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="es-PR">
<head>
{GA_SNIPPET}
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Blog de Nutrición Clínica en Puerto Rico | ABR Nutrition</title>
  <meta name="description" content="{esc(blog_description)}" />
  <meta name="author" content="Lcdo. Angel Belén, LND" />
  <meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large" />
  <link rel="canonical" href="{BLOG_URL}" />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="es_PR" />
  <meta property="og:site_name" content="ABR Nutrition" />
  <meta property="og:title" content="Blog de Nutrición Clínica en Puerto Rico | ABR Nutrition" />
  <meta property="og:description" content="{esc(blog_description)}" />
  <meta property="og:url" content="{BLOG_URL}" />
  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content="Blog de Nutrición Clínica en Puerto Rico | ABR Nutrition" />
  <meta name="twitter:description" content="{esc(blog_description)}" />
{json_ld_script(schema)}
{TAILWIND_HEAD}
</head>
<body class="bg-slate-50 text-slate-800 font-sans antialiased overflow-x-hidden selection:bg-abr-teal/20 selection:text-abr-slate">

{HEADER_HTML}

  <main id="blogListView" class="pb-20">
    <!-- Encabezado Editorial -->
    <section class="bg-gradient-to-b from-white via-[#F4FCFD] to-slate-50 pt-12 pb-10 px-4 sm:px-6 lg:px-8 border-b border-slate-200/60">
      <div class="max-w-4xl mx-auto text-center">
        <span class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-abr-tealLight text-abr-tealDark text-xs font-semibold tracking-wide uppercase mb-4">
          <span class="w-1.5 h-1.5 rounded-full bg-abr-teal"></span>
          Nutrición Clínica · Puerto Rico
        </span>
        <h1 class="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-abr-slate tracking-tight leading-tight">
          Ciencia clara para cuidar tu salud <span class="text-abr-teal">desde tu mesa</span>
        </h1>
        <p class="mt-4 text-base sm:text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
          Guías prácticas de nutrición clínica redactadas por el <strong class="text-slate-800">Lcdo. Angel Belén, LND</strong> — basadas en estudios clínicos y adaptadas a la realidad y los alimentos de Puerto Rico.
        </p>

        <!-- Sellos de confianza -->
        <div class="mt-5 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-xs sm:text-sm font-medium text-slate-600">
          <span class="inline-flex items-center gap-1.5"><span class="text-abr-teal font-bold">✓</span> Evidencia clínica validada</span>
          <span class="inline-flex items-center gap-1.5"><span class="text-abr-teal font-bold">✓</span> Guías semanales</span>
          <span class="inline-flex items-center gap-1.5"><span class="text-abr-teal font-bold">✓</span> Adaptado a Puerto Rico</span>
        </div>

        <!-- Filtros por categoría -->
        <div id="categoryFilters" class="mt-8 flex flex-wrap items-center justify-center gap-2">
{cat_buttons}
        </div>
      </div>
    </section>

    <!-- Cuadrícula de Artículos (pre-renderizada en HTML estático para SEO + filtrable) -->
    <section class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 mt-10">
      <div id="postsGrid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
{static_cards}
      </div>
    </section>

    <!-- Banner de Consulta Clínica Individualizada -->
    <section class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 mt-16">
      <div class="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-6">
        <div class="max-w-xl text-center md:text-left">
          <p class="text-xs font-bold uppercase tracking-wider text-abr-teal">Atención Nutricional Personalizada</p>
          <h2 class="text-2xl font-bold text-abr-slate mt-1">¿Necesitas orientación individualizada para tu caso clínico?</h2>
          <p class="text-sm text-slate-600 mt-2 leading-relaxed">
            Agenda tu evaluación nutricional con el <strong>Lcdo. Angel Belén, LND</strong> en <strong>ABR Nutrition</strong> para diseñar un plan adaptado a tus laboratorios, historial médico y estilo de vida en Puerto Rico.
          </p>
        </div>
        <a
          href="{SITE_ORIGIN}/#cita"
          class="shrink-0 inline-flex items-center gap-2 px-6 py-3.5 rounded-2xl bg-abr-teal hover:bg-abr-tealDark text-white font-semibold text-sm shadow-md transition"
        >
          Ir a Contacto
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3" />
          </svg>
        </a>
      </div>
    </section>
  </main>

{FOOTER_HTML}

  <script>
    function filterPosts(category) {{
      document.querySelectorAll('.cat-btn').forEach((btn) => {{
        if (btn.dataset.cat === category) {{
          btn.className = 'cat-btn px-4 py-2 rounded-full text-xs sm:text-sm font-semibold bg-abr-slate text-white shadow-sm transition cursor-pointer';
        }} else {{
          btn.className = 'cat-btn px-4 py-2 rounded-full text-xs sm:text-sm font-medium bg-white text-slate-600 hover:bg-slate-100 border border-slate-200 transition cursor-pointer';
        }}
      }});

      document.querySelectorAll('#postsGrid article[data-category]').forEach((card) => {{
        if (category === 'Todas' || card.dataset.category === category) {{
          card.classList.remove('hidden');
        }} else {{
          card.classList.add('hidden');
        }}
      }});
    }}

    function toggleMobileMenu() {{
      const menu = document.getElementById('mobileMenu');
      menu.classList.toggle('hidden');
    }}
  </script>
</body>
</html>
"""


def render_sitemap(posts: list[dict[str, Any]]) -> str:
    latest_date = max((p["isoDate"] for p in posts), default="2026-12-01")
    entries = [
        f"""  <url>
    <loc>{SITE_ORIGIN}/</loc>
    <lastmod>{latest_date}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>""",
        f"""  <url>
    <loc>{BLOG_URL}</loc>
    <lastmod>{latest_date}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>""",
    ]
    for post in posts:
        entries.append(
            f"""  <url>
    <loc>{esc(article_full_url(post))}</loc>
    <lastmod>{esc(post["isoDate"])}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>"""
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


def render_robots() -> str:
    return (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {SITE_ORIGIN}/sitemap.xml\n"
    )


def main() -> None:
    with POSTS_JSON.open("r", encoding="utf-8") as f:
        posts = json.load(f)

    assert isinstance(posts, list) and len(posts) > 0, "blog/posts.json vacío o inválido"

    # Normalizar el campo url en posts.json si hiciera falta
    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
    generated_files = set()

    for post in posts:
        slug = post["slug"]
        assert re.fullmatch(r"[a-z0-9-]+", slug), f"Slug inválido: {slug}"
        target = ARTICLES_DIR / f"{slug}.html"
        target.write_text(render_article_page(post, posts), encoding="utf-8")
        generated_files.add(target.name)

    # Limpiar páginas huérfanas si algún artículo se eliminó de posts.json
    for existing in ARTICLES_DIR.glob("*.html"):
        if existing.name not in generated_files:
            existing.unlink()

    (BLOG_DIR / "index.html").write_text(render_blog_index(posts), encoding="utf-8")
    (REPO_ROOT / "sitemap.xml").write_text(render_sitemap(posts), encoding="utf-8")
    (REPO_ROOT / "robots.txt").write_text(render_robots(), encoding="utf-8")

    print(
        f"SEO build OK: {len(posts)} artículos estáticos, blog/index.html, sitemap.xml y robots.txt."
    )


if __name__ == "__main__":
    main()
