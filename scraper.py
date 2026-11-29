import html
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus, urljoin

import requests
from bs4 import BeautifulSoup

# UAE Timezone (GST = UTC+4)
UAE_TZ = timezone(timedelta(hours=4))
TODAY_UAE = datetime.now(UAE_TZ)
TODAY_STR = TODAY_UAE.strftime("%Y-%m-%d")

SEEN_FILE = "seen_jobs.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# അനുയോജ്യമായ വിഷയങ്ങളും തസ്തികകളും (Biology, Science, Physics, Chemistry, Botany, Lab)
INCLUDE_KEYWORDS = (
    "biology",
    "science",
    "physics",
    "chemistry",
    "botany",
    "natural science",
    "environmental",
    "stem",
    "lab assistant",
    "lab technician",
    "laboratory",
)

# ബന്ധമില്ലാത്ത ജോലികൾ ഒഴിവാക്കാൻ (IT, Medical, Sales മുതലായവ)
EXCLUDE_KEYWORDS = (
    "computer science",
    "data science",
    "data scientist",
    "political science",
    "social science",
    "food science",
    "sports science",
    "sport science",
    "exercise science",
    "library science",
    "actuarial",
    "software",
    "developer",
    "sales",
    "marketing",
    "nurse",
    "doctor",
    "physician",
    "pharmacist",
    "medical lab",
    "clinical lab",
    "pathology",
    "radiology",
)

UAE_MARKERS = (
    "united arab emirates",
    "uae",
    "dubai",
    "sharjah",
    "abu dhabi",
    "al ain",
    "ajman",
    "ras al khaimah",
    "fujairah",
    "umm al quwain",
)

# നേരിട്ട് CV സമർപ്പിക്കാനുള്ള പ്രമുഖ UAE സ്കൂൾ കരിയർ പോർട്ടലുകൾ
DIRECT_PORTALS = [
    # --- SHARJAH ---
    {"emirate": "Sharjah", "school": "Delhi Private School (DPS) Sharjah", "url": "https://dpssharjah.ae", "note": "CBSE | Online CV Form / HR"},
    {"emirate": "Sharjah", "school": "Sharjah Indian School", "url": "https://www.sissharjah.com", "note": "CBSE | Official Website"},
    {"emirate": "Sharjah", "school": "Ambassador School Sharjah", "url": "https://www.ambassadorschool.com/careers", "note": "CBSE | Careers Page"},
    {"emirate": "Sharjah", "school": "India International School Sharjah", "url": "https://www.iissharjah.com", "note": "CBSE | Official Website"},
    {"emirate": "Sharjah", "school": "Leaders Private School Sharjah", "url": "https://www.leaderssharjah.com", "note": "CBSE | Official Website"},
    {"emirate": "Sharjah", "school": "GEMS Education (Our Own, Millennium, Wesgreen & All UAE)", "url": "https://www.gemseducation.com/en/careers", "note": "CBSE & British | All UAE Schools"},
    {"emirate": "Sharjah", "school": "LEAMS Education (Sharjah & Dubai Schools)", "url": "https://leamseducation.com/careers/", "note": "CBSE & British | Careers Portal"},
    # --- DUBAI ---
    {"emirate": "Dubai", "school": "The Indian High Group of Schools (IHS Dubai)", "url": "https://careers.ihsdubai.org/", "note": "CBSE | Direct Careers Portal"},
    {"emirate": "Dubai", "school": "Delhi Private School (DPS) Dubai", "url": "https://www.dpsdubai.com", "note": "CBSE | Official Website"},
    {"emirate": "Dubai", "school": "JSS International School Dubai", "url": "https://www.jssisdubai.com", "note": "ICSE | Official Website"},
    {"emirate": "Dubai", "school": "Credence High School Dubai", "url": "https://www.credencehighschool.com", "note": "CBSE | Official Website"},
    {"emirate": "Dubai", "school": "Ambassador School Dubai", "url": "https://www.ambassadordubai.com", "note": "ICSE | Official Website"},
    {"emirate": "Dubai", "school": "Taaleem Schools UAE", "url": "https://www.taaleem.ae/careers", "note": "British & IB | Careers Portal"},
    # --- ABU DHABI ---
    {"emirate": "Abu Dhabi", "school": "Aldar Education (Abu Dhabi & Al Ain)", "url": "https://www.aldar.com/education", "note": "British, IB & US | Major School Group"},
    {"emirate": "Abu Dhabi", "school": "Bright Riders School Abu Dhabi", "url": "https://www.brightriders.ae", "note": "CBSE | Official Website"},
    {"emirate": "Abu Dhabi", "school": "Bhavans Abu Dhabi (CIES / PIES)", "url": "https://bhavansabudhabi.com/contact-us/", "note": "CBSE | HR Contact & CV"},
    {"emirate": "Abu Dhabi", "school": "Abu Dhabi Indian School (ADIS)", "url": "https://www.adisuae.com", "note": "CBSE | Official Website"},
    {"emirate": "Abu Dhabi", "school": "Sunrise English Private School Abu Dhabi", "url": "https://www.seps-auh.com", "note": "CBSE | Official Website"},
    {"emirate": "Abu Dhabi", "school": "Mayoor Private School Abu Dhabi", "url": "https://www.mayoorschoolad.com", "note": "CBSE | Official Website"},
]


