"""Verified official Singapore government source registry and thresholds."""

from __future__ import annotations

HTTP_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

HTTP_TIMEOUT_SECONDS = 12

# Verified official Singapore Government Telegram channels.
# The fetcher also enforces that the channel page displays Telegram's verified-icon.
VERIFIED_TELEGRAM_CHANNELS = [
    {
        "handle": "PUBFloodAlerts",
        "agency_acronym": "PUB",
        "agency_full_name": "PUB, Singapore's National Water Agency",
        "channel_label": "Official Telegram (@PUBFloodAlerts)",
        "default_category": "Weather",
    },
    {
        "handle": "Govsg",
        "agency_acronym": "Gov.sg",
        "agency_full_name": "Government of Singapore (Gov.sg)",
        "channel_label": "Official Telegram (@Govsg)",
        "default_category": "",
    },
    {
        "handle": "LTASingapore",
        "agency_acronym": "LTA",
        "agency_full_name": "Land Transport Authority",
        "channel_label": "Official Telegram (@LTASingapore)",
        "default_category": "Transport",
    },
    {
        "handle": "SingaporeHDB",
        "agency_acronym": "HDB",
        "agency_full_name": "Housing & Development Board",
        "channel_label": "Official Telegram (@SingaporeHDB)",
        "default_category": "Policy",
    },
    {
        "handle": "CPFBoard",
        "agency_acronym": "CPF",
        "agency_full_name": "Central Provident Fund Board",
        "channel_label": "Official Telegram (@CPFBoard)",
        "default_category": "Policy",
    },
    {
        "handle": "MTISingapore",
        "agency_acronym": "MTI",
        "agency_full_name": "Ministry of Trade and Industry",
        "channel_label": "Official Telegram (@MTISingapore)",
        "default_category": "Policy",
    },
]

# Official Isomer Next.js government advisory & newsroom pages.
ISOMER_SOURCES = [
    {
        "name": "csa_alerts",
        "url": "https://www.csa.gov.sg/alerts-and-advisories/alerts/",
        "base_url": "https://www.csa.gov.sg",
        "href_prefix": "/alerts-and-advisories/alerts/",
        "agency_acronym": "CSA",
        "agency_full_name": "Cyber Security Agency of Singapore (SingCERT)",
        "channel_label": "CSA SingCERT Alerts (csa.gov.sg)",
        "default_category": "Scam & Cyber",
    },
    {
        "name": "csa_advisories",
        "url": "https://www.csa.gov.sg/alerts-and-advisories/advisories/",
        "base_url": "https://www.csa.gov.sg",
        "href_prefix": "/alerts-and-advisories/advisories/",
        "agency_acronym": "CSA",
        "agency_full_name": "Cyber Security Agency of Singapore (SingCERT)",
        "channel_label": "CSA Advisories (csa.gov.sg)",
        "default_category": "Scam & Cyber",
    },
    {
        "name": "csa_press",
        "url": "https://www.csa.gov.sg/news-events/press-releases/",
        "base_url": "https://www.csa.gov.sg",
        "href_prefix": "/news-events/press-releases/",
        "agency_acronym": "CSA",
        "agency_full_name": "Cyber Security Agency of Singapore",
        "channel_label": "CSA Press Releases (csa.gov.sg)",
        "default_category": "Scam & Cyber",
    },
    {
        "name": "hsa_announcements",
        "url": "https://www.hsa.gov.sg/announcements/",
        "base_url": "https://www.hsa.gov.sg",
        "href_prefix": "/announcements/",
        "agency_acronym": "HSA",
        "agency_full_name": "Health Sciences Authority",
        "channel_label": "HSA Announcements & Safety Alerts (hsa.gov.sg)",
        "default_category": "Health & Food",
    },
    {
        "name": "moh_newsroom",
        "url": "https://www.moh.gov.sg/newsroom",
        "base_url": "https://www.moh.gov.sg",
        "href_prefix": "/newsroom/",
        "agency_acronym": "MOH",
        "agency_full_name": "Ministry of Health",
        "channel_label": "MOH Newsroom (moh.gov.sg)",
        "default_category": "Health & Food",
    },
    {
        "name": "cpso_recalls",
        "url": "https://www.consumerproductsafety.gov.sg/suppliers/suspensions-and-recalls/",
        "base_url": "https://www.consumerproductsafety.gov.sg",
        "href_prefix": "/suppliers/suspensions-and-recalls/",
        "agency_acronym": "CPSO",
        "agency_full_name": "Consumer Product Safety Office (EnterpriseSG)",
        "channel_label": "CPSO Suspensions & Recalls (consumerproductsafety.gov.sg)",
        "default_category": "Health & Food",
    },
    {
        "name": "caas_newsroom",
        "url": "https://www.caas.gov.sg/resources/media-and-publication/newsroom/",
        "base_url": "https://www.caas.gov.sg",
        "href_prefix": "/resources/media-and-publication/newsroom/",
        "agency_acronym": "CAAS",
        "agency_full_name": "Civil Aviation Authority of Singapore",
        "channel_label": "CAAS Newsroom (caas.gov.sg)",
        "default_category": "Transport",
    },
]

# Real-time data.gov.sg (NEA) environmental thresholds.
PSI_THRESHOLDS = [
    (301, 3, "Hazardous"),
    (201, 2, "Very Unhealthy"),
    (101, 1, "Unhealthy"),
]

