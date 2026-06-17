import httpx
import xml.etree.ElementTree as ET

ARXIV_API_URL = "https://export.arxiv.org/api/query"

async def search_arxiv(query: str, max_results: int = 10) -> list[dict]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending"
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(ARXIV_API_URL, params=params)
        resp.raise_for_status()
        return _parse_arxiv_xml(resp.text)


def _parse_arxiv_xml(xml_text: str) -> list[dict]:
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(xml_text)
    results = []
    for entry in root.findall("atom:entry", ns):
        arxiv_id = entry.find("atom:id", ns).text.split("/")[-1]
        title = entry.find("atom:title", ns).text.strip().replace("\n", " ")
        summary = entry.find("atom:summary", ns).text.strip().replace("\n", " ") if entry.find("atom:summary", ns) is not None else ""
        authors = [a.find("atom:name", ns).text for a in entry.findall("atom:author", ns)]
        pdf_links = [lnk.get("href") for lnk in entry.findall("atom:link", ns) if lnk.get("title") == "pdf"]

        comment_el = entry.find("arxiv:comment", ns)
        comment = comment_el.text.strip() if comment_el is not None else None

        categories = [cat.get("term") for cat in entry.findall("atom:category", ns)]

        doi_el = entry.find("arxiv:doi", ns)
        doi = doi_el.text.strip() if doi_el is not None else None

        published_el = entry.find("atom:published", ns)
        published = published_el.text.strip() if published_el is not None else None

        results.append({
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": summary,
            "authors": authors,
            "pdf_url": pdf_links[0] if pdf_links else None,
            "arxiv_comment": comment,
            "arxiv_categories": categories,
            "arxiv_doi": doi,
            "published_date": published,
        })
    return results


async def fetch_pdf_first_page_text(arxiv_id: str) -> str:
    import fitz
    url = f"https://arxiv.org/pdf/{arxiv_id}"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        doc = fitz.open(stream=resp.content, filetype="pdf")
        texts = []
        for page_num in range(min(3, len(doc))):
            texts.append(doc[page_num].get_text())
        doc.close()
        text = "\n".join(texts)
        return text[:10000] if len(text) > 10000 else text
