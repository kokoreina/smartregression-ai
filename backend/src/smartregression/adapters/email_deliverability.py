"""DNS MX and disposable-domain verification for account registration emails.

Blocks fake, typo, reserved, and throwaway/temp-mail domains before creating a
pending user or navigating to the check-email screen. Never probes external SMTP
mailboxes directly (major providers like Gmail block RCPT probing).
"""

from __future__ import annotations

import dns.exception
import dns.resolver

from smartregression.application.auth import AuthFailure

_DISPOSABLE_AND_RESERVED_DOMAINS = frozenset(
    {
        "example.com",
        "example.org",
        "example.net",
        "test.com",
        "test.org",
        "localhost",
        "localhost.localdomain",
        "invalid",
        "local",
        "mailinator.com",
        "yopmail.com",
        "yopmail.fr",
        "yopmail.net",
        "10minutemail.com",
        "10minutemail.net",
        "guerrillamail.com",
        "guerrillamail.net",
        "guerrillamail.org",
        "guerrillamail.biz",
        "guerrillamailblock.com",
        "sharklasers.com",
        "grr.la",
        "tempmail.com",
        "temp-mail.org",
        "temp-mail.io",
        "tempail.com",
        "throwawaymail.com",
        "trashmail.com",
        "trashmail.net",
        "trashmail.de",
        "fakeinbox.com",
        "getnada.com",
        "nada.email",
        "maildrop.cc",
        "dispostable.com",
        "moakt.com",
        "moakt.ws",
        "mohmal.com",
        "mailnesia.com",
        "mintemail.com",
        "emailondeck.com",
        "mailcatch.com",
        "burnermail.io",
        "mytemp.email",
        "minutemail.com",
        "spamgourmet.com",
        "getairmail.com",
        "dropmail.me",
        "crazymailing.com",
        "mail-temporaire.fr",
    }
)

_COMMON_TYPO_DOMAINS = frozenset(
    {
        "gamil.com",
        "gmial.com",
        "gmai.com",
        "gnail.com",
        "gmaill.com",
        "gmail.co",
        "gmail.con",
        "gmail.cm",
        "gmail.om",
        "yaho.com",
        "yahooo.com",
        "yahoo.con",
        "outlok.com",
        "outllok.com",
        "outlook.con",
        "hotmial.com",
        "hotmal.com",
        "hotmail.con",
        "icloud.con",
    }
)


def _domain_matches(domain: str, blocked: frozenset[str]) -> bool:
    if domain in blocked:
        return True
    parts = domain.split(".")
    for idx in range(1, len(parts)):
        if ".".join(parts[idx:]) in blocked:
            return True
    return False


def verify_registrable_email(email: str, *, resolver: dns.resolver.Resolver | None = None) -> None:
    """Verify email domain is non-disposable and has reachable DNS mail records (MX or A/AAAA)."""
    if "@" not in email:
        raise AuthFailure("invalid_email_domain", 422)
    domain = email.rsplit("@", 1)[1].strip().lower().rstrip(".")
    if not domain or "." not in domain:
        raise AuthFailure("invalid_email_domain", 422)
    if _domain_matches(domain, _DISPOSABLE_AND_RESERVED_DOMAINS):
        raise AuthFailure("disposable_email_not_allowed", 422)
    if domain in _COMMON_TYPO_DOMAINS:
        raise AuthFailure("invalid_email_domain", 422)

    dns_resolver = resolver
    if dns_resolver is None:
        dns_resolver = dns.resolver.Resolver()
        dns_resolver.timeout = 2.0
        dns_resolver.lifetime = 2.5

    try:
        mx_answers = dns_resolver.resolve(domain, "MX")
    except dns.resolver.NXDOMAIN as exc:
        raise AuthFailure("invalid_email_domain", 422) from exc
    except dns.resolver.NoAnswer, dns.resolver.NoNameservers:
        mx_answers = None
    except dns.exception.Timeout as exc:
        raise AuthFailure("email_domain_check_timeout", 503) from exc
    except dns.exception.DNSException as exc:
        raise AuthFailure("invalid_email_domain", 422) from exc

    if mx_answers is not None:
        # RFC 7505 Null MX (single "." exchange) explicitly signals domain accepts NO email.
        exchanges = [str(getattr(r, "exchange", "")).strip() for r in mx_answers]
        if any(ex and ex != "." for ex in exchanges):
            return
        raise AuthFailure("invalid_email_domain", 422)

    # RFC 5321 fallback: domain without MX may still accept mail via A or AAAA host record.
    for record_type in ("A", "AAAA"):
        try:
            answers = dns_resolver.resolve(domain, record_type)
            if answers:
                return
        except dns.resolver.NXDOMAIN as exc:
            raise AuthFailure("invalid_email_domain", 422) from exc
        except dns.resolver.NoAnswer, dns.resolver.NoNameservers:
            continue
        except dns.exception.Timeout as exc:
            raise AuthFailure("email_domain_check_timeout", 503) from exc
        except dns.exception.DNSException:
            continue

    raise AuthFailure("invalid_email_domain", 422)
