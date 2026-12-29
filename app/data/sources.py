"""
APPROVED LEGAL SOURCES - the ONLY websites LexWarden is allowed to look at.

THIS FILE IS MEANT TO BE EDITED BY LAWYERS. Add or remove website domains below, commit to
GitHub, and the next refresh uses the new list (about once a week, or straight away after a
change). Nothing is ever searched outside these domains - no general Google-style search.

Privacy: the searches use only fixed topic words from the checklists in playbooks.py
(for example "Limitation of liability SaaS agreement standard clause"). No text from any
uploaded contract is ever sent to the search service.
"""

# Used for every document type
ALLOWED_DOMAINS = [
    "commonpaper.com",     # open standard SaaS / NDA / DPA agreements with plain-English notes
    "bonterms.com",        # open standard cloud-service terms
    "law.cornell.edu",     # Cornell Legal Information Institute: statutes and legal dictionary (US)
    "lawinsider.com",      # searchable library of real clauses and definitions
    "nolo.com",            # plain-English legal explanations
]

# Extra sources used only for one document type
EXTRA_DOMAINS_BY_TYPE = {
    "terms_of_service": ["ftc.gov", "gdpr-info.eu"],   # consumer-protection guidance, data-protection text
    "vendor_agreement": ["sec.gov"],                    # real executed agreements filed as EDGAR exhibits
    "nda": ["sec.gov"],
    "employment_agreement": ["sec.gov"],   # real executive employment agreements filed as EDGAR exhibits. For other countries add their labour-law sites, e.g. "indiacode.nic.in"
    "other": [],
}

# JURISDICTION: the list above is mostly US / international. If your contracts fall under
# another country's law, add that country's official legal sites, for example:
#   "indiacode.nic.in"   (Indian statutes, including the Indian Contract Act, 1872)
#   "legislation.gov.uk" (UK statutes)
#   "eur-lex.europa.eu"  (EU law)

RESULTS_PER_TOPIC = 2        # sources kept per checklist topic
REFRESH_DAYS = 7             # how long saved results are reused before searching again


def domains_for(doc_type: str) -> list[str]:
    seen, out = set(), []
    for d in ALLOWED_DOMAINS + EXTRA_DOMAINS_BY_TYPE.get(doc_type, []):
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out
