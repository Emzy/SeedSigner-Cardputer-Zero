"""Generate preview files exclusively from the built-in public example."""
from pathlib import Path
from PIL import Image
from probe.app import render
from test_wallet import example, flow


def main():
    root = Path("build")
    app = example(True)
    rows = [render(app)]
    rows.append(flow(app, "7", [*"TREZOR", "ok", "ok"])[-1])
    rows.append(render(app))
    addresses = flow(app,"6",["4","4","4","back","back","back","back"])
    rows.extend([addresses[3],addresses[4]])
    export = flow(app,"7",["4","4","5","ok","ok","back"])
    rows.extend(export[-3:])
    sheet = Image.new("RGB",(664,720),"#383838")
    for i, image in enumerate(rows):
        sheet.paste(image,(8+328*(i%2),8+178*(i//2)))
    sheet.save(root / "wallet-preview.png")


if __name__ == "__main__":
    main()
