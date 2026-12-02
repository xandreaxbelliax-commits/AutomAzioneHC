"""Grayscale Euclidean morphology, preserving all selection coverage levels."""
import math
import numpy as np
from PIL import Image

def resize_weighted_selection(mask,pixels):
    import cv2
    amount=abs(float(pixels));lower=math.floor(amount);fraction=amount-lower
    image=mask if mask.mode=='L' else mask.convert('L')
    bounds=image.getbbox()
    if bounds is None:return Image.new('L',image.size)
    margin=math.ceil(amount)
    box=(max(0,bounds[0]-margin),max(0,bounds[1]-margin),min(image.width,bounds[2]+margin),min(image.height,bounds[3]+margin))
    cropped=(box[2]-box[0])*(box[3]-box[1])<image.width*image.height/2
    source=np.asarray(image.crop(box) if cropped else image)
    def at(radius):
        if radius==0:return source
        y,x=np.ogrid[-radius:radius+1,-radius:radius+1]
        kernel=(x*x+y*y<=radius*radius).astype(np.uint8)
        operation=cv2.dilate if pixels>0 else cv2.erode
        return operation(source,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
    first=at(lower)
    if fraction:
        first=cv2.addWeighted(first,1-fraction,at(lower+1),fraction,0)
    result=Image.fromarray(first)
    if cropped:
        full=Image.new('L',image.size);full.paste(result,box[:2]);return full
    return result
