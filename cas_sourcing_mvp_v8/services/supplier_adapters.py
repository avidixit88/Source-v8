from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
import re

PRICE_PUBLIC = "Public price extracted"
PRICE_SNIPPET = "Search-snippet price only"
PRICE_LOGIN = "Login/account price required"
PRICE_QUOTE = "Quote required"
PRICE_HIDDEN = "No public price detected"
PRICE_FAILED = "Extraction failed"

CATALOG_PATTERNS = [
    re.compile(r"\b(?:catalog|cat\.?|sku|item|part|product)\s*(?:no\.?|number|#)?\s*[:#-]?\s*([A-Z0-9][A-Z0-9._/-]{3,35})\b", re.I),
    re.compile(r"/([A-Z]{1,6}\d{3,}[A-Z0-9-]*)\b", re.I),
]

QUOTE_RE = re.compile(r"(?i)(request\s+a?\s*quote|ask\s+for\s+quotation|quote\s+only|bulk\s+inquiry|pricing\s+on\s+request|price\s+on\s+request|please\s+inquire|inquiry\s+price|inquire)")
LOGIN_RE = re.compile(r"(?i)(sign\s*in\s*(?:or\s*register)?\s*to\s*(?:check|view|see)\s*(?:your\s*)?price|login\s*to\s*view\s*price|log\s*in\s*to\s*view\s*price|account\s*specific\s*price|your\s*price)")
PRICE_RE = re.compile(r"(?:US\$|\$)\s?([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?|[0-9]+(?:\.[0-9]{2})?)|\b([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?)\s?(?:USD)\b", re.I)

@dataclass(frozen=True)
class SupplierAdapter:
    name: str
    domains: tuple[str, ...]
    search_url_templates: tuple[str, ...]
    notes: str
    public_price_likelihood: str = "mixed"  # high, medium, low, directory, marketplace
    search_priority: int = 50
    source_tier: str = "standard"  # price_first, marketplace, login_gated, directory

    def matches(self, url: str) -> bool:
        host = urlparse(url).netloc.lower().replace("www.", "")
        return any(domain in host for domain in self.domains)

