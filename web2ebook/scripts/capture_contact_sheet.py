import argparse
from pathlib import Path
from PIL import Image, ImageDraw

parser = argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('--start',type=int,default=1)
parser.add_argument('--end',type=int,required=True)
args = parser.parse_args()
qa = args.directory/'qa-captures'
qa.mkdir(exist_ok=True)
for start in range(args.start,args.end+1,30):
    end = min(start+29,args.end)
    sheet=Image.new('RGB',(1500,((end-start+6)//6)*360),'#ddd')
    draw=ImageDraw.Draw(sheet)
    for offset,index in enumerate(range(start,end+1)):
        file=args.directory/'raw'/f'{index:03}.jpg'
        with Image.open(file) as im:
            im.thumbnail((240,327))
            x,y=(offset%6)*250,(offset//6)*360
            sheet.paste(im,(x,y+22))
            draw.text((x+5,y+4),str(index),fill='black')
    target=qa/f'pages_{start:03}_{end:03}.jpg'
    sheet.save(target,quality=92)
    print(target)
