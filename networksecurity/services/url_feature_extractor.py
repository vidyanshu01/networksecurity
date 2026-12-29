import ipaddress
import math
import re
import socket
import ssl
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup


SHORTENER_DOMAINS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd",
    "buff.ly", "adf.ly", "bit.do", "mcaf.ee", "su.pr", "tiny.cc",
    "shorturl.at", "rebrand.ly", "rb.gy", "cutt.ly", "bl.ink",
    "lnkd.in", "db.tt", "qr.ae", "po.do", "cli.gs", "v.gd",
    "tr.im", "x.co", "s.id", "short.io", "t2m.io", "tiny.pl",
}

FREE_HOSTING_OR_DDNS_DOMAINS = {
    "firebaseapp.com", "web.app", "000webhostapp.com", "weeblysite.com",
    "weebly.com", "blogspot.com", "duckdns.org", "no-ip.org", "no-ip.biz",
    "ddns.net", "ngrok.io", "ngrok-free.app", "pages.dev", "workers.dev",
    "herokuapp.com", "vercel.app", "netlify.app", "github.io", "wixsite.com",
    "cprapid.com", "beget.tech", "xsph.ru", "ipfs.io", "fly.dev",
    "glitch.me", "onrender.com", "repl.co", "replit.dev", "myqcloud.com",
    "appspot.com", "azurewebsites.net", "s3.amazonaws.com", "sites.google.com",
    "docs.google.com", "creator.zoho.com", "forms.office.com", "sharepoint.com",
    "trycloudflare.com", "serveo.net", "loca.lt", "lima-city.de",
}

SUSPICIOUS_TLDS = {
    "xyz", "top", "tk", "ml", "ga", "cf", "gq", "buzz", "club", "icu",
    "work", "support", "click", "loan", "shop", "online", "site", "live",
    "rest", "cfd", "sbs", "pw", "cc", "ru", "ws", "su", "ro", "tech",
    "info", "biz", "vip", "win", "bid", "stream", "download", "racing",
    "party", "date", "faith", "review", "trade", "webcam", "xin", "kim",
}

SUSPICIOUS_KEYWORDS = [
    "login", "signin", "sign-in", "verify", "verification", "update",
    "secure", "security", "account", "banking", "confirm", "password",
    "passwd", "wallet", "credential", "suspended", "unlock", "recover",
    "auth", "webscr", "cmd", "billing", "invoice", "reset", "validate",
    "alert", "urgent", "expired", "authenticate",
]

TARGET_BRANDS: Dict[str, Tuple[str, ...]] = {
    "paypal": ("paypal.com", "paypalobjects.com"),
    "apple": ("apple.com", "icloud.com", "mzstatic.com"),
    "microsoft": ("microsoft.com", "live.com", "outlook.com", "office.com", "office365.com", "azure.com"),
    "google": ("google.com", "googleapis.com", "googleusercontent.com", "youtube.com", "gmail.com", "accounts.google.com"),
    "amazon": ("amazon.com", "amazon.co.uk", "amazon.in", "amazon.de", "aws.amazon.com", "amazonaws.com"),
    "netflix": ("netflix.com",),
    "facebook": ("facebook.com", "fb.com", "messenger.com"),
    "instagram": ("instagram.com",),
    "chase": ("chase.com",),
    "wellsfargo": ("wellsfargo.com",),
    "bankofamerica": ("bankofamerica.com",),
    "citibank": ("citibank.com", "citi.com"),
    "citicard": ("citicards.com", "citi.com"),
    "barclays": ("barclays.co.uk", "barclays.com", "barclaycard.co.uk"),
    "hsbc": ("hsbc.com", "hsbc.co.uk"),
    "coinbase": ("coinbase.com",),
    "binance": ("binance.com", "binance.us"),
    "metamask": ("metamask.io",),
    "dropbox": ("dropbox.com",),
    "docusign": ("docusign.com", "docusign.net"),
    "adobe": ("adobe.com",),
    "yahoo": ("yahoo.com",),
    "linkedin": ("linkedin.com",),
    "ebay": ("ebay.com", "ebay.co.uk"),
    "steam": ("steampowered.com", "steamcommunity.com"),
    "roblox": ("roblox.com",),
    "github": ("github.com", "githubusercontent.com"),
    "wikipedia": ("wikipedia.org", "wikimedia.org"),
    "stackoverflow": ("stackoverflow.com", "stackexchange.com"),
    "python": ("python.org", "pypi.org"),
    "mozilla": ("mozilla.org",),
    "cloudflare": ("cloudflare.com",),
    "stripe": ("stripe.com",),
}

