"""Exercise the isolated Milestone B stack in Microsoft Edge."""
import io
import json
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4

from PIL import Image, ImageDraw
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent
ORIGIN = "http://127.0.0.1:18413"
title = "Synthetic blue keyring MB-" + uuid4().hex[:8]
photo = Image.new("RGB", (480, 320), "#e5f1ff")
draw = ImageDraw.Draw(photo)
draw.ellipse((100, 90, 220, 210), outline="#1a4d86", width=16)
draw.rounded_rectangle((200, 138, 365, 165), radius=10, fill="#1a4d86")
draw.rectangle((325, 148, 345, 198), fill="#1a4d86")
buffer = io.BytesIO()
photo.save(buffer, "PNG")

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1200, "height": 820})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    health = page.request.get(f"{ORIGIN}/health")
    health_body = health.json()
    assert health.status == 200 and health_body["status"] == "ready"
    assert page.goto(f"{ORIGIN}/ui/new").status == 200
    page.locator("#title").fill(title)
    page.locator("#description").fill("Generated checkpoint example. There is no real owner.")
    page.locator("#category").fill("Keys")
    page.locator("#location").fill("Demo library")
    page.locator("#event_date").fill(page.locator("#event_date").get_attribute("max"))
    page.locator("#photo").set_input_files(
        {"name": "synthetic-keyring.png", "mimeType": "image/png", "buffer": buffer.getvalue()}
    )
    page.wait_for_function("document.querySelector('#photo-preview img, img#photo-preview')?.naturalWidth > 0")
    with page.expect_response(lambda response: response.url.endswith("/ui/reports") and response.request.method == "POST") as submitted:
        page.locator("form.report-form button[type=submit]").click()
    assert submitted.value.status == 303
    expect(page.get_by_role("heading", name=title)).to_be_visible()
    detail = page.url
    report_id = detail.rstrip("/").split("/")[-1]
    assert page.reload().status == 200
    expect(page.get_by_role("heading", name=title)).to_be_visible()
    page.wait_for_function("Array.from(document.images).some(i => i.src.includes('/photo') && i.naturalWidth > 0)")
    page.screenshot(path=ROOT / "report-detail.png")
    detail_api = page.request.get(f"{ORIGIN}/reports/{report_id}")
    assert detail_api.status == 200 and detail_api.json()["title"] == title
    image = page.request.get(f"{ORIGIN}/reports/{report_id}/photo")
    image_type = image.headers["content-type"]
    assert image.status == 200 and image_type.startswith("image/")
    query = urlencode({"q": title, "category": "  kEyS  ", "kind": "lost"})
    search = page.goto(f"{ORIGIN}/?{query}")
    assert search.status == 200
    expect(page.get_by_text(title, exact=True)).to_be_visible()
    assert page.locator("datalist option").count() >= 1
    page.screenshot(path=ROOT / "home-search.png")
    page.goto(f"{ORIGIN}/?{urlencode({'q': title, 'category': 'Books'})}")
    expect(page.get_by_text(title, exact=True)).to_have_count(0)
    assert page.request.get(f"{ORIGIN}/admin").status == 404
    assert not errors
    browser.close()

result = {
    "date": "2026-12-14",
    "revision": "72a371c3220e7bacfdc9aca03954f7ebbc84bc1b",
    "health": {"http": 200, "body": health_body},
    "synthetic_title": title,
    "post_form": 303,
    "detail_reload": 200,
    "detail_api": 200,
    "photo": {"http": 200, "type": image_type},
    "search": "Title plus mixed-case padded category matched; mismatched category excluded it.",
    "category_suggestions": "present",
    "public_admin": 404,
    "browser_page_errors": len(errors),
}
(ROOT / "browser-workflow.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