# v8 source strategy: prioritize suppliers/search pages that routinely expose public pack/price/stock rows.
# Login-gated distributors are retained, but searched later and labeled accordingly.
ADAPTERS: tuple[SupplierAdapter, ...] = (
    # Public-price-friendly bioactive / reference / small-molecule catalogs
    SupplierAdapter("MedChemExpress", ("medchemexpress.com",), ("https://www.medchemexpress.com/search.html?q={cas}", "https://www.medchemexpress.com/cas/{cas}.html"), "Many pages expose Size, Price, Stock tables in public HTML/search snippets.", "high", 120, "price_first"),
    SupplierAdapter("TargetMol", ("targetmol.com",), ("https://www.targetmol.com/search?keyword={cas}",), "Often exposes Pack Size, Price, USA/Global Stock rows publicly.", "high", 118, "price_first"),
    SupplierAdapter("SelleckChem", ("selleckchem.com",), ("https://www.selleckchem.com/search.html?searchDTO.searchParam={cas}",), "Often exposes Size, Price, Stock rows for bioactive compounds.", "high", 116, "price_first"),
    SupplierAdapter("Cayman Chemical", ("caymanchem.com",), ("https://www.caymanchem.com/search?q={cas}",), "Often exposes product/item pages with price and availability.", "high", 114, "price_first"),
    SupplierAdapter("Adooq", ("adooq.com",), ("https://www.adooq.com/catalogsearch/result/?q={cas}", "https://www.adooq.com/search?q={cas}"), "Magento-style pages commonly expose grouped Size, Price, Stock rows.", "high", 112, "price_first"),
    SupplierAdapter("ApexBio", ("apexbt.com",), ("https://www.apexbt.com/search?q={cas}", "https://www.apexbt.com/catalogsearch/result/?q={cas}"), "Often exposes grouped Size, Price, Stock rows in public page text.", "high", 110, "price_first"),
    SupplierAdapter("GLP Bio", ("glpbio.com",), ("https://www.glpbio.com/catalogsearch/result/?q={cas}", "https://www.glpbio.com/search?q={cas}"), "Often exposes Size, Price, Stock rows publicly.", "high", 108, "price_first"),
    SupplierAdapter("AbMole", ("abmole.com",), ("https://www.abmole.com/catalogsearch/result/?q={cas}", "https://www.abmole.com/search?q={cas}"), "Often exposes Size, Price, Availability rows publicly.", "high", 106, "price_first"),
    SupplierAdapter("ChemFaces", ("chemfaces.com",), ("https://www.chemfaces.com/search/?q={cas}", "https://www.chemfaces.com/search?q={cas}"), "Natural products catalog often exposes Size /Price /Stock rows.", "high", 104, "price_first"),
    SupplierAdapter("BioCrick", ("biocrick.com",), ("https://www.biocrick.com/search?keyword={cas}", "https://biocrick.com/search?keyword={cas}"), "Natural product/reference catalog; public price rows appear on many pages.", "medium", 102, "price_first"),
    SupplierAdapter("CSNpharm", ("csnpharm.com",), ("https://csnpharm.com/search?q={cas}", "https://csnpharm.com/products/{cas}.html"), "Often has Size/Price/VIP/Stock tables; some prices are login-gated or encoded.", "medium", 100, "price_first"),
    SupplierAdapter("InvivoChem", ("invivochem.com",), ("https://www.invivochem.com/catalogsearch/result/?q={cas}", "https://www.invivochem.com/search?q={cas}"), "Often shows sizes but price may be hidden as '-' for many products.", "medium", 98, "price_first"),

    # Marketplaces / aggregators with useful pack/price potential
    SupplierAdapter("MolPort", ("molport.com",), ("https://www.molport.com/shop/find-chemicals-by-cas-number/{cas}",), "Marketplace-style supplier aggregation; database/API has pack size, lead time, price range fields.", "high", 94, "marketplace"),
    SupplierAdapter("eMolecules", ("emolecules.com",), ("https://search.emolecules.com/search/#?query={cas}", "https://www.emolecules.com/search/#?query={cas}"), "Marketplace/catalog with huge in-stock chemical space; robust pricing may require JS/API/account access.", "medium", 92, "marketplace"),
    SupplierAdapter("Ambeed", ("ambeed.com",), ("https://www.ambeed.com/search.html?search={cas}", "https://www.ambeed.com/products/{cas}.html"), "Building-block/intermediate catalog; HTML often exposes product metadata and stock; price may render through JS/login.", "medium", 90, "marketplace"),

    # Specialty organic/building block suppliers; mixed public-price behavior
    SupplierAdapter("TCI Chemicals", ("tcichemicals.com",), ("https://www.tcichemicals.com/US/en/search?text={cas}",), "Good reagent catalog; public pack/price varies by region/session.", "medium", 84, "standard"),
    SupplierAdapter("Chem-Impex", ("chemimpex.com",), ("https://www.chemimpex.com/search?search={cas}",), "Specialty catalog; often quote/public mixed.", "medium", 82, "standard"),
    SupplierAdapter("Combi-Blocks", ("combi-blocks.com",), ("https://www.combi-blocks.com/cgi-bin/find.cgi?search={cas}",), "Building-block catalog; pricing may be public or quote/login dependent.", "medium", 80, "standard"),
    SupplierAdapter("Oakwood Chemical", ("oakwoodchemical.com",), ("https://oakwoodchemical.com/Search?term={cas}",), "Specialty chemical catalog; public price availability varies.", "medium", 78, "standard"),
    SupplierAdapter("BLD Pharm", ("bldpharm.com",), ("https://www.bldpharm.com/search?search={cas}",), "Building-block catalog; relevant for advanced organic intermediates.", "medium", 76, "standard"),
    SupplierAdapter("A2B Chem", ("a2bchem.com",), ("https://www.a2bchem.com/search.aspx?search={cas}",), "Building-block catalog; useful supplier candidate source.", "medium", 74, "standard"),
    SupplierAdapter("Enamine", ("enaminestore.com", "enamine.net"), ("https://enaminestore.com/catalogsearch/result/?q={cas}",), "Screening/building-block catalog; quote/API may be needed for reliable pricing.", "medium", 72, "standard"),

    # Login/account-gated large distributors: valuable supplier evidence, not first price source
    SupplierAdapter("Fisher Scientific", ("fishersci.com",), ("https://www.fishersci.com/us/en/catalog/search/products?keyword={cas}", "https://www.fishersci.com/us/en/browse/cas/{cas}"), "Large catalog; prices are frequently account/login specific.", "low", 55, "login_gated"),
    SupplierAdapter("Thermo Fisher / Alfa Aesar", ("thermofisher.com", "alfa.com"), ("https://www.thermofisher.com/search/results?keyword={cas}",), "Thermo/Alfa/Acros often require JS/account-aware pricing.", "low", 54, "login_gated"),
    SupplierAdapter("Sigma-Aldrich", ("sigmaaldrich.com", "milliporesigma.com"), ("https://www.sigmaaldrich.com/US/en/search/{cas}",), "Strong catalog coverage; prices are often country/account/session dependent.", "low", 53, "login_gated"),
    SupplierAdapter("VWR / Avantor", ("vwr.com", "avantorsciences.com"), ("https://us.vwr.com/store/search?keyword={cas}",), "Distributor catalog; pricing often account-specific.", "low", 52, "login_gated"),

    # Supplier directories: excellent for RFQ breadth, not public-price source of truth
    SupplierAdapter("ChemicalBook", ("chemicalbook.com",), ("https://www.chemicalbook.com/Search_EN.aspx?keyword={cas}",), "B2B marketplace/directory; useful for supplier discovery/RFQ shortlist.", "directory", 44, "directory"),
    SupplierAdapter("ChemBlink", ("chemblink.com",), ("https://www.chemblink.com/search.aspx?search={cas}",), "Supplier directory; useful discovery, pricing usually not source-of-truth.", "directory", 42, "directory"),
    SupplierAdapter("ChemExper", ("chemexper.com",), ("https://www.chemexper.com/search/cas/{cas}.html",), "Chemical/supplier directory; useful for supplier discovery, not reliable pricing.", "directory", 40, "directory"),
    SupplierAdapter("LookChem", ("lookchem.com",), ("https://www.lookchem.com/cas-{cas}.html",), "Supplier directory; useful RFQ lead source.", "directory", 38, "directory"),
)