MULTI_PART_TLDS = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "net.uk",
    "com.au", "net.au", "org.au", "edu.au", "gov.au",
    "co.in", "net.in", "org.in", "ac.in", "gov.in",
    "com.br", "org.br", "net.br", "gov.br",
    "co.za", "org.za", "gov.za",
    "co.jp", "ne.jp", "or.jp", "ac.jp",
    "co.nz", "org.nz", "govt.nz",
    "com.cn", "net.cn", "org.cn",
    "com.mx", "com.tr", "com.sg", "com.hk", "com.tw",
    "co.kr", "co.id", "co.th",
}

FEATURE_COLUMNS: List[str] = [
    "url_length",
    "hostname_length",
    "path_length",
    "query_length",
    "num_dots",
    "num_hyphens",
    "num_underscores",
    "num_slashes",
    "num_question_marks",
    "num_equal_signs",
    "num_at_symbols",
    "num_ampersands",
    "num_percent",
    "num_digits",
    "digit_ratio",
    "letter_ratio",
    "special_char_ratio",
    "hostname_digit_count",
    "hostname_hyphen_count",
    "num_subdomains",
    "path_depth",
    "has_ip_address",
    "is_https",
    "has_non_standard_port",
    "is_shortened_url",
    "is_free_hosting_or_ddns",
    "has_double_slash_redirect",
    "has_http_in_hostname_or_path",
    "has_punycode",
    "tld_length",
    "suspicious_tld",
    "suspicious_keywords_count",
    "has_brand_impersonation",
    "is_official_brand_domain",
    "url_entropy",
    "hostname_entropy",
    "max_token_length_in_hostname",
    "max_token_length_in_path",
]


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    length = len(text)
    counts = Counter(text)
    return float(-sum((count / length) * math.log2(count / length) for count in counts.values()))


def normalize_url(raw_url: str, default_scheme: str = "http") -> str:
    url = str(raw_url).strip()
    if not url:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = f"{default_scheme}://{url}"
    return url


def _split_domain_parts(hostname: str) -> Tuple[str, str, str]:
    """Return (subdomain, registered_domain, tld) for a lowercase hostname."""
    host = hostname.strip(".").lower()
    if not host:
        return "", "", ""

    try:
        ipaddress.ip_address(host.strip("[]"))
        return "", host, ""
    except ValueError:
        pass

    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return "", host, ""

    last_two = ".".join(parts[-2:])
    if len(parts) >= 3 and last_two in MULTI_PART_TLDS:
        tld = last_two
        reg_domain = ".".join(parts[-3:])
        sub = ".".join(parts[:-3])
    else:
        tld = parts[-1]
        reg_domain = ".".join(parts[-2:])
        sub = ".".join(parts[:-2])

    return sub, reg_domain, tld


def _is_ip_hostname(hostname: str) -> int:
    host = hostname.strip("[]").lower()
    if not host:
        return 0
    try:
        ipaddress.ip_address(host)
        return 1
    except ValueError:
        pass
    # Hex / integer / octal IPv4 obfuscation
    if re.fullmatch(r"0x[0-9a-f]+|\d{8,12}", host):
        return 1
    if re.search(r"(?:\d{1,3}[-.]){3}\d{1,3}", host):
        # e.g., 193-42-33-145.cprapid.com
        return 1
    return 0


