"""Build standalone Pages tools. Run python -m core.tool_website_factory after edits."""

from __future__ import annotations

import html
import json
from pathlib import Path

BASE = "https://skillupdateupdate-ctrl.github.io/manas-ciel-os/"
DOCS = Path(__file__).resolve().parents[1] / "docs"
LANGS = ["English", "తెలుగు", "हिन्दी", "Bahasa Indonesia"]


def tr(row: str) -> list[str]:
    parts = row.split("|")
    if len(parts) != len(LANGS) or not all(parts):
        raise ValueError(row)
    return parts


def field(label: str, value: float | str, step: float | str = 1):
    return {"labels": tr(label), "value": value, "step": step}


UI = {
    "back": "All tools|అన్ని సాధనాలు|सभी टूल|Semua alat",
    "reset": "Reset example|ఉదాహరణను తిరిగి పెట్టు|उदाहरण रीसेट करें|Atur ulang contoh",
    "copy": "Copy result|ఫలితం కాపీ చేయి|परिणाम कॉपी करें|Salin hasil",
    "copied": "Copied|కాపీ అయింది|कॉपी हुआ|Disalin",
    "copyError": "Select the result to copy|కాపీ కోసం ఫలితాన్ని ఎంచుకోండి|कॉपी के लिए परिणाम चुनें|Pilih hasil untuk menyalin",
    "output": "Result|ఫలితం|परिणाम|Hasil",
    "input": "Inputs|వివరాలు|इनपुट|Masukan",
    "clear": "Clear|తుడిచివేయి|मिटाएँ|Hapus",
    "paste": "Paste|అతికించు|चिपकाएँ|Tempel",
    "space": "Space|ఖాళీ|स्पेस|Spasi",
    "close": "Done|పూర్తి|पूर्ण|Selesai",
    "speak": "Dictate|మాట్లాడండి|बोलें|Dikte",
    "micError": "Use the keypad or paste|కీప్యాడ్ వాడండి లేదా అతికించండి|कीपैड या पेस्ट इस्तेमाल करें|Gunakan papan tombol atau tempel",
    "voice": "Voice may use an online service. Use public examples only.|వాయిస్ ఆన్‌లైన్ సేవను వాడవచ్చు. బహిరంగ ఉదాహరణలే వాడండి.|आवाज़ ऑनलाइन भेजी जा सकती है। केवल सार्वजनिक उदाहरण दें।|Suara dapat dikirim ke layanan daring. Hanya gunakan contoh publik.",
    "invalid": "Check inputs and units|వివరాలు, ప్రమాణాలు చూడండి|इनपुट व इकाई जाँचें|Periksa masukan dan satuan",
    "clinical": "For education only. Do not use for diagnosis or treatment.|విద్య కోసం మాత్రమే. నిర్ధారణ లేదా చికిత్సకు వాడవద్దు.|केवल शिक्षा के लिए। निदान या उपचार हेतु नहीं।|Hanya untuk pendidikan. Bukan untuk diagnosis atau terapi.",
    "male": "Male|పురుషుడు|पुरुष|Laki-laki",
    "female": "Female|స్త్రీ|महिला|Perempuan",
    "print": "Print|ప్రింట్|प्रिंट|Cetak",
}
AGE = field("Age · years|వయసు · సంవత్సరాలు|आयु · वर्ष|Usia · tahun", 45)
WT = field("Weight · kg|బరువు · kg|वज़न · kg|Berat · kg", 70, 0.5)
SEX = field("Sex coefficient|లింగ గుణకం|लिंग गुणांक|Koefisien jenis kelamin", 0, "sex")
YEARS = field("Term · years|కాలం · సంవత్సరాలు|अवधि · वर्ष|Jangka · tahun", 10)
TOOLS = {
    "abg": (
        "ABG & Winter’s formula|ABG & వింటర్ సూత్రం|ABG और विंटर सूत्र|AGD & rumus Winter",
        "Expected PaCO₂ = 1.5 × HCO₃⁻ + 8 ± 2, only for metabolic acidosis. Anion gap excludes K⁺ and is uncorrected for albumin.|జీవక్రియ అసిడోసిస్‌లో మాత్రమే అంచనా PaCO₂ = 1.5 × HCO₃⁻ + 8 ± 2. గ్యాప్‌లో K⁺ లేదు, ఆల్బుమిన్ సవరణ లేదు.|केवल मेटाबोलिक एसिडोसिस में अपेक्षित PaCO₂ = 1.5 × HCO₃⁻ + 8 ± 2। गैप में K⁺ और एल्बुमिन सुधार नहीं है।|PaCO₂ harapan = 1,5 × HCO₃⁻ + 8 ± 2 hanya untuk asidosis metabolik. Celah anion tanpa K⁺ atau koreksi albumin.",
        [
            field("pH|pH|pH|pH", 7.29, 0.01),
            field("PaCO₂ · mmHg|PaCO₂ · mmHg|PaCO₂ · mmHg|PaCO₂ · mmHg", 30),
            field("HCO₃⁻ · mmol/L|HCO₃⁻ · mmol/L|HCO₃⁻ · mmol/L|HCO₃⁻ · mmol/L", 14),
            field("Na⁺ · mmol/L|Na⁺ · mmol/L|Na⁺ · mmol/L|Na⁺ · mmol/L", 138),
            field("Cl⁻ · mmol/L|Cl⁻ · mmol/L|Cl⁻ · mmol/L|Cl⁻ · mmol/L", 101),
        ],
        [
            "Anion gap · mmol/L|అయాన్ గ్యాప్ · mmol/L|ऐनायन गैप · mmol/L|Celah anion · mmol/L",
            "Expected PaCO₂ · mmHg|అంచనా PaCO₂ · mmHg|अपेक्षित PaCO₂ · mmHg|Prediksi PaCO₂ · mmHg",
            "Measured − predicted center · mmHg|కొలత − అంచనా మధ్య విలువ · mmHg|मापा − अनुमानित मध्य · mmHg|Terukur − titik tengah · mmHg",
            "Check indication first|ముందుగా వర్తిస్తుందో చూడండి|पहले उपयुक्तता जाँचें|Periksa indikasi dahulu",
        ],
    ),
    "egfr": (
        "Kidney function · eGFR & CrCl|మూత్రపిండాల పనితీరు · eGFR & CrCl|गुर्दे की कार्यक्षमता · eGFR और CrCl|Fungsi ginjal · eGFR & CrCl",
        "Adults with stable creatinine only. CKD-EPI 2021 and Cockcroft–Gault using entered weight. Estimates are not interchangeable.|స్థిర క్రియాటినిన్ గల పెద్దలకు మాత్రమే. CKD-EPI 2021, ఇచ్చిన బరువుతో Cockcroft–Gault. అంచనాలు వేర్వేరు.|स्थिर क्रिएटिनिन वाले वयस्कों के लिए। CKD-EPI 2021 व दिए वज़न पर Cockcroft–Gault। अनुमान अलग हैं।|Dewasa dengan kreatinin stabil. CKD-EPI 2021 dan Cockcroft–Gault memakai berat yang diisi. Kedua nilai berbeda makna.",
        [
            AGE,
            WT,
            SEX,
            field(
                "Serum creatinine · mg/dL|సీరం క్రియాటినిన్ · mg/dL|सीरम क्रिएटिनिन · mg/dL|Kreatinin serum · mg/dL",
                1.2,
                0.1,
            ),
        ],
        [
            "eGFR · mL/min/1.73 m²|eGFR · mL/min/1.73 m²|eGFR · mL/min/1.73 m²|eGFR · mL/min/1,73 m²",
            "CrCl · mL/min|CrCl · mL/min|CrCl · mL/min|CrCl · mL/min",
        ],
    ),
    "bmi": (
        "Adult BMI & BMR|పెద్దల BMI & BMR|वयस्क BMI और BMR|BMI & BMR dewasa",
        "BMI = kg/m². Mifflin–St Jeor resting energy estimate for adults, not a dietary target.|BMI = kg/m². పెద్దలకు Mifflin–St Jeor విశ్రాంతి శక్తి అంచనా, ఆహార లక్ష్యం కాదు.|BMI = kg/m²। वयस्कों के लिए Mifflin–St Jeor विश्राम ऊर्जा अनुमान, आहार लक्ष्य नहीं।|BMI = kg/m². Perkiraan energi istirahat Mifflin–St Jeor untuk dewasa, bukan target asupan.",
        [AGE, WT, SEX, field("Height · cm|ఎత్తు · cm|ऊँचाई · cm|Tinggi · cm", 170)],
        [
            "BMI · kg/m²|BMI · kg/m²|BMI · kg/m²|BMI · kg/m²",
            "BMR · kcal/day|BMR · kcal/రోజు|BMR · kcal/दिन|BMR · kkal/hari",
        ],
    ),
    "payout": (
        "USD to INR · freelance payout|USD నుంచి INR · ఫ్రీలాన్స్ ఆదాయం|USD से INR · फ़्रीलांस भुगतान|USD ke INR · pembayaran lepas",
        "Enter the actual exchange quote and fees. Example rate only. Taxes excluded.|వాస్తవ మారకం, రుసుములు ఇవ్వండి. నమూనా రేటు మాత్రమే. పన్నులు లేవు.|वास्तविक दर व शुल्क भरें। दर उदाहरण है। कर शामिल नहीं।|Masukkan kurs dan biaya aktual. Kurs hanya contoh. Belum termasuk pajak.",
        [
            field("Invoice · USD|బిల్లు · USD|बिल · USD|Tagihan · USD", 500, 10),
            field("INR per USD|ఒక USD కి INR|प्रति USD में INR|INR per USD", 85, 0.1),
            field(
                "Platform fee · %|ప్లాట్‌ఫాం రుసుము · %|प्लैटफ़ॉर्म शुल्क · %|Biaya platform · %",
                10,
            ),
            field(
                "Withdrawal fee · INR|విత్‌డ్రా రుసుము · INR|निकासी शुल्क · INR|Biaya tarik · INR",
                150,
                10,
            ),
        ],
        [
            "Net payout · ₹|నికర ఆదాయం · ₹|शुद्ध भुगतान · ₹|Pembayaran bersih · ₹",
            "Fees · ₹|రుసుములు · ₹|शुल्क · ₹|Biaya · ₹",
        ],
    ),
    "emi": (
        "Loan EMI & SIP projection|రుణ EMI & SIP అంచనా|ऋण EMI और SIP अनुमान|Angsuran EMI & proyeksi SIP",
        "Monthly compounding, end-of-month deposits. Separate loan and investment examples. Returns are hypothetical.|నెలవారీ చక్రవడ్డీ, నెల చివర జమ. రుణం, పెట్టుబడి వేరు. రాబడి ఊహ మాత్రమే.|मासिक चक्रवृद्धि, माह के अंत में जमा। ऋण व निवेश अलग उदाहरण हैं। लाभ अनुमानित है।|Bunga majemuk bulanan, setoran akhir bulan. Contoh pinjaman dan investasi terpisah. Imbal hasil hipotetis.",
        [
            field("Loan · ₹|రుణం · ₹|ऋण · ₹|Pinjaman · ₹", 500000, 10000),
            field(
                "Loan interest · %/yr|రుణ వడ్డీ · %/ఏడాది|ऋण ब्याज · %/वर्ष|Bunga · %/tahun",
                9,
                0.25,
            ),
            YEARS,
            field("SIP · ₹/month|SIP · ₹/నెల|SIP · ₹/माह|SIP · ₹/bulan", 2500, 100),
            field(
                "SIP return · %/yr|SIP రాబడి · %/ఏడాది|SIP लाभ · %/वर्ष|Imbal hasil · %/tahun",
                6,
                0.25,
            ),
        ],
        [
            "EMI · ₹|EMI · ₹|EMI · ₹|EMI · ₹",
            "Total interest · ₹|మొత్తం వడ్డీ · ₹|कुल ब्याज · ₹|Total bunga · ₹",
            "SIP future value · ₹|SIP భవిష్యత్ విలువ · ₹|SIP भविष्य मूल्य · ₹|Nilai akhir SIP · ₹",
        ],
    ),
    "gst": (
        "GST & profit margin|GST & లాభ శాతం|GST और लाभ मार्जिन|GST & margin laba",
        "India · add GST to the base price. Margin = profit ÷ pre-tax sales. Confirm the applicable tax rate.|భారత్ · మూల ధరకు GST కలపండి. మార్జిన్ = లాభం ÷ పన్ను ముందు అమ్మకాలు. పన్ను రేటు సరిచూడండి.|भारत · मूल मूल्य में GST जोड़ें। मार्जिन = लाभ ÷ कर पूर्व बिक्री। कर दर जाँचें।|India · tambahkan GST ke harga dasar. Margin = laba ÷ penjualan sebelum pajak. Periksa tarif pajak.",
        [
            field(
                "Pre-tax price · ₹|పన్ను ముందు ధర · ₹|कर पूर्व मूल्य · ₹|Harga dasar · ₹",
                2500,
                100,
            ),
            field("Cost · ₹|ఖర్చు · ₹|लागत · ₹|Biaya · ₹", 1750, 50),
            field("GST · %|GST · %|GST · %|GST · %", 18),
        ],
        [
            "Invoice total · ₹|మొత్తం · ₹|कुल बिल · ₹|Total tagihan · ₹",
            "GST · ₹|GST · ₹|GST · ₹|GST · ₹",
            "Margin · %|మార్జిన్ · %|मार्जिन · %|Margin · %",
        ],
    ),
    "json": (
        "JSON formatter & validator|JSON ఆకృతి & తనిఖీ|JSON स्वरूप व जाँच|Format & validasi JSON",
        "Check syntax and indent with two spaces. Duplicate keys are preserved.|వాక్యనిర్మాణాన్ని తనిఖీ చేసి రెండు ఖాళీలతో అమర్చండి. పునరావృత కీలు అలాగే ఉంటాయి.|सिंटैक्स जाँचें और दो स्पेस से सजाएँ। दोहराई कुंजियाँ रहती हैं।|Periksa sintaks dan rapikan dengan dua spasi. Kunci duplikat dipertahankan.",
        [
            field(
                "Source JSON|అసలు JSON|मूल JSON|Sumber JSON",
                '{"locale":"te-IN","voice":true,"modes":["read","write"]}',
                "text",
            )
        ],
        [
            "Valid JSON|సరైన JSON|मान्य JSON|JSON valid",
            "Invalid JSON|తప్పు JSON|अमान्य JSON|JSON tidak valid",
        ],
    ),
    "words": (
        "Word & token counter|పదాలు & టోకెన్ల లెక్క|शब्द और टोकन संख्या|Hitung kata & token",
        "Whitespace-separated words. Rough English token estimate = characters ÷ 4. Other scripts and models may differ substantially.|ఖాళీలతో వేరైన పదాలు. ఇంగ్లీష్ టోకెన్ల అంచనా = అక్షరాలు ÷ 4. ఇతర లిపులు, మోడళ్లలో తేడా ఉండవచ్చు.|स्पेस से अलग शब्द। अंग्रेज़ी टोकन अनुमान = अक्षर ÷ 4। अन्य लिपियों व मॉडल में अंतर संभव है।|Kata dipisahkan spasi. Perkiraan token Inggris = karakter ÷ 4. Aksara dan model lain bisa sangat berbeda.",
        [
            field(
                "Text|పాఠ్యం|पाठ|Teks",
                "Speak Telugu. Build in English. Publish in both.",
                "text",
            )
        ],
        [
            "Words|పదాలు|शब्द|Kata",
            "Unicode code points|యూనికోడ్ చిహ్నాలు|यूनिकोड कोड पॉइंट|Titik kode Unicode",
            "Estimated tokens|అంచనా టోకెన్లు|अनुमानित टोकन|Perkiraan token",
        ],
    ),
    "seo": (
        "SEO meta & JSON-LD generator|SEO మెటా & JSON-LD తయారీ|SEO मेटा और JSON-LD जनरेटर|Generator meta SEO & JSON-LD",
        "Review the page metadata before inserting it in the HTML head. HTTPS links only.|HTML head లో చేర్చే ముందు వివరాలు చూడండి. HTTPS లింకులు మాత్రమే.|HTML head में जोड़ने से पहले जाँचें। केवल HTTPS लिंक।|Tinjau metadata sebelum memasukkannya ke head HTML. Hanya tautan HTTPS.",
        [
            field("Title|శీర్షిక|शीर्षक|Judul", "MANAS-CIEL · ECG Lab", "text"),
            field(
                "Description|వివరణ|विवरण|Deskripsi",
                "Explore cardiac conduction with interactive rhythm strips.",
                "text",
            ),
            field("Page URL|పేజీ URL|पृष्ठ URL|URL halaman", BASE + "ecg.html", "text"),
        ],
        ["HTML snippet|HTML కోడ్|HTML कोड|Cuplikan HTML"],
    ),
    "entropy": (
        "Shannon password entropy|షానన్ పాస్‌వర్డ్ ఎంట్రోపీ|शैनन पासवर्ड एंट्रॉपी|Entropi kata sandi Shannon",
        "Public sample strings only. Never enter a real password. Empirical symbol entropy measures character distribution, not password security.|నమూనాలు మాత్రమే. అసలు పాస్‌వర్డ్ ఇవ్వవద్దు. ఇది అక్షరాల విస్తరణను మాత్రమే కొలుస్తుంది.|केवल उदाहरण। असली पासवर्ड न डालें। यह अक्षरों का वितरण मापता है, सुरक्षा नहीं।|Hanya contoh publik. Jangan masukkan kata sandi asli. Entropi mengukur distribusi simbol, bukan keamanan.",
        [field("Example string|నమూనా|उदाहरण|Contoh", "ABRACADABRA", "text")],
        [
            "Bits per symbol|చిహ్నానికి బిట్లు|बिट प्रति चिह्न|Bit per simbol",
            "Distinct symbols|ప్రత్యేక చిహ్నాలు|अलग चिह्न|Simbol unik",
        ],
    ),
}


