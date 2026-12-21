"""Public sample screens from the application navigation loop."""
from pathlib import Path
from PIL import Image
from test_menu import navigate, EXAMPLE, REQUEST

def preview():
    h,trace,images = navigate(EXAMPLE+["back","5","4","f","ok","5"])
    assert not h.storage.seeds and trace[-1] == "MainMenuView"
    _,_,tools = navigate(["6"])
    _,_,network = navigate(["4","ok"],REQUEST,setup=lambda h:setattr(h.app,"network","M"))
    sheet = Image.new("RGB",(652,708),"#333333")
    for n,image in enumerate([images[0],images[1],images[3],images[4],images[6],images[-2],
                              tools[-1],network[1]]):
        sheet.paste(image,(4+324*(n%2),4+176*(n//2)))
    Path("build").mkdir(exist_ok=True)
    sheet.save("build/menu.png")

if __name__ == "__main__":
    preview()
