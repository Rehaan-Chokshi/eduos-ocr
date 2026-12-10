from pathlib import Path
from html import escape

ROOT = Path("demo_source")

samples = {
    "english": (
        "en",
        [
            "Energy is the ability to do work.",
            "Photosynthesis is the process by which plants prepare food.",
            "Q. What is CPU?",
            "Ans. Central Processing Unit."
        ]
    ),

    "hindi": (
        "hi",
        [
            "प्रकाश संश्लेषण वह प्रक्रिया है जिससे पौधे भोजन बनाते हैं।",
            "प्रश्न: ऊर्जा क्या है?",
            "उत्तर: कार्य करने की क्षमता।"
        ]
    ),

    "gujarati": (
        "gu",
        [
            "ઊર્જા એટલે કાર્ય કરવાની ક્ષમતા.",
            "પદાર્થોને આકર્ષતા બળને ગુરુત્વાકર્ષણ કહેવાય છે.",
            "પ્રશ્ન: પ્રકાશસંશ્લેષણ એટલે શું?",
            "જવાબ: પ્રકાશની મદદથી વનસ્પતિ ખોરાક બનાવે છે."
        ]
    )
}

def main():
    for language, (code, lines) in samples.items():

        folder = ROOT / language
        folder.mkdir(parents=True, exist_ok=True)

        content = "\n".join(
            f"<p>{escape(line)}</p>"
            for line in lines
        )

        html = f"""
        <!DOCTYPE html>
        <html lang="{code}">
        <head>
            <meta charset="UTF-8">
            <title>{language} OCR Test</title>
            <style>
                body {{
                    font-family: sans-serif;
                    font-size: 24px;
                    margin: 60px;
                    line-height: 1.6;
                }}
                p {{
                    margin: 12px 0;
                }}
            </style>
        </head>
        <body>
            {content}
        </body>
        </html>
        """

        path = folder / "sample.html"
        path.write_text(html, encoding="utf-8")

        print("Created:", path)

    print("Demo source files created.")


if __name__ == "__main__":
    main()