def ai_toggle(slug: str, *, embedded: bool = False) -> str:
    # Cross-page isolation prevents an optional third-party script reading
    # dictation, password examples, financial values or calculator inputs.
    base = BASE if embedded else ("" if slug == "voice" else "../")
    return (
        Path(__file__)
        .with_name("puter_toggle.html")
        .read_text("utf8")
        .replace("@@AIURL@@", base + "ai.html#" + slug)
    )


def render(slug: str) -> str:
    links = ""
    if slug == "index":
        links = "".join(
            f'<a class="card" href="{key}.html">{html.escape(tr(value[0])[0])}</a>'
            for key, value in TOOLS.items()
        )
        titles = tr("Pocket tools|చిన్న సాధనాలు|छोटे उपकरण|Alat saku")
        notes = tr(
            "Ten tools. Calculations run in your browser.|పది సాధనాలు. మీ బ్రౌజర్‌లోనే లెక్కలు.|दस टूल। गणना आपके ब्राउज़र में होती है।|Sepuluh alat. Perhitungan berjalan di peramban Anda."
        )
        extra = {"tools": {key: tr(value[0]) for key, value in TOOLS.items()}}
    else:
        title, note, fields, labels = TOOLS[slug]
        titles, notes = tr(title), tr(note)
        extra = {"fields": fields, "labels": [tr(row) for row in labels]}
    data = {
        "slug": slug,
        "titles": titles,
        "notes": notes,
        "languages": LANGS,
        "ui": {key: tr(value) for key, value in UI.items()},
        **extra,
    }
    template = Path(__file__).with_name("tool_shell.html").read_text(encoding="utf-8")
    return (
        template.replace("@@TITLE@@", html.escape(titles[0]))
        .replace("@@LINKS@@", links)
        .replace("</body>", ai_toggle(slug) + "</body>")
        .replace("@@DESCRIPTION@@", html.escape(notes[0]))
        .replace("@@URL@@", BASE + "tools/" + slug + ".html")
        .replace(
            "@@DATA@@", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        )
    )