PM25_THRESHOLDS = [
    (251, 3, "Very High"),
    (151, 2, "High"),
    (56, 1, "Elevated"),
]

# Official .gov.sg domain-to-agency map for islandwide coverage (including WAF-protected sites
# discovered through strict *.gov.sg Google News RSS feeds).
GOV_DOMAIN_AGENCY_MAP: dict[str, tuple[str, str]] = {
    "police.gov.sg": ("SPF", "Singapore Police Force"),
    "scdf.gov.sg": ("SCDF", "Singapore Civil Defence Force"),
    "lta.gov.sg": ("LTA", "Land Transport Authority"),
    "nea.gov.sg": ("NEA", "National Environment Agency"),
    "pub.gov.sg": ("PUB", "PUB, Singapore's National Water Agency"),
    "moh.gov.sg": ("MOH", "Ministry of Health"),
    "cda.gov.sg": ("CDA", "Communicable Diseases Agency"),
    "hsa.gov.sg": ("HSA", "Health Sciences Authority"),
    "sfa.gov.sg": ("SFA", "Singapore Food Agency"),
    "hdb.gov.sg": ("HDB", "Housing & Development Board"),
    "ica.gov.sg": ("ICA", "Immigration & Checkpoints Authority"),
    "mom.gov.sg": ("MOM", "Ministry of Manpower"),
    "mas.gov.sg": ("MAS", "Monetary Authority of Singapore"),
    "csa.gov.sg": ("CSA", "Cyber Security Agency of Singapore"),
    "imda.gov.sg": ("IMDA", "Infocomm Media Development Authority"),
    "cpf.gov.sg": ("CPF", "Central Provident Fund Board"),
    "nparks.gov.sg": ("NParks", "National Parks Board"),
    "ema.gov.sg": ("EMA", "Energy Market Authority"),
    "iras.gov.sg": ("IRAS", "Inland Revenue Authority of Singapore"),
    "caas.gov.sg": ("CAAS", "Civil Aviation Authority of Singapore"),
    "mpa.gov.sg": ("MPA", "Maritime and Port Authority of Singapore"),
    "mha.gov.sg": ("MHA", "Ministry of Home Affairs"),
    "moe.gov.sg": ("MOE", "Ministry of Education"),
    "msf.gov.sg": ("MSF", "Ministry of Social and Family Development"),
    "mnd.gov.sg": ("MND", "Ministry of National Development"),
    "mof.gov.sg": ("MOF", "Ministry of Finance"),
    "mfa.gov.sg": ("MFA", "Ministry of Foreign Affairs"),
    "mindef.gov.sg": ("MINDEF", "Ministry of Defence"),
    "mti.gov.sg": ("MTI", "Ministry of Trade and Industry"),
    "mot.gov.sg": ("MOT", "Ministry of Transport"),
    "mse.gov.sg": ("MSE", "Ministry of Sustainability and the Environment"),
    "mddi.gov.sg": ("MDDI", "Ministry of Digital Development and Information"),
    "mlaw.gov.sg": ("MinLaw", "Ministry of Law"),
    "mccy.gov.sg": ("MCCY", "Ministry of Culture, Community and Youth"),
    "pmo.gov.sg": ("PMO", "Prime Minister's Office"),
    "gov.sg": ("Gov.sg", "Government of Singapore (Gov.sg)"),
    "scamshield.gov.sg": ("SPF/ScamShield", "ScamShield (SPF / MHA)"),
    "consumerproductsafety.gov.sg": ("CPSO", "Consumer Product Safety Office"),
    "singpass.gov.sg": ("GovTech", "Government Technology Agency (Singpass)"),
    "tech.gov.sg": ("GovTech", "Government Technology Agency"),
    "ura.gov.sg": ("URA", "Urban Redevelopment Authority"),
    "bca.gov.sg": ("BCA", "Building and Construction Authority"),
    "sla.gov.sg": ("SLA", "Singapore Land Authority"),
    "acra.gov.sg": ("ACRA", "Accounting and Corporate Regulatory Authority"),
    "customs.gov.sg": ("Singapore Customs", "Singapore Customs"),
}

# Strict *.gov.sg discovery RSS queries for broad 24/7 coverage across ALL ministries & statutory boards.
GOV_RSS_QUERIES = [
    (
        "sg_urgent_core",
        "(site:sfa.gov.sg OR site:scdf.gov.sg OR site:nea.gov.sg OR site:ica.gov.sg "
        "OR site:police.gov.sg OR site:lta.gov.sg OR site:pub.gov.sg OR site:moh.gov.sg) when:2d",
    ),
    (
        "sg_urgent_boards",
        "(site:hsa.gov.sg OR site:csa.gov.sg OR site:hdb.gov.sg OR site:mas.gov.sg "
        "OR site:imda.gov.sg OR site:ema.gov.sg OR site:mom.gov.sg OR site:cpf.gov.sg "
        "OR site:iras.gov.sg OR site:nparks.gov.sg OR site:mpa.gov.sg OR site:caas.gov.sg) when:2d",
    ),
    (
        "sg_urgent_ministries",
        "(site:gov.sg (urgent OR recall OR disruption OR closure OR outage OR \"flash flood\" "
        "OR advisory OR scam OR \"missing person\" OR outbreak OR alert)) when:2d",
    ),
]
