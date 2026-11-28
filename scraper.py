import requests
from bs4 import BeautifulSoup
from datetime import datetime
from urllib.parse import urljoin

# ഷാർജ, ദുബായ്, അബുദാബി സ്കൂളുകളുടെ കരിയർ പേജ് ലിങ്കുകൾ
URLS = [
    # --- SHARJAH SCHOOLS ---
    {"emirate": "Sharjah", "school": "Ambassador School Sharjah", "url": "https://www.ambassadorschool.com/careers"},
    {"emirate": "Sharjah", "school": "Delhi Private School (DPS) Sharjah", "url": "https://www.dpssharjah.com/careers"},
    {"emirate": "Sharjah", "school": "GEMS Our Own English High School Sharjah", "url": "https://www.gemseducation.com/careers"},
    {"emirate": "Sharjah", "school": "GEMS Millennium School Sharjah", "url": "https://www.gemseducation.com/careers"},
    {"emirate": "Sharjah", "school": "Sharjah Indian School", "url": "https://www.sissharjah.com/careers"},
    {"emirate": "Sharjah", "school": "India International School Sharjah", "url": "https://www.iissharjah.com/careers"},
    {"emirate": "Sharjah", "school": "Leaders Private School Sharjah", "url": "https://www.leaderssharjah.com/careers"},
    {"emirate": "Sharjah", "school": "wesgreen International School Sharjah", "url": "https://www.gemseducation.com/careers"},

    # --- DUBAI SCHOOLS ---
    {"emirate": "Dubai", "school": "The Millennium School Dubai", "url": "https://www.gemseducation.com/careers"},
    {"emirate": "Dubai", "school": "The Aquila School Dubai", "url": "https://theaquilaschool.com/careers/"},
    {"emirate": "Dubai", "school": "The Indian High School (IHS) Dubai", "url": "https://www.ihsdubai.org/careers"},
    {"emirate": "Dubai", "school": "Delhi Private School (DPS) Dubai", "url": "https://www.dpsdubai.com/careers"},
    {"emirate": "Dubai", "school": "GEMS Modern Academy Dubai", "url": "https://www.gemseducation.com/careers"},
    {"emirate": "Dubai", "school": "GEMS New Millennium School Dubai", "url": "https://www.gemseducation.com/careers"},
    {"emirate": "Dubai", "school": "JSS International School Dubai", "url": "https://www.jssisdubai.com/careers"},
    {"emirate": "Dubai", "school": "Credence High School Dubai", "url": "https://www.credencehighschool.com/careers"},
    {"emirate": "Dubai", "school": "Ambassador School Dubai", "url": "https://www.ambassadordubai.com/careers"},

    # --- ABU DHABI SCHOOLS ---
    {"emirate": "Abu Dhabi", "school": "Abu Dhabi Indian School (ADIS)", "url": "https://www.adisuae.com/careers"},
    {"emirate": "Abu Dhabi", "school": "Sunrise English Private School Abu Dhabi", "url": "https://www.seps-auh.com/careers"},
    {"emirate": "Abu Dhabi", "school": "Bright Riders School Abu Dhabi", "url": "https://www.brightriders.ae/careers"},
    {"emirate": "Abu Dhabi", "school": "GEMS United Indian School Abu Dhabi", "url": "https://www.gemseducation.com/careers"},
    {"emirate": "Abu Dhabi", "school": "Mayoor Private School Abu Dhabi", "url": "https://www.mayoorschoolad.com/careers"},
    {"emirate": "Abu Dhabi", "school": "The Model School Abu Dhabi", "url": "https://www.themodelschool.ae/careers"},
    {"emirate": "Abu Dhabi", "school": "Private International English School (Bharatiya Vidya Bhavan)", "url": "https://www.bhavansabudhabi.com/careers"}
]

# തിരയേണ്ട വിഷയങ്ങളും തസ്തികകളും
KEYWORDS = [
    "biology", "science", "physics", "chemistry", "botany", 
    "natural science", "lab assistant", "laboratory", "teacher", "educator"
]

found_jobs = []
visited_urls = set()
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