def inline_scores(page):
    return page.replace('<script src="scorecard.js"></script>',"<script>"+(DOCS/"scorecard.js").read_text("utf8")+"</script>")


def embedded_ecg() -> str:
    """Inline the local renderer for Streamlit component iframes with no base URL."""
    page = (DOCS / "ecg.html").read_text(encoding="utf-8")
    js = (DOCS / "vendor/three.ecg.min.js").read_text(encoding="utf-8")
    page=inline_scores(page)
    return page.replace(
        '<script src="vendor/three.ecg.min.js"></script>',
        "<script>" + js + "</script>",
    )


def build(root: Path = DOCS) -> None:
    """Regenerate the deterministic static output, including the discovery files."""
    directory = root / "tools"
    directory.mkdir(exist_ok=True, parents=True)
    pages = ["", "ecg.html","xray.html","neet_pg.html", "voice.html", "lead.html"]
    for key in ["index", *TOOLS]:
        (directory / (key + ".html")).write_text(render(key), encoding="utf-8")
        pages.append("tools/" + key + ".html")
    links = "\n".join(f"  <url><loc>{BASE}{page}</loc></url>" for page in pages)
    (root / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + links
        + "\n</urlset>\n",
        encoding="utf-8",
    )
    (root / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nSitemap: " + BASE + "sitemap.xml\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build()