def is_relevant_title(title: str) -> bool:
    t = title.lower()
    if any(bad in t for bad in EXCLUDE_KEYWORDS):
        return False
    return any(good in t for good in INCLUDE_KEYWORDS)


def detect_emirate(*texts: str) -> str:
    combined = " ".join(x for x in texts if x).lower()
    if "sharjah" in combined:
        return "Sharjah"
    if "dubai" in combined:
        return "Dubai"
    if "abu dhabi" in combined or "al ain" in combined:
        return "Abu Dhabi"
    if "ajman" in combined:
        return "Ajman"
    if "ras al khaimah" in combined or "fujairah" in combined or "umm al quwain" in combined:
        return "Northern Emirates"
    return "UAE (All)"


def detect_subject(title: str) -> str:
    t = title.lower()
    if "biology" in t or "botany" in t or "natural science" in t:
        return "Biology"
    if "lab" in t:
        return "Lab"
    if "physics" in t or "chemistry" in t:
        return "Physics/Chem"
    return "Science"


def fetch_tes_jobs() -> list:
    jobs = []
    tes_urls = [
        "https://www.tes.com/jobs/browse/biology-united-arab-emirates",
        "https://www.tes.com/jobs/browse/science-united-arab-emirates",
        "https://www.tes.com/jobs/browse/science-united-arab-emirates?currentpage=2",
        "https://www.tes.com/jobs/browse/chemistry-united-arab-emirates",
        "https://www.tes.com/jobs/browse/physics-united-arab-emirates",
        "https://www.tes.com/jobs/browse/earth-sciences-environmental-united-arab-emirates",
    ]

    for url in tes_urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200:
                print(f"Tes skipped ({resp.status_code}): {url}")
                continue
            if "united-arab-emirates" not in resp.url.lower():
                print(f"Tes redirected away from UAE: {resp.url}")
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            next_script = soup.find("script", id="__NEXT_DATA__")
            if not next_script or not next_script.string:
                continue

            data = json.loads(next_script.string)
            raw_jobs = (
                data.get("props", {})
                .get("pageProps", {})
                .get("initialData", {})
                .get("jobs", [])
            )

            for item in raw_jobs:
                title = (item.get("title") or "").strip()
                employer = (item.get("employer") or {}).get("name") or "UAE School"
                location = (item.get("displayLocation") or "United Arab Emirates").strip()
                canonical = item.get("canonicalUrl") or ""
                if not title or not canonical:
                    continue

                check_uae = f"{location} {employer} {canonical}".lower()
                if not any(m in check_uae for m in UAE_MARKERS):
                    continue
                if not is_relevant_title(title):
                    continue

                full_link = urljoin("https://www.tes.com", canonical)
                posted = ((item.get("advert") or {}).get("startDate") or "")[:10]
                closes = ((item.get("application") or {}).get("closeDate") or "")[:10]
                date_label = f"Posted: {posted}" if posted else ""
                if closes:
                    date_label = f"{date_label} | Closes: {closes}".strip(" |")

                jobs.append({
                    "id": f"tes:{item.get('id') or full_link}",
                    "title": title,
                    "school": employer.strip(),
                    "emirate": detect_emirate(location, employer, title),
                    "location": location,
                    "subject": detect_subject(title),
                    "date_info": date_label or "Active Vacancy",
                    "source": "Tes UAE",
                    "link": full_link,
                })
        except Exception as e:
            print(f"Error fetching Tes ({url}): {e}")
        time.sleep(0.8)

    print(f"Tes UAE jobs fetched: {len(jobs)}")
    return jobs