class URLFeatureExtractor:
    """Deterministic real-world URL lexical & structural feature extractor plus optional live checks."""

    FEATURE_COLUMNS = FEATURE_COLUMNS

    @staticmethod
    def extract_features(raw_url: str, default_scheme: str = "http") -> Dict[str, float]:
        url = normalize_url(raw_url, default_scheme=default_scheme)
        parsed = urlparse(url)

        scheme = (parsed.scheme or "").lower()
        hostname = (parsed.hostname or "").lower()
        path = parsed.path or ""
        query = parsed.query or ""
        fragment = parsed.fragment or ""
        full_rest = f"{hostname}{path}{('?' + query) if query else ''}{('#' + fragment) if fragment else ''}"

        sub, reg_domain, tld = _split_domain_parts(hostname)
        sub_labels = [s for s in sub.split(".") if s and s != "www"]
        path_segments = [seg for seg in path.split("/") if seg]

        url_len = len(url)
        num_digits = sum(c.isdigit() for c in url)
        num_letters = sum(c.isalpha() for c in url)
        num_special = sum(not c.isalnum() for c in url)

        port = None
        try:
            port = parsed.port
        except ValueError:
            port = -1

        has_non_standard_port = 1 if (port is not None and port not in (80, 443)) else 0

        after_scheme = url.split("://", 1)[1] if "://" in url else url
        has_double_slash_redirect = 1 if "//" in after_scheme else 0

        lower_host_path = f"{hostname}{path}?{query}".lower()
        has_http_in_host_or_path = 1 if ("http" in hostname or "http://" in after_scheme.lower() or "https://" in after_scheme.lower()) else 0
        has_punycode = 1 if "xn--" in hostname else 0

        is_shortened = 1 if (reg_domain in SHORTENER_DOMAINS or hostname in SHORTENER_DOMAINS) else 0
        is_free_hosting = 1 if (
            reg_domain in FREE_HOSTING_OR_DDNS_DOMAINS
            or hostname in FREE_HOSTING_OR_DDNS_DOMAINS
            or any(hostname.endswith("." + d) for d in FREE_HOSTING_OR_DDNS_DOMAINS)
        ) else 0

        suspicious_tld_flag = 1 if (tld in SUSPICIOUS_TLDS or (tld.split(".")[-1] in SUSPICIOUS_TLDS if tld else False)) else 0

        lower_url = url.lower()
        suspicious_kw_count = sum(1 for kw in SUSPICIOUS_KEYWORDS if kw in lower_url)

        has_brand_imp = 0
        is_official_brand = 0
        for brand, official_domains in TARGET_BRANDS.items():
            is_official = any(
                hostname == od or hostname.endswith("." + od)
                for od in official_domains
            )
            if is_official and not is_free_hosting:
                is_official_brand = 1
            if brand in lower_host_path and not is_official:
                has_brand_imp = 1

        host_tokens = re.findall(r"[a-zA-Z0-9]+", hostname)
        path_tokens = re.findall(r"[a-zA-Z0-9]+", path)

        features: Dict[str, float] = {
            "url_length": float(url_len),
            "hostname_length": float(len(hostname)),
            "path_length": float(len(path)),
            "query_length": float(len(query)),
            "num_dots": float(url.count(".")),
            "num_hyphens": float(url.count("-")),
            "num_underscores": float(url.count("_")),
            "num_slashes": float(url.count("/")),
            "num_question_marks": float(url.count("?")),
            "num_equal_signs": float(url.count("=")),
            "num_at_symbols": float(url.count("@")),
            "num_ampersands": float(url.count("&")),
            "num_percent": float(url.count("%")),
            "num_digits": float(num_digits),
            "digit_ratio": round(num_digits / max(url_len, 1), 6),
            "letter_ratio": round(num_letters / max(url_len, 1), 6),
            "special_char_ratio": round(num_special / max(url_len, 1), 6),
            "hostname_digit_count": float(sum(c.isdigit() for c in hostname)),
            "hostname_hyphen_count": float(hostname.count("-")),
            "num_subdomains": float(len(sub_labels)),
            "path_depth": float(len(path_segments)),
            "has_ip_address": float(_is_ip_hostname(hostname)),
            "is_https": float(1 if scheme == "https" else 0),
            "has_non_standard_port": float(has_non_standard_port),
            "is_shortened_url": float(is_shortened),
            "is_free_hosting_or_ddns": float(is_free_hosting),
            "has_double_slash_redirect": float(has_double_slash_redirect),
            "has_http_in_hostname_or_path": float(has_http_in_host_or_path),
            "has_punycode": float(has_punycode),
            "tld_length": float(len(tld)),
            "suspicious_tld": float(suspicious_tld_flag),
            "suspicious_keywords_count": float(suspicious_kw_count),
            "has_brand_impersonation": float(has_brand_imp),
            "is_official_brand_domain": float(is_official_brand),
            "url_entropy": round(_shannon_entropy(full_rest), 6),
            "hostname_entropy": round(_shannon_entropy(hostname), 6),
            "max_token_length_in_hostname": float(max((len(t) for t in host_tokens), default=0)),
            "max_token_length_in_path": float(max((len(t) for t in path_tokens), default=0)),
        }
        return features

    @classmethod
    def extract_dataframe(cls, urls: List[str], default_scheme: str = "http") -> pd.DataFrame:
        rows = [cls.extract_features(u, default_scheme=default_scheme) for u in urls]
        return pd.DataFrame(rows, columns=FEATURE_COLUMNS)

    @staticmethod
    def explain_features(features: Dict[str, float]) -> List[Dict[str, str]]:
        """Generate human-readable security findings from extracted lexical features."""
        findings: List[Dict[str, str]] = []
        if features.get("has_brand_impersonation", 0) == 1:
            findings.append({"severity": "high", "signal": "Brand impersonation detected in non-official domain/path"})
        if features.get("has_ip_address", 0) == 1:
            findings.append({"severity": "high", "signal": "Hostname uses an IP address instead of a domain name"})
        if features.get("has_punycode", 0) == 1:
            findings.append({"severity": "high", "signal": "Internationalized domain (punycode xn--) homograph risk"})
        if features.get("num_at_symbols", 0) > 0:
            findings.append({"severity": "high", "signal": "Contains '@' symbol which can obscure the real destination host"})
        if features.get("is_free_hosting_or_ddns", 0) == 1:
            findings.append({"severity": "medium", "signal": "Hosted on free hosting or dynamic DNS platform often abused by phishing"})
        if features.get("is_shortened_url", 0) == 1:
            findings.append({"severity": "medium", "signal": "URL shortener hides final destination"})
        if features.get("suspicious_tld", 0) == 1:
            findings.append({"severity": "medium", "signal": "Uses a high-risk top-level domain (TLD)"})
        if features.get("is_https", 0) == 0:
            findings.append({"severity": "medium", "signal": "Unencrypted HTTP connection (no HTTPS)"})
        if features.get("suspicious_keywords_count", 0) >= 2:
            findings.append({"severity": "medium", "signal": f"Contains {int(features['suspicious_keywords_count'])} credential/action keywords"})
        if features.get("has_http_in_hostname_or_path", 0) == 1:
            findings.append({"severity": "medium", "signal": "Embedded 'http'/'https' token inside hostname or path"})
        if features.get("has_double_slash_redirect", 0) == 1:
            findings.append({"severity": "medium", "signal": "Contains '//' redirect pattern after protocol"})
        if features.get("max_token_length_in_hostname", 0) >= 20 or features.get("hostname_entropy", 0) >= 3.8:
            findings.append({"severity": "medium", "signal": "High randomness / long obfuscated token in hostname"})
        if features.get("url_length", 0) >= 90:
            findings.append({"severity": "low", "signal": f"Unusually long URL ({int(features['url_length'])} chars)"})
        if not findings:
            findings.append({"severity": "safe", "signal": "No obvious lexical phishing indicators detected"})
        return findings

    @staticmethod
    def inspect_live_url(raw_url: str, timeout: float = 3.0) -> Dict[str, Any]:
        """Optional live DNS, SSL/TLS, and HTTP inspection for real-time predictions."""
        url = normalize_url(raw_url, default_scheme="https")
        parsed = urlparse(url)
        hostname = (parsed.hostname or "").lower()
        port = parsed.port or (443 if parsed.scheme == "https" else 80)

        result: Dict[str, Any] = {
            "checked": True,
            "normalized_url": url,
            "hostname": hostname,
            "dns_resolved": False,
            "resolved_ip": None,
            "ssl_valid": None,
            "ssl_issuer": None,
            "ssl_expires_days": None,
            "http_status": None,
            "final_url": None,
            "redirected_cross_domain": False,
            "has_password_form": False,
            "live_notes": [],
        }

        if not hostname:
            result["live_notes"].append("Invalid or missing hostname")
            return result

        # 1. DNS check
        prev_timeout = socket.getdefaulttimeout()
        try:
            socket.setdefaulttimeout(timeout)
            ip_addr = socket.gethostbyname(hostname)
            result["dns_resolved"] = True
            result["resolved_ip"] = ip_addr
        except Exception as exc:
            result["live_notes"].append(f"DNS lookup failed or offline: {type(exc).__name__}")
        finally:
            socket.setdefaulttimeout(prev_timeout)

        # 2. SSL/TLS certificate check
        if parsed.scheme == "https" and result["dns_resolved"]:
            try:
                ctx = ssl.create_default_context()
                with socket.create_connection((hostname, port), timeout=timeout) as sock:
                    with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                        cert = ssock.getpeercert()
                        result["ssl_valid"] = True
                        issuer = dict(x[0] for x in cert.get("issuer", ()))
                        result["ssl_issuer"] = issuer.get("organizationName") or issuer.get("commonName")
                        not_after = cert.get("notAfter")
                        if not_after:
                            exp_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                            result["ssl_expires_days"] = (exp_dt - datetime.now(timezone.utc)).days
            except ssl.SSLError as exc:
                result["ssl_valid"] = False
                result["live_notes"].append(f"SSL certificate verification failed: {exc}")
            except Exception as exc:
                result["ssl_valid"] = False
                result["live_notes"].append(f"TLS handshake failed: {type(exc).__name__}")

        # 3. HTTP reachability & HTML form inspection
        if result["dns_resolved"]:
            try:
                resp = requests.get(
                    url,
                    timeout=timeout,
                    allow_redirects=True,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; NetworkSecurityURLScanner/1.0)"},
                )
                result["http_status"] = resp.status_code
                result["final_url"] = resp.url
                final_host = (urlparse(resp.url).hostname or "").lower()
                _, orig_reg, _ = _split_domain_parts(hostname)
                _, final_reg, _ = _split_domain_parts(final_host)
                if orig_reg and final_reg and orig_reg != final_reg:
                    result["redirected_cross_domain"] = True
                    result["live_notes"].append(f"Redirects cross-domain to {final_host}")

                content_type = resp.headers.get("Content-Type", "")
                if "html" in content_type.lower() and resp.text:
                    soup = BeautifulSoup(resp.text[:200000], "html.parser")
                    pw_inputs = soup.find_all("input", {"type": re.compile(r"^password$", re.I)})
                    if pw_inputs:
                        result["has_password_form"] = True
                        result["live_notes"].append("Page contains a password input form")
            except Exception as exc:
                result["live_notes"].append(f"HTTP fetch skipped/failed: {type(exc).__name__}")

        return result