for site in URLS:
    url = site["url"]
    if url in visited_urls:
        continue
    visited_urls.add(url)
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(response.text, "html.parser")
        
        for link in soup.find_all("a", href=True):
            text = link.get_text(" ", strip=True)
            href = link["href"]
            
            if any(k in text.lower() for k in KEYWORDS) and 5 < len(text) < 120:
                full_link = urljoin(url, href)
                school_label = "GEMS Education (All UAE Schools)" if "gemseducation.com" in url else site["school"]
                emirate_label = "UAE (All)" if "gemseducation.com" in url else site["emirate"]
                
                found_jobs.append({
                    "emirate": emirate_label,
                    "school": school_label,
                    "title": text,
                    "link": full_link
                })
    except Exception as e:
        print(f"Error checking {site['school']}: {e}")

# ഡ്യൂപ്ലിക്കേറ്റ് ലിങ്കുകൾ ഒഴിവാക്കുന്നു
unique_jobs = list({job['link'] + job['title']: job for job in found_jobs}.values())

# വെബ്സൈറ്റ് പേജ് (index.html) നിർമ്മിക്കുന്നു
html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>UAE Teaching Vacancies (Sharjah, Dubai, Abu Dhabi)</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f0f4f8; margin: 0; padding: 20px; }}
        .container {{ max-width: 900px; margin: auto; background: white; padding: 25px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }}
        h1 {{ color: #102a43; margin-bottom: 5px; font-size: 24px; }}
        .updated {{ color: #627d98; font-size: 14px; margin-bottom: 15px; }}
        .filters {{ margin-bottom: 20px; display: flex; gap: 10px; flex-wrap: wrap; }}
        .filter-btn {{ padding: 8px 16px; border: 1px solid #2b6cb0; background: white; color: #2b6cb0; border-radius: 20px; cursor: pointer; font-weight: 600; }}
        .filter-btn.active, .filter-btn:hover {{ background: #2b6cb0; color: white; }}
        .job-card {{ border-left: 5px solid #2b6cb0; background: #f8fafc; padding: 15px 20px; margin-bottom: 14px; border-radius: 6px; }}
        .meta {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }}
        .school {{ font-weight: bold; color: #2b6cb0; font-size: 15px; }}
        .badge {{ background: #e2e8f0; color: #334e68; padding: 3px 10px; border-radius: 12px; font-size: 12px; font-weight: bold; }}
        .title {{ font-size: 18px; margin: 6px 0 12px 0; color: #102a43; font-weight: 500; }}
        a.btn {{ display: inline-block; padding: 7px 14px; background: #2b6cb0; color: white; text-decoration: none; border-radius: 5px; font-size: 14px; font-weight: 500; }}
        a.btn:hover {{ background: #1a365d; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Biology, Science & Physics Vacancies (UAE)</h1>
        <div class="updated">Last Auto-Updated: {datetime.now().strftime('%d %b %Y, %I:%M %p')} UTC | Total Found: {len(unique_jobs)}</div>
        
        <div class="filters">
            <button class="filter-btn active" onclick="filterJobs('All')">All Emirates</button>
            <button class="filter-btn" onclick="filterJobs('Sharjah')">Sharjah</button>
            <button class="filter-btn" onclick="filterJobs('Dubai')">Dubai</button>
            <button class="filter-btn" onclick="filterJobs('Abu Dhabi')">Abu Dhabi</button>
        </div>

        <div id="job-list">
"""

if not unique_jobs:
    html_content += "<p>ഇന്ന് പുതിയ ഒഴിവുകളൊന്നും കണ്ടെത്തിയില്ല. നാളെ വീണ്ടും പരിശോധിക്കുക.</p>"
else:
    for job in unique_jobs:
        html_content += f"""
        <div class="job-card" data-emirate="{job['emirate']}">
            <div class="meta">
                <span class="school">{job['school']}</span>
                <span class="badge">{job['emirate']}</span>
            </div>
            <div class="title">{job['title']}</div>
            <a class="btn" href="{job['link']}" target="_blank">View & Apply</a>
        </div>
        """

html_content += """
        </div>
    </div>
    <script>
        function filterJobs(emirate) {
            document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
            event.target.classList.add('active');
            document.querySelectorAll('.job-card').forEach(card => {
                if (emirate === 'All' || card.dataset.emirate === emirate || card.dataset.emirate === 'UAE (All)') {
                    card.style.display = 'block';
                } else {
                    card.style.display = 'none';
                }
            });
        }
    </script>
</body>
</html>
"""

with open("index.html", "w", encoding="utf-8") as f:
    f.write(html_content)