def fetch_linkedin_jobs() -> list:
    jobs = []
    queries = [
        ("Biology Teacher", "United Arab Emirates"),
        ("Science Teacher", "Sharjah, United Arab Emirates"),
        ("Science Teacher", "Dubai, United Arab Emirates"),
        ("Science Teacher", "Abu Dhabi, United Arab Emirates"),
        ("Lab Assistant OR Laboratory Technician school", "United Arab Emirates"),
    ]

    for keywords, location_query in queries:
        url = (
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
            f"?keywords={quote_plus(keywords)}"
            f"&location={quote_plus(location_query)}"
            "&f_TPR=r2592000&start=0"
        )
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code == 429:
                print(f"LinkedIn rate-limited on '{keywords}' ({location_query}), waiting...")
                time.sleep(5)
                resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200:
                print(f"LinkedIn skipped ({resp.status_code}): {keywords} / {location_query}")
                time.sleep(3)
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select("div.base-search-card")
            for card in cards:
                title_el = card.select_one("h3.base-search-card__title")
                school_el = card.select_one("h4.base-search-card__subtitle")
                loc_el = card.select_one("span.job-search-card__location")
                link_el = card.select_one("a.base-card__full-link")
                time_el = card.select_one("time")

                if not title_el or not link_el or not link_el.get("href"):
                    continue

                title = title_el.get_text(" ", strip=True)
                school = school_el.get_text(" ", strip=True) if school_el else "UAE School"
                loc = loc_el.get_text(" ", strip=True) if loc_el else location_query
                clean_link = link_el["href"].split("?")[0].strip()

                if not any(m in f"{loc} {location_query}".lower() for m in UAE_MARKERS):
                    continue
                if not is_relevant_title(title):
                    continue

                posted_iso = time_el.get("datetime", "").strip() if time_el else ""
                posted_txt = time_el.get_text(" ", strip=True) if time_el else ""
                date_label = f"Posted: {posted_iso}" if posted_iso else (posted_txt or "Recent")

                urn = card.get("data-entity-urn") or clean_link
                jobs.append({
                    "id": f"li:{urn}",
                    "title": title,
                    "school": school,
                    "emirate": detect_emirate(loc, school, title),
                    "location": loc,
                    "subject": detect_subject(title),
                    "date_info": date_label,
                    "source": "LinkedIn",
                    "link": clean_link,
                })
        except Exception as e:
            print(f"Error fetching LinkedIn ({keywords}): {e}")
        time.sleep(3.5)

    print(f"LinkedIn UAE jobs fetched: {len(jobs)}")
    return jobs


def fetch_teachaway_jobs() -> list:
    jobs = []
    url = "https://www.teachaway.com/teaching-jobs-abroad/united-arab-emirates/all-positions/science/any-level"
    skip_slugs = (
        "all-countries",
        "united-arab-emirates",
        "all-positions",
        "/japan/",
        "/china/",
        "/saudi-arabia/",
        "/mexico/",
        "/south-korea/",
        "/thailand/",
        "/vietnam/",
        "/qatar/",
        "/kuwait/",
        "/oman/",
        "/bahrain/",
    )

    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        if resp.status_code != 200:
            print(f"Teach Away skipped ({resp.status_code})")
            return jobs

        soup = BeautifulSoup(resp.text, "html.parser")
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if not href.startswith("/teaching-jobs-abroad/"):
                continue
            if any(skip in href.lower() for skip in skip_slugs):
                continue

            title = a_tag.get_text(" ", strip=True)
            if not title or title.lower().startswith("teach in ") or not is_relevant_title(title):
                continue

            school = "UAE School (Teach Away)"
            loc = "United Arab Emirates"
            start_info = "Active Vacancy"

            container = a_tag.parent
            for _ in range(4):
                if container is None:
                    break
                if container.find(attrs={"data-cy": "job-item-details"}):
                    b_img = container.find("img", alt=re.compile("Building", re.I))
                    if b_img and b_img.parent:
                        school_txt = b_img.parent.get_text(" ", strip=True)
                        if school_txt:
                            school = school_txt
                    m_img = container.find("img", alt=re.compile("Map marker", re.I))
                    if m_img and m_img.parent:
                        loc_txt = m_img.parent.get_text(" ", strip=True)
                        if loc_txt:
                            loc = loc_txt
                    sd_el = container.find(attrs={"data-cy": "job-item-start-date"})
                    if sd_el:
                        start_info = sd_el.get_text(" ", strip=True)
                    break
                container = container.parent

            full_link = urljoin("https://www.teachaway.com", href.split("?")[0])
            jobs.append({
                "id": f"ta:{full_link}",
                "title": title,
                "school": school,
                "emirate": detect_emirate(loc, school, title),
                "location": loc,
                "subject": detect_subject(title),
                "date_info": start_info,
                "source": "Teach Away",
                "link": full_link,
            })
    except Exception as e:
        print(f"Error fetching Teach Away: {e}")

    print(f"Teach Away UAE jobs fetched: {len(jobs)}")
    return jobs


