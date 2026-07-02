from ddgs import DDGS
import requests
from bs4 import BeautifulSoup
import re
import csv

MODEL = "qwen3"
MAX_SEARCH_RESULTS_PER_INDUSTRY = 10
MAX_TOTAL_WEBSITES_TO_CHECK = 50
MAX_QUALIFIED_LEADS = 10
MIN_LEAD_SCORE = 80

BAD_DOMAINS = [
    "thomasnet",
    "iqsdirectory",
    "metoree",
    "made-in-china",
    "alibaba",
    "globalsources",
    "manta",
    "yellowpages",
    "zoominfo",
    "linkedin",
    "facebook",
    "youtube",
    "wikipedia",
]

INDUSTRIES = [
    "water treatment equipment manufacturer OEM bronze brass aluminum United States",
    "pump manufacturer water treatment OEM bronze brass aluminum United States",
    "blower manufacturer industrial air handling OEM aluminum castings United States",
    "compressor manufacturer industrial OEM aluminum bronze cast components United States",
    "flow control equipment manufacturer OEM brass bronze aluminum United States",
]


def search_web(query, max_results=MAX_SEARCH_RESULTS_PER_INDUSTRY):
    results = []

    with DDGS() as ddgs:
        for result in ddgs.text(query, max_results=max_results):
            url = result.get("href", "")

            if not url:
                continue

            if any(domain in url.lower() for domain in BAD_DOMAINS):
                continue

            results.append({
                "title": result.get("title", "No title"),
                "url": url,
                "snippet": result.get("body", "")
            })

    return results


def read_website(url):
    try:
        response = requests.get(
            url,
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()

        text = soup.get_text(separator=" ")
        cleaned_text = " ".join(text.split())

        return cleaned_text[:5000]

    except Exception as error:
        return f"Could not read website: {error}"


def ask_ai(prompt):
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False
        },
        timeout=240
    )

    response.raise_for_status()
    return response.json()["response"]


def get_lead_score(analysis):
    match = re.search(r"Lead Score:\s*(\d+)", analysis)

    if match:
        return int(match.group(1))

    return 0


def analyze_company(result):
    website_text = read_website(result["url"])

    prompt = f"""
You are a manufacturing sales research assistant.

Our company is a non-ferrous casting supplier.

We want CUSTOMERS, not competitors.

Reject:
- foundries
- casting suppliers
- die casters
- directories
- job boards
- distributors only
- small decorative parts companies

Prioritize OEMs that manufacture:
- water equipment
- pumps
- blowers
- compressors
- air handling equipment
- flow control equipment
- industrial machinery

We prefer heavier industrial components.

Score the company as a potential customer for brass, bronze, aluminum, or copper alloy castings.

Scoring Rules:

90-100 = Excellent OEM customer that clearly buys castings
80-89 = Strong potential customer
60-79 = Possible customer
40-59 = Weak customer
1-39 = Probably not a customer
0 = Foundry, competitor, directory, distributor, reseller, or irrelevant

IMPORTANT:
The Lead Score MUST be an integer from 0 to 100.
Never use words like High, Medium, Low, Good, Excellent, or Maybe for the score.

Return EXACTLY this format:

Company:
Potential Customer: Yes/No
Lead Score: 0
Customer Type:
Products They Make:
Why They May Need Castings:
Likely Alloys Needed:
Foundry/Supplier/Competitor?: Yes/No
Next Action:

Search Result Title:
{result["title"]}

Website:
{result["url"]}

Website text:
{website_text}
"""

    return ask_ai(prompt)


def collect_unique_websites():
    seen_urls = set()
    all_results = []

    for industry in INDUSTRIES:
        print(f"Searching: {industry}")
        results = search_web(industry)

        for result in results:
            if result["url"] in seen_urls:
                continue

            seen_urls.add(result["url"])
            all_results.append(result)

            if len(all_results) >= MAX_TOTAL_WEBSITES_TO_CHECK:
                return all_results

    return all_results


def main():
    print("AI Manufacturing Scout v0.7")
    print("Searching for potential casting CUSTOMERS...\n")

    all_results = collect_unique_websites()

    print(f"\nFound {len(all_results)} unique websites.")
    print(f"Only showing leads with score {MIN_LEAD_SCORE} or higher.\n")

    qualified_count = 0
    output_file = "qualified_leads.csv"

    with open(output_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Company Analysis"])

        for i, result in enumerate(all_results, start=1):
            ...
    

    
    for i, result in enumerate(all_results, start=1):
        if qualified_count >= MAX_QUALIFIED_LEADS:
            break

        print(f"Checking {i}/{len(all_results)}...")

        try:
            analysis = analyze_company(result)
        except Exception as error:
            print(f"Skipped due to error: {error}")
            continue

        score = get_lead_score(analysis)

        if score < MIN_LEAD_SCORE:
            continue

        qualified_count += 1

        print("=" * 50)
        print("QUALIFIED LEAD:")
        print(analysis)
        print()

    print("=" * 50)
    print(f"Done. Qualified leads found: {qualified_count}")


if __name__ == "__main__":
    main()