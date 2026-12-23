import warnings
from ipaddress import ip_address

from django.conf import settings
from django.contrib.gis.geoip2 import HAS_GEOIP2


def _ipinfo_lite(ip, path):
    try:
        ip_address(ip)
    except ValueError:
        return None

    try:
        import maxminddb
    except ImportError:
        warnings.warn("IPinfo Lite requires django-qsessions[ipinfo].", stacklevel=2)
        return None

    try:
        with maxminddb.open_database(path) as reader:
            record = reader.get(ip)
    except (OSError, ValueError, maxminddb.InvalidDatabaseError) as exc:
        warnings.warn(f"IPinfo Lite lookup failed: {exc}", stacklevel=2)
        return None

    if not record:
        return None

    # Keep Django's location keys and the optional network fields from Lite.
    names = {"country": "country_name", "continent": "continent_name"}
    return {names.get(key, key): value for key, value in record.items()}


def ip_to_location_info(ip):
    """
    Get a dictionary of location info for a given IP address.

    IPinfo Lite uses the same country and continent keys as GeoIP2.
    """

    lite_path = getattr(settings, "QSESSIONS_IPINFO_LITE_PATH", None)
    if lite_path:
        return _ipinfo_lite(ip, lite_path)

    if not HAS_GEOIP2:
        return None

    from django.contrib.gis.geoip2 import GeoIP2

    try:
        g = GeoIP2()
    except Exception as e:
        warnings.warn(str(e))
        return None

    try:
        return g.city(ip)
    except Exception:
        try:
            return g.country(ip)
        except Exception as e:
            warnings.warn(str(e))


def ip_to_location(ip):
    """
    Transform an IP address into an approximate location.

    Example output:

    * Zwolle, The Netherlands
    * The Netherlands
    * None
    """
    loc = ip_to_location_info(ip)
    if not loc:
        return None

    if loc.get("country_name"):
        if loc.get("city"):
            return f"{loc['city']}, {loc['country_name']}"
        return loc["country_name"]

    return None