def load_seen_jobs() -> dict:
    if not os.path.exists(SEEN_FILE):
        return {}
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
            if isinstance(data, list):
                return {k: TODAY_STR for k in data}
    except Exception:
        pass
    return {}


def is_recent_discovery(first_seen_str: str) -> bool:
    try:
        seen_date = datetime.strptime(first_seen_str, "%Y-%m-%d").date()
        return (TODAY_UAE.date() - seen_date).days <= 2
    except Exception:
        return True


def build_html(jobs: list, new_count: int) -> str:
    sharjah_count = sum(1 for j in jobs if j["emirate"] == "Sharjah")
    dubai_count = sum(1 for j in jobs if j["emirate"] == "Dubai")
    abudhabi_count = sum(1 for j in jobs if j["emirate"] == "Abu Dhabi")

    if not jobs:
        job_cards_html = """
        <div class="empty-box">
            <p>ഇപ്പോൾ പുതിയ ഒഴിവുകളൊന്നും ലോഡ് ആയില്ല. കുറച്ച് കഴിഞ്ഞ് വീണ്ടും പരിശോധിക്കുക, അല്ലെങ്കിൽ മുകളിലെ <strong>Direct School Portals</strong> ടാബ് വഴി സ്കൂളുകളിൽ നേരിട്ട് അപ്ലൈ ചെയ്യാം.</p>
        </div>
        """
    else:
        cards = []
        for job in jobs:
            is_new = job["is_new"]
            new_badge = '<span class="badge-new">NEW</span>' if is_new else ""
            safe_id = html.escape(job["id"], quote=True)
            safe_emirate = html.escape(job["emirate"], quote=True)
            safe_subject = html.escape(job["subject"], quote=True)
            safe_school = html.escape(job["school"])
            safe_title = html.escape(job["title"])
            safe_loc = html.escape(job["location"])
            safe_date = html.escape(job["date_info"])
            safe_source = html.escape(job["source"])
            safe_link = html.escape(job["link"], quote=True)
            search_blob = html.escape(
                f"{job['title']} {job['school']} {job['emirate']} {job['location']} {job['subject']} {job['source']}".lower(),
                quote=True,
            )

            cards.append(f"""
            <div class="job-card {'is-new-card' if is_new else ''}"
                 data-id="{safe_id}"
                 data-emirate="{safe_emirate}"
                 data-subject="{safe_subject}"
                 data-new="{'yes' if is_new else 'no'}"
                 data-search="{search_blob}">
                <div class="meta">
                    <span class="school">{safe_school}</span>
                    <div class="badges">
                        {new_badge}
                        <span class="badge badge-emirate">{safe_emirate}</span>
                        <span class="badge badge-subject">{safe_subject}</span>
                    </div>
                </div>
                <div class="title">{safe_title}</div>
                <div class="submeta">
                    <span>📍 {safe_loc}</span>
                    <span>📅 {safe_date}</span>
                    <span>🌐 {safe_source}</span>
                </div>
                <div class="actions">
                    <a class="btn" href="{safe_link}" target="_blank" rel="noopener noreferrer">View &amp; Apply ↗</a>
                    <button class="apply-toggle" type="button" onclick="toggleApplied(this)">☐ Mark Applied</button>
                </div>
            </div>
            """)
        job_cards_html = "\n".join(cards)

    portal_cards = []
    for p in DIRECT_PORTALS:
        portal_cards.append(f"""
        <div class="portal-card" data-pemirate="{html.escape(p['emirate'], quote=True)}">
            <div class="meta">
                <span class="school">{html.escape(p['school'])}</span>
                <span class="badge badge-emirate">{html.escape(p['emirate'])}</span>
            </div>
            <div class="portal-note">{html.escape(p['note'])}</div>
            <a class="btn btn-outline" href="{html.escape(p['url'], quote=True)}" target="_blank" rel="noopener noreferrer">Open School Portal ↗</a>
        </div>
        """)
    portal_cards_html = "\n".join(portal_cards)

    template = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>UAE Biology &amp; Science Teaching Vacancies</title>
    <style>
        * { box-sizing: border-box; }
        body { font-family: 'Segoe UI', system-ui, -apple-system, Arial, sans-serif; background: #f0f4f8; margin: 0; padding: 16px; color: #102a43; }
        .container { max-width: 960px; margin: 0 auto; background: #ffffff; padding: 24px; border-radius: 14px; box-shadow: 0 4px 16px rgba(16,42,67,0.08); }
        h1 { margin: 0 0 6px 0; font-size: 24px; color: #102a43; }
        .updated { color: #627d98; font-size: 13.5px; margin-bottom: 18px; }
        .stats-bar { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; margin-bottom: 20px; }
        .stat-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; text-align: center; }
        .stat-box.stat-new { background: #ecfdf5; border-color: #6ee7b7; }
        .stat-num { font-size: 22px; font-weight: 700; color: #102a43; }
        .stat-box.stat-new .stat-num { color: #047857; }
        .stat-label { font-size: 12px; color: #486581; margin-top: 2px; font-weight: 600; }

        .main-tabs { display: flex; gap: 8px; border-bottom: 2px solid #e2e8f0; margin-bottom: 18px; }
        .main-tab { padding: 10px 18px; border: none; background: transparent; font-size: 15px; font-weight: 600; color: #486581; cursor: pointer; border-bottom: 3px solid transparent; margin-bottom: -2px; }
        .main-tab.active { color: #1d4ed8; border-bottom-color: #1d4ed8; }

        .search-wrap { margin-bottom: 14px; }
        .search-input { width: 100%; padding: 11px 14px; border: 1.5px solid #cbd5e1; border-radius: 8px; font-size: 15px; outline: none; }
        .search-input:focus { border-color: #2563eb; box-shadow: 0 0 0 3px rgba(37,99,235,0.12); }

        .filter-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; align-items: center; }
        .filter-label { font-size: 12px; font-weight: 700; color: #627d98; text-transform: uppercase; margin-right: 4px; }
        .filter-btn { padding: 7px 14px; border: 1px solid #cbd5e1; background: #ffffff; color: #334e68; border-radius: 20px; cursor: pointer; font-weight: 600; font-size: 13px; transition: all 0.15s; }
        .filter-btn:hover { border-color: #2563eb; color: #2563eb; }
        .filter-btn.active { background: #2563eb; border-color: #2563eb; color: #ffffff; }
        .filter-btn.btn-new-filter.active { background: #059669; border-color: #059669; color: #ffffff; }

        .result-count { font-size: 13px; color: #627d98; margin: 10px 0 14px 0; font-weight: 600; }

        .job-card { border-left: 5px solid #2563eb; background: #f8fafc; padding: 16px 18px; margin-bottom: 14px; border-radius: 8px; border-top: 1px solid #e2e8f0; border-right: 1px solid #e2e8f0; border-bottom: 1px solid #e2e8f0; }
        .job-card.is-new-card { border-left-color: #059669; background: #f0fdf4; }
        .job-card.applied-card { opacity: 0.72; border-left-color: #94a3b8; background: #f1f5f9; }
        .meta { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }
        .school { font-weight: 700; color: #1d4ed8; font-size: 15px; }
        .badges { display: flex; gap: 6px; flex-wrap: wrap; }
        .badge { padding: 3px 9px; border-radius: 12px; font-size: 11.5px; font-weight: 700; }
        .badge-emirate { background: #e0e7ff; color: #1e40af; }
        .badge-subject { background: #e2e8f0; color: #334e68; }
        .badge-new { background: #059669; color: #ffffff; padding: 3px 9px; border-radius: 12px; font-size: 11px; font-weight: 800; letter-spacing: 0.4px; }
        .title { font-size: 17.5px; margin: 6px 0 8px 0; color: #102a43; font-weight: 600; line-height: 1.35; }
        .submeta { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12.5px; color: #486581; margin-bottom: 12px; }
        .actions { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }

        a.btn { display: inline-block; padding: 8px 15px; background: #2563eb; color: #ffffff; text-decoration: none; border-radius: 6px; font-size: 13.5px; font-weight: 600; }
        a.btn:hover { background: #1e40af; }
        a.btn.btn-outline { background: #ffffff; color: #2563eb; border: 1.5px solid #2563eb; }
        a.btn.btn-outline:hover { background: #2563eb; color: #ffffff; }

        .apply-toggle { padding: 7px 12px; border: 1px solid #cbd5e1; background: #ffffff; color: #334e68; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 600; }
        .apply-toggle.done { background: #dcfce7; border-color: #16a34a; color: #166534; }

        .portal-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 14px; }
        .portal-card { background: #f8fafc; border: 1px solid #e2e8f0; border-left: 4px solid #2563eb; padding: 14px 16px; border-radius: 8px; }
        .portal-note { font-size: 13px; color: #486581; margin: 6px 0 12px 0; }
        .quick-links { background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 10px; padding: 14px 16px; margin-bottom: 18px; }
        .quick-links h3 { margin: 0 0 10px 0; font-size: 15px; color: #1e3a8a; }
        .quick-links .filter-row { margin-bottom: 0; }

        .empty-box { padding: 24px; background: #f8fafc; border-radius: 8px; text-align: center; color: #486581; }
        .hidden { display: none !important; }

        @media (max-width: 600px) {
            body { padding: 8px; }
            .container { padding: 16px; }
            h1 { font-size: 20px; }
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>UAE Biology, Science &amp; Physics Vacancies</h1>
        <div class="updated">Last Auto-Updated: __LAST_UPDATED__ (Auto-updates daily at 8:00 AM &amp; 6:00 PM UAE Time)</div>

        <div class="stats-bar">
            <div class="stat-box stat-new">
                <div class="stat-num">__NEW_COUNT__</div>
                <div class="stat-label">🆕 New (Last 48 hrs)</div>
            </div>
            <div class="stat-box">
                <div class="stat-num">__TOTAL_COUNT__</div>
                <div class="stat-label">📋 Total Live Jobs</div>
            </div>
            <div class="stat-box">
                <div class="stat-num">__SHARJAH_COUNT__</div>
                <div class="stat-label">📍 Sharjah</div>
            </div>
            <div class="stat-box">
                <div class="stat-num">__DUBAI_COUNT__</div>
                <div class="stat-label">📍 Dubai</div>
            </div>
            <div class="stat-box">
                <div class="stat-num">__ABUDHABI_COUNT__</div>
                <div class="stat-label">📍 Abu Dhabi</div>
            </div>
        </div>

        <div class="main-tabs">
            <button class="main-tab active" type="button" onclick="switchTab('vacancies', this)">🔍 Live Vacancies (__TOTAL_COUNT__)</button>
            <button class="main-tab" type="button" onclick="switchTab('portals', this)">🏫 Direct School Portals</button>
        </div>

        <div id="tab-vacancies">
            <div class="search-wrap">
                <input id="search-input" class="search-input" type="text" placeholder="Search Biology, Science, Physics, Chemistry, Lab, GEMS, Sharjah, Dubai..." oninput="applyFilters()">
            </div>

            <div class="filter-row">
                <span class="filter-label">Location:</span>
                <button class="filter-btn active" type="button" onclick="setEmirate('All', this)">All Emirates</button>
                <button class="filter-btn btn-new-filter" type="button" onclick="setEmirate('NEW', this)">🆕 New Only (__NEW_COUNT__)</button>
                <button class="filter-btn" type="button" onclick="setEmirate('Sharjah', this)">Sharjah</button>
                <button class="filter-btn" type="button" onclick="setEmirate('Dubai', this)">Dubai</button>
                <button class="filter-btn" type="button" onclick="setEmirate('Abu Dhabi', this)">Abu Dhabi</button>
                <button class="filter-btn" type="button" onclick="setEmirate('UAE (All)', this)">UAE (All)</button>
            </div>

            <div class="filter-row">
                <span class="filter-label">Subject:</span>
                <button class="filter-btn active" type="button" onclick="setSubject('All', this)">All Subjects</button>
                <button class="filter-btn" type="button" onclick="setSubject('Biology', this)">Biology / Botany</button>
                <button class="filter-btn" type="button" onclick="setSubject('Science', this)">General Science</button>
                <button class="filter-btn" type="button" onclick="setSubject('Physics/Chem', this)">Physics / Chemistry</button>
                <button class="filter-btn" type="button" onclick="setSubject('Lab', this)">Lab Assistant / Tech</button>
            </div>

            <div id="result-count" class="result-count">Showing __TOTAL_COUNT__ vacancies</div>

            <div id="job-list">
                __JOB_CARDS__
            </div>
        </div>

        <div id="tab-portals" class="hidden">
            <div class="quick-links">
                <h3>⚡ One-Click Live Search on Major UAE Job Portals</h3>
                <div class="filter-row">
                    <a class="btn" href="https://www.tes.com/jobs/browse/biology-united-arab-emirates" target="_blank" rel="noopener noreferrer">Tes Biology UAE ↗</a>
                    <a class="btn" href="https://www.tes.com/jobs/browse/science-united-arab-emirates" target="_blank" rel="noopener noreferrer">Tes Science UAE ↗</a>
                    <a class="btn" href="https://www.linkedin.com/jobs/search/?keywords=Biology%20OR%20Science%20Teacher&location=Sharjah%2C%20United%20Arab%20Emirates&f_TPR=r604800" target="_blank" rel="noopener noreferrer">LinkedIn Sharjah (7 days) ↗</a>
                    <a class="btn" href="https://www.linkedin.com/jobs/search/?keywords=Biology%20OR%20Science%20Teacher&location=Dubai%2C%20United%20Arab%20Emirates&f_TPR=r604800" target="_blank" rel="noopener noreferrer">LinkedIn Dubai (7 days) ↗</a>
                    <a class="btn" href="https://www.teachaway.com/teaching-jobs-abroad/united-arab-emirates/all-positions/science/any-level" target="_blank" rel="noopener noreferrer">Teach Away UAE ↗</a>
                </div>
            </div>

            <div class="filter-row">
                <span class="filter-label">School Emirate:</span>
                <button class="filter-btn active" type="button" onclick="filterPortals('All', this)">All</button>
                <button class="filter-btn" type="button" onclick="filterPortals('Sharjah', this)">Sharjah</button>
                <button class="filter-btn" type="button" onclick="filterPortals('Dubai', this)">Dubai</button>
                <button class="filter-btn" type="button" onclick="filterPortals('Abu Dhabi', this)">Abu Dhabi</button>
            </div>

            <div class="portal-grid">
                __PORTAL_CARDS__
            </div>
        </div>
    </div>

    <script>
        let currentEmirate = 'All';
        let currentSubject = 'All';
        const APPLIED_KEY = 'uae_teaching_applied_jobs_v1';

        function getAppliedMap() {
            try { return JSON.parse(localStorage.getItem(APPLIED_KEY) || '{}'); }
            catch (e) { return {}; }
        }

        function saveAppliedMap(map) {
            try { localStorage.setItem(APPLIED_KEY, JSON.stringify(map)); } catch (e) {}
        }

        function toggleApplied(btn) {
            const card = btn.closest('.job-card');
            if (!card) return;
            const jobId = card.dataset.id;
            const map = getAppliedMap();
            if (map[jobId]) {
                delete map[jobId];
                btn.textContent = '☐ Mark Applied';
                btn.classList.remove('done');
                card.classList.remove('applied-card');
            } else {
                const today = new Date().toISOString().slice(0, 10);
                map[jobId] = today;
                btn.textContent = '✓ Applied (' + today + ')';
                btn.classList.add('done');
                card.classList.add('applied-card');
            }
            saveAppliedMap(map);
        }

        function restoreAppliedState() {
            const map = getAppliedMap();
            document.querySelectorAll('.job-card').forEach(card => {
                const id = card.dataset.id;
                if (map[id]) {
                    card.classList.add('applied-card');
                    const btn = card.querySelector('.apply-toggle');
                    if (btn) {
                        btn.textContent = '✓ Applied (' + map[id] + ')';
                        btn.classList.add('done');
                    }
                }
            });
        }

        function switchTab(tabName, btn) {
            document.querySelectorAll('.main-tab').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById('tab-vacancies').classList.toggle('hidden', tabName !== 'vacancies');
            document.getElementById('tab-portals').classList.toggle('hidden', tabName !== 'portals');
        }

        function setEmirate(emirate, btn) {
            currentEmirate = emirate;
            btn.parentElement.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            applyFilters();
        }

        function setSubject(subject, btn) {
            currentSubject = subject;
            btn.parentElement.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            applyFilters();
        }

        function applyFilters() {
            const q = (document.getElementById('search-input').value || '').trim().toLowerCase();
            let visible = 0;

            document.querySelectorAll('.job-card').forEach(card => {
                const em = card.dataset.emirate;
                const subj = card.dataset.subject;
                const isNew = card.dataset.new === 'yes';
                const blob = card.dataset.search || '';

                let matchEmirate = true;
                if (currentEmirate === 'NEW') {
                    matchEmirate = isNew;
                } else if (currentEmirate !== 'All') {
                    matchEmirate = (em === currentEmirate);
                }

                const matchSubject = (currentSubject === 'All' || subj === currentSubject);
                const matchSearch = (!q || blob.includes(q));

                const show = matchEmirate && matchSubject && matchSearch;
                card.style.display = show ? 'block' : 'none';
                if (show) visible++;
            });

            document.getElementById('result-count').textContent = 'Showing ' + visible + ' vacancies';
        }

        function filterPortals(emirate, btn) {
            btn.parentElement.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            document.querySelectorAll('.portal-card').forEach(card => {
                const show = (emirate === 'All' || card.dataset.pemirate === emirate);
                card.style.display = show ? 'block' : 'none';
            });
        }

        restoreAppliedState();
    </script>
</body>
</html>
"""

    return (
        template
        .replace("__LAST_UPDATED__", TODAY_UAE.strftime("%d %b %Y, %I:%M %p UAE Time"))
        .replace("__NEW_COUNT__", str(new_count))
        .replace("__TOTAL_COUNT__", str(len(jobs)))
        .replace("__SHARJAH_COUNT__", str(sharjah_count))
        .replace("__DUBAI_COUNT__", str(dubai_count))
        .replace("__ABUDHABI_COUNT__", str(abudhabi_count))
        .replace("__JOB_CARDS__", job_cards_html)
        .replace("__PORTAL_CARDS__", portal_cards_html)
    )


def main():
    all_jobs = []
    all_jobs.extend(fetch_tes_jobs())
    all_jobs.extend(fetch_linkedin_jobs())
    all_jobs.extend(fetch_teachaway_jobs())

    # ഡ്യൂപ്ലിക്കേറ്റ് ഒഴിവുകൾ ഒഴിവാക്കുന്നു (Link + Title അടിസ്ഥാനത്തിൽ)
    dedup = {}
    for job in all_jobs:
        key = f"{job['link'].lower().rstrip('/')}|{job['title'].lower()}"
        if key not in dedup:
            dedup[key] = job
    unique_jobs = list(dedup.values())

    # പുതിയ ഒഴിവുകൾ തിരിച്ചറിയാൻ seen_jobs.json ഉപയോഗിക്കുന്നു (വെബ്‌സൈറ്റിൽ NEW ബാഡ്ജ് കാണിക്കാൻ)
    seen_map = load_seen_jobs()
    for job in unique_jobs:
        jid = job["id"]
        if jid not in seen_map:
            seen_map[jid] = TODAY_STR
        job["first_seen"] = seen_map[jid]
        job["is_new"] = is_recent_discovery(seen_map[jid])

    # പഴയ (60 ദിവസത്തിലധികം) എൻട്രികൾ ക്ലീൻ ചെയ്യുന്നു
    cleaned_seen = {}
    for k, v in seen_map.items():
        try:
            if (TODAY_UAE.date() - datetime.strptime(v, "%Y-%m-%d").date()).days <= 60:
                cleaned_seen[k] = v
        except Exception:
            cleaned_seen[k] = TODAY_STR

    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(cleaned_seen, f, ensure_ascii=False, indent=2, sort_keys=True)

    # NEW ഒഴിവുകൾ + Sharjah/Biology ഒഴിവുകൾ മുകളിൽ കാണിക്കുന്നു
    emirate_rank = {"Sharjah": 0, "Dubai": 1, "Abu Dhabi": 2, "Ajman": 3, "UAE (All)": 4, "Northern Emirates": 5}
    subject_rank = {"Biology": 0, "Science": 1, "Lab": 2, "Physics/Chem": 3}

    unique_jobs.sort(
        key=lambda j: (
            0 if j["is_new"] else 1,
            emirate_rank.get(j["emirate"], 9),
            subject_rank.get(j["subject"], 9),
            j["school"].lower(),
        )
    )

    new_count = sum(1 for j in unique_jobs if j["is_new"])
    html_output = build_html(unique_jobs, new_count)

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_output)

    print(f"Done! Total unique vacancies: {len(unique_jobs)} | New (last 48h): {new_count}")


if __name__ == "__main__":
    main()
