# Ticket Closed website

Static site built from this repo. It shows posts from December 2026 on that the month CSVs mark as posted. It posts nothing to social media. The share image and favicons in site/static/ are drawn by site/make_brand_assets.py; rerun it only when the art changes.
Not turned on yet: the workflow runs only once this is on `main` and Pages is enabled.

- `build_site.py`: `python3 site/build_site.py --repo . --out <folder> --live` (needs Pillow)
- `index.html`: page template
- `../.github/workflows/pages.yml`: rebuilds when a CSV changes and after each post time

## Turn it on (owner)

1. Buy the domain and merge this branch into `main`.
2. GitHub repo > Settings > Pages > Source: **GitHub Actions**, then enter the custom domain and save.
3. DNS (Cloudflare, "DNS only"): `A` records for the root to 185.199.108.153, 185.199.109.153,
   185.199.110.153, 185.199.111.153; `CNAME` `www` to `<account>.github.io`.
4. When GitHub offers it, turn on **Enforce HTTPS**.

No CNAME file is needed when Pages is published by a workflow.
The published site limit is 1 GB; Reel videos are copied into it, so check the size once a year.

## Story form and privacy page
- `/submit/` and `/privacy/` are built from `site/pages/*.html` inside `site/page.html` by `episode_pages.py`.
- The form posts straight to Jotform form 263638084814060 (the owner's account). Stories stay in Jotform; nothing reads them into the site or any poster.
- Jotform free plan: 100 submissions a month. If you change a field there, update the field names in `site/pages/submit.html`.

## Google Search Console
- The `google-site-verification` meta tag in `site/index.html` proves ownership. Removing it un-verifies the property.
