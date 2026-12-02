"""Small composited preview; Windows supplies the app badge separately."""
from PIL import Image,ImageDraw
def feather_icon(pixels=256):
    image=Image.new('RGBA',(1024,1024));draw=ImageDraw.Draw(image);size=1000;x=12;y=12
    draw.rounded_rectangle((x,y,x+size,y+size),radius=size//4,fill='#17334fee',outline='#9adfff')
    points=[(x+size*.23,y+size*.77),(x+size*.3,y+size*.32),(x+size*.68,y+size*.14),(x+size*.82,y+size*.3),(x+size*.65,y+size*.65)]
    draw.polygon(points,fill='#d9f4ff');draw.line((x+size*.17,y+size*.86,x+size*.7,y+size*.27),fill='#49c6f0',width=max(1,size//14))
    return image.resize((pixels,pixels),Image.Resampling.LANCZOS)
def make_project_preview(document,size=512):
    factor=min(1,size/max(document.size));dimensions=tuple(max(1,round(value*factor)) for value in document.size)
    result=Image.new('RGBA',dimensions)
    for layer in document.layers:
        if not layer.visible or not layer.opacity:continue
        pixels=layer.pixels.resize(tuple(max(1,round(v*factor)) for v in layer.pixels.size),Image.Resampling.LANCZOS)
        if layer.opacity!=100:pixels.putalpha(pixels.getchannel('A').point([round(v*layer.opacity/100) for v in range(256)]))
        result.alpha_composite(pixels,(round(layer.x*factor),round(layer.y*factor)))
    return result
