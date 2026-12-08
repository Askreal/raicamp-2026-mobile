"""Turn the magic-theme cheat sheets into A4 PDFs.

Run:  python3 make_pdf.py     (needs: pip install playwright, and Google Chrome)
Makes student_cheatsheet.pdf and staff_cheatsheet.pdf.
Prints a warning for any page whose content does not fit.
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
SHEETS = {
    "student_cheatsheet_magic.html": "student_cheatsheet.pdf",
    "staff_cheatsheet_magic.html": "staff_cheatsheet.pdf",
}


async def make_pdf(browser, source: Path, target: Path):
    page = await browser.new_page()
    warnings = []
    page.on("console", lambda m: warnings.append(m.text) if "OVERFLOW" in m.text else None)
    await page.goto(source.as_uri(), wait_until="networkidle")
    await page.evaluate("document.fonts.ready")
    await page.pdf(path=str(target), format="A4", print_background=True,
                   margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
    await page.close()
    for w in warnings:
        print(f"WARNING ({source.name}):", w)
    print("wrote", target)


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        for source, target in SHEETS.items():
            await make_pdf(browser, HERE / source, HERE / target)
        await browser.close()


asyncio.run(main())
