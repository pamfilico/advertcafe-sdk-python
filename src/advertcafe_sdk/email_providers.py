"""Is an email address a free mailbox (@gmail.com, @otenet.gr) or on a business's own domain? No HTTP, no AI.

    free_provider_of("suncars@gmail.com")      "Gmail"
    free_provider_of("suncars@yahoo.co.uk")    "Yahoo"      a known name under any country's ending
    free_provider_of("suncars@otenet.gr")      "Otenet"     an internet provider's mail counts as free
    free_provider_of("info@suncars.gr")        None         a business domain
    is_on_website("info@mail.suncars.gr", "https://www.suncars.gr/en")   True

advert.cafe keeps a list of its own for another question (is this address the lead's?). This one is only the SDK's.
"""
from __future__ import annotations

from advertcafe_sdk.links import host_of

FREE_MAILBOXES = {
    # worldwide
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "windowslive.com",
    "passport.com", "icloud.com", "me.com", "mac.com", "aol.com", "aim.com", "yahoo.com", "ymail.com",
    "rocketmail.com", "proton.me", "protonmail.com", "pm.me", "tutanota.com", "tutanota.de", "tuta.io",
    "gmx.com", "gmx.net", "mail.com", "email.com", "zoho.com", "zohomail.com", "yandex.com", "yandex.ru",
    "fastmail.com", "hushmail.com", "mailbox.org", "posteo.de", "posteo.net", "inbox.com", "lycos.com",
    "otenet.gr", "windtools.gr", "forthnet.gr", "hol.gr", "in.gr", "freemail.gr", "cyta.gr",   # GR
    "libero.it", "virgilio.it", "tiscali.it", "alice.it", "tim.it", "fastwebnet.it", "tin.it",  # IT
    "email.it", "inwind.it", "iol.it", "katamail.com", "pec.it",
    "abv.bg", "mail.bg", "dir.bg", "gbg.bg",                                                   # BG
    "telefonica.net", "terra.es", "ya.com", "movistar.es", "orange.es", "jazztel.es",          # ES
    "web.de", "t-online.de", "gmx.de", "freenet.de", "arcor.de", "online.de", "1und1.de",      # DE
    "vodafone.de", "mail.de", "email.de", "kabelmail.de", "unitybox.de", "outlook.de",
    "gmx.at", "aon.at", "chello.at", "a1.net", "gmx.ch", "bluewin.ch", "sunrise.ch",          # AT / CH
    "eircom.net", "iol.ie", "vodafone.ie", "indigo.ie",                                        # IE
    "btinternet.com", "sky.com", "virginmedia.com", "talktalk.net", "ntlworld.com",           # GB
    "blueyonder.co.uk", "tiscali.co.uk", "plus.net", "googlemail.co.uk",
    "sapo.pt", "netcabo.pt", "clix.pt", "iol.pt", "mail.telepac.pt", "portugalmail.pt",       # PT
    "wp.pl", "o2.pl", "onet.pl", "op.pl", "interia.pl", "interia.eu", "poczta.fm", "gazeta.pl",  # PL
    "tlen.pl", "vp.pl", "spoko.pl", "go2.pl", "buziaczek.pl",
    "cytanet.com.cy", "primehome.com", "logosnet.cy.net",                                      # CY
    "orange.fr", "wanadoo.fr", "free.fr", "sfr.fr", "laposte.net", "neuf.fr", "bbox.fr",      # FR
    "aliceadsl.fr", "club-internet.fr", "numericable.fr",
    "ziggo.nl", "kpnmail.nl", "planet.nl", "home.nl", "hetnet.nl", "chello.nl", "casema.nl",   # NL
    "telenet.be", "skynet.be", "proximus.be",                                                  # BE
    "seznam.cz", "email.cz", "centrum.cz", "post.cz", "volny.cz", "atlas.cz",                 # CZ
    "azet.sk", "centrum.sk", "zoznam.sk",                                                      # SK
    "freemail.hu", "citromail.hu", "t-online.hu",                                              # HU
    "yahoo.ro", "rdslink.ro",                                                                  # RO
    "t-com.hr", "net.hr",                                                                      # HR
    "siol.net",                                                                                # SI
    "mynet.com", "superonline.com", "ttmail.com",                                              # TR
    "mail.ru", "inbox.ru", "list.ru", "bk.ru", "rambler.ru", "ukr.net", "i.ua", "meta.ua",    # RU / UA
    "bigpond.com", "optusnet.com.au", "iinet.net.au",                                          # AU
    "xtra.co.nz",                                                                              # NZ
    "comcast.net", "verizon.net", "att.net", "sbcglobal.net", "cox.net", "charter.net",       # US
    "bellsouth.net", "earthlink.net", "juno.com", "frontier.com", "optonline.net",
    "shaw.ca", "rogers.com", "sympatico.ca", "videotron.ca", "telus.net",                     # CA
    "uol.com.br", "bol.com.br", "terra.com.br", "ig.com.br",                                  # BR
    "prodigy.net.mx",                                                                          # MX
    "qq.com", "163.com", "126.com", "sina.com", "sohu.com", "aliyun.com",                     # CN
    "naver.com", "daum.net", "hanmail.net",                                                    # KR
    "rediffmail.com",                                                                          # IN
}

#: Free under any ending (yahoo.co.uk, hotmail.fr, gmx.at), and how each is written
FREE_NAMES = {"gmail": "Gmail", "googlemail": "Gmail", "yahoo": "Yahoo", "ymail": "Yahoo", "rocketmail": "Yahoo",
              "hotmail": "Hotmail", "outlook": "Outlook", "live": "Live", "msn": "MSN", "gmx": "GMX", "yandex": "Yandex",
              "aol": "AOL", "icloud": "iCloud", "protonmail": "Proton", "zoho": "Zoho", "tutanota": "Tutanota"}
#: Their name alone says nothing ("Online"): shown with the ending, as every name of 4 letters or fewer
SHOWN_WITH_ENDING = {"email", "online", "inbox", "orange", "terra", "centrum", "atlas", "planet", "freemail", "mailbox"}
SECOND_LEVEL = {"com", "co", "org", "net", "gov", "edu", "ac", "or", "ne"}


def domain_of(email: str) -> str:
    """"Info@SunCars.gr " -> "suncars.gr"; "" when it is no address."""
    name, _, domain = (email or "").strip().lower().rpartition("@")
    return domain.strip(" .>") if name else ""


def free_provider_of(email: str) -> str | None:
    domain = domain_of(email)
    labels = domain.split(".")[:-1]
    if len(labels) > 1 and labels[-1] in SECOND_LEVEL:
        labels = labels[:-1]
    if len(labels) == 1 and labels[0] in FREE_NAMES:
        return FREE_NAMES[labels[0]]
    if domain not in FREE_MAILBOXES:
        return None
    return domain if len(labels[0]) <= 4 or labels[0] in SHOWN_WITH_ENDING else labels[0].capitalize()


def is_on_website(email: str, website: str | None) -> bool:
    """The address is on the website's own domain, or one is a subdomain of the other (mail.suncars.gr, app.suncars.gr)."""
    domain, host = domain_of(email), host_of(website or "")
    return bool(domain and host) and (domain == host or domain.endswith(f".{host}") or host.endswith(f".{domain}"))
