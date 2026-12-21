"""Render public examples only. Never include a camera-generated phrase."""
from PIL import Image
from probe.app import render
from test_generation import setup, capture, run_tool


if __name__ == "__main__":
    menu,_ = setup([])
    _,camera = capture()
    _,dice = run_tool("5",["4"]+list("123456"*8+"12")+["ok"]*4+["5"])
    _,final = run_tool("6",["4"]+["a","ok"]*11+["4"]+["0"]*7+["ok","4"])
    frames = [render(menu.app),camera[25],camera[52],camera[53],dice[0],dice[49],
              dice[51],dice[-1],final[-10],final[-3],final[-2],final[-1]]
    sheet = Image.new("RGB",(664,1076),"#383838")
    for i, frame in enumerate(frames):
        sheet.paste(frame,(8+328*(i%2),8+178*(i//2)))
    sheet.save("build/generation.png")