PUBLIC_PRICE_SUPPLIERS = tuple(a.name for a in ADAPTERS if a.source_tier == "price_first")


def adapter_for_url(url: str) -> SupplierAdapter | None:
    for adapter in ADAPTERS:
        if adapter.matches(url):
            return adapter
    return None


def supplier_name_for_url(url: str, fallback: str = "Unknown supplier") -> str:
    adapter = adapter_for_url(url)
    if adapter:
        return adapter.name
    host = urlparse(url).netloc.lower().replace("www.", "")
    return host.split(".")[0].replace("-", " ").title() if host else fallback


def direct_search_results(cas: str, tier: str | None = None):
    from services.search_service import SearchResult
    out = []
    adapters = [a for a in ADAPTERS if tier is None or a.source_tier == tier]
    for adapter in sorted(adapters, key=lambda a: a.search_priority, reverse=True):
        for template in adapter.search_url_templates:
            out.append(SearchResult(
                title=f"{adapter.name} CAS search",
                url=template.format(cas=cas),
                snippet=f"Adapter seed v8. Tier: {adapter.source_tier}. Public-price likelihood: {adapter.public_price_likelihood}. {adapter.notes}",
                source=f"adapter_seed_v8_{adapter.source_tier}",
                supplier_hint=adapter.name,
            ))
    return out


def canonicalize_url(url: str) -> str:
    parsed = urlparse(url)
    query_pairs = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() not in {"keyword", "search", "q", "text", "utm_source", "utm_medium", "utm_campaign", "srsltid"}]
    return urlunparse((parsed.scheme, parsed.netloc.lower().replace("www.", ""), parsed.path.rstrip("/"), "", urlencode(query_pairs), ""))


def extract_catalog_number(*texts: str) -> str | None:
    hay = " | ".join(t for t in texts if t)
    for pattern in CATALOG_PATTERNS:
        m = pattern.search(hay)
        if m:
            token = m.group(1).strip().strip(".,;:)")
            if len(token) >= 4 and not re.fullmatch(r"\d{2,7}-\d{2}-\d", token):
                return token[:60]
    return None


def extract_snippet_price(snippet: str) -> float | None:
    m = PRICE_RE.search(snippet or "")
    if not m:
        return None
    try:
        return float((m.group(1) or m.group(2)).replace(",", ""))
    except Exception:
        return None


def classify_price_visibility(listed_price: float | None, text: str = "", snippet_price: float | None = None, extraction_status: str = "success") -> str:
    hay = text or ""
    if extraction_status.startswith("failed"):
        return PRICE_FAILED
    if listed_price is not None:
        return PRICE_PUBLIC
    if snippet_price is not None:
        return PRICE_SNIPPET
    if LOGIN_RE.search(hay):
        return PRICE_LOGIN
    if QUOTE_RE.search(hay):
        return PRICE_QUOTE
    return PRICE_HIDDEN


def best_action_for_status(price_visibility_status: str) -> str:
    if price_visibility_status == PRICE_PUBLIC:
        return "Use as catalog price evidence"
    if price_visibility_status == PRICE_SNIPPET:
        return "Open source and verify snippet price"
    if price_visibility_status == PRICE_LOGIN:
        return "Login/check account price or RFQ"
    if price_visibility_status == PRICE_QUOTE:
        return "Send RFQ"
    if price_visibility_status == PRICE_FAILED:
        return "Open source manually"
    return "Check source / RFQ"
