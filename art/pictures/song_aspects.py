"""The pictures of a song's three aspects (frontend/public/pictures/song/*.svg), shown on a memory's
card in the dream (frontend/src/presentation/ui/song.ts; worlds spec, "The three aspects of a song").

Each aspect has its own shape, so they are told apart at a glance: a topic is a square card with one
big object, a feeling is the cat's face on a round badge in its glow's colour (theme.ts feelingGlow),
and a listener is an arch with whoever is in it. Colours are STYLE.md's, two flat tones a material.

    python3 art/pictures/song_aspects.py     # writes every file again

A new topic in the story needs a `topic("<its words, lower case, with dashes>", ...)` here.
"""
import os
import re
from pathlib import Path

OUT = str(Path(__file__).resolve().parents[2] / "frontend/public/pictures/song") + "/"
os.makedirs(OUT, exist_ok=True)

# Shapes below: P a filled path, S a stroked one, C a circle, E an ellipse, R a rectangle.
INK='#1C1D22';PAPER='#D9CDB4';CREAM='#E8E4DC';GOLD='#E3C58A';GLOW='#E8B566';BULB='#FFE3A0';RED='#C8483B';TEAL='#5FA39A';VIO='#8A7FA8';BLUE='#2E3A52';CLAY='#C98A6C';BRICK='#6E4038';BRICK2='#5A332D';AMBER='#C99A54';HAZE='#6E6478';LEAF='#3E5E44';CAT='#D98841';CAT2='#B86A30';GREY='#8E8B98'
def save(n,b,defs=''):
    open(OUT+n+'.svg','w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">\n{defs}{b}\n</svg>\n')
P=lambda d,f,x='':f'<path d="{d}" fill="{f}" {x}/>'.replace(' />','/>')
S=lambda d,c,w=2,x='':f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {x}/>'.replace(' />','/>')
C=lambda x,y,r,f:f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}"/>'
E=lambda x,y,a,b,f,t='':f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}" fill="{f}" {t}/>'.replace(' />','/>')
R=lambda x,y,w,h,f,r=0:f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}"/>'
# ---- topics: a square card, one big object
def topic(n,bg,b): save('topic-'+n,'\n'.join([R(1,1,62,62,bg,8)]+b))
topic('the-guitar',BLUE,['<g transform="rotate(40 32 32)">',R(29.5,1,5,32,BRICK),R(27.5,-3,9,9,BRICK2,2),
  P('M32 28 C40 28 42 33 40 38 C39 41 45 43 45 50 C45 58 39 62 32 62 C25 62 19 58 19 50 C19 43 25 41 24 38 C22 33 24 28 32 28Z',GLOW),
  P('M32 28 C40 28 42 33 40 38 C39 41 45 43 45 50 C45 58 39 62 32 62Z',AMBER),C(32,43,5,INK),R(26,53,12,3,BRICK2,1),S('M31 2 V53 M33.4 2 V53',CREAM,.9),'</g>'])
topic('kindness',LEAF,[P('M32 54 C12 40 9 30 12 21 C15 12 27 11 32 21 C37 11 49 12 52 21 C55 30 52 40 32 54Z',RED),
  P('M32 54 C52 40 55 30 52 21 C49 12 37 11 32 21Z','#A23A33'),
  P('M24 24 H40 L38 43 H26Z',CREAM),P('M32 24 H40 L38 43 H32Z',PAPER),R(23,21.5,18,3.5,'#FFFFFF',1.5)])
topic('the-stage','#26272E',[P('M32 4 L12 56 H52Z',BULB,'opacity=".35"'),E(32,55,22,4.5,GLOW),
  P('M1 9 Q1 1 9 1 H20 C20 22 14 38 5 52 H1Z',RED),P('M63 9 Q63 1 55 1 H44 C44 22 50 38 59 52 H63Z','#A23A33'),
  S('M9 3 C9 20 7 30 3 40 M55 3 C55 20 57 30 61 40',BRICK2,1.6),
  S('M32 28 V54 M25 55 H39',INK,3),R(27.5,14,9,15,GREY,4.5),P('M32 14 A4.5 4.5 0 0 1 36.5 18.5 V24.5 A4.5 4.5 0 0 1 32 29Z',HAZE),S('M28 20 H36',INK,1.4)])
DOG='#A65A3E';DOG2='#7E4030'
topic('the-dog',TEAL,[P('M18 20 C10 20 7 34 9 46 C11 52 17 51 19 45 L22 28Z',DOG2),P('M46 20 C54 20 57 34 55 46 C53 52 47 51 45 45 L42 28Z','#663226'),
  P('M17 24 C17 12 47 12 47 24 L45 42 C43 54 21 54 19 42Z',DOG),P('M32 15 C42 15 47 17 47 24 L45 42 C44 50 38 51.500 32 51.500Z',DOG2),
  E(32,42,10,8.5,PAPER),P('M26 37 Q32 33 38 37 Q37 42 32 42.500 Q27 42 26 37Z',INK),S('M32 42 V46 Q28 49 26 46 M32 46 Q36 49 38 46',INK,1.8),
  C(25,29,2.6,INK),C(39,29,2.6,INK),
  P('M15 21 C11 8 28 3 43 5 C50 6 53 11 47 13 C51 14 51 18 47 20 C38 14 26 16 15 21Z',BRICK2)])
# The joke-shop disguise, with nobody behind it: a cat here would look like a feeling.
topic('hiding',AMBER,[P('M27 27 H37 L42 42 C42 48 22 48 22 42Z',CLAY),P('M32 27 H37 L42 42 C42 46.500 37 47 32 47Z','#A86A55'),
  C(18,25,12,INK),C(46,25,12,INK),C(18,25,8.500,CREAM),C(46,25,8.500,CREAM),P('M12 31 L24 19 A8.500 8.500 0 0 0 12 19 A8.500 8.500 0 0 0 12 31Z','#FFFFFF'),P('M40 31 L52 19 A8.500 8.500 0 0 0 40 19 A8.500 8.500 0 0 0 40 31Z','#FFFFFF'),
  S('M28 23 Q32 19 36 23',INK,3.500),S('M7 10 Q17 4 27 10 M37 10 Q47 4 57 10',BRICK2,4.500),
  P('M32 46 C25 42 17 45 14 50 C11 54 7 53 6 50 C5 59 20 62 32 53Z',BRICK2),P('M32 46 C39 42 47 45 50 50 C53 54 57 53 58 50 C59 59 44 62 32 53Z','#3F2320')])
RAT='#A9A6B2';RAT2='#8E879C'
topic('the-song-master',HAZE,[C(14,19,11,RAT2),C(14,19,7.500,CLAY),C(50,19,11,'#746D84'),C(50,19,7.500,'#A86A55'),
  P('M14 60 C14 50 22 48 32 48 C42 48 50 50 50 60 V63 H14Z','#5B4F7A'),
  P('M17 26 C17 12 47 12 47 26 C47 38 39 53 32 53 C25 53 17 38 17 26Z',RAT),P('M32 15.500 C42 15.500 47 19 47 26 C47 38 39 53 32 53Z',RAT2),
  S('M16 23 L28 26 M48 23 L36 26','#FFFFFF',4.500),C(25,31,2.3,INK),C(39,31,2.3,INK),E(32,50,4,3,CLAY),
  S('M25 45 L8 41 M25 48 L8 49 M39 45 L56 41 M39 48 L56 49',CREAM,1.300)])
topic('the-band',BRICK,[S('M12 33 V60 M52 33 V60',GREY,2),E(12,24,11,2.8,GOLD,'transform="rotate(-10 12 24)"'),E(52,24,11,2.8,AMBER,'transform="rotate(10 52 24)"'),S('M12 25 V34 M52 25 V34',GREY,2),
  C(32,43,17,CREAM),P('M32 26 A17 17 0 0 1 32 60Z',PAPER),'<circle cx="32" cy="43" r="17" fill="none" stroke="%s" stroke-width="3.500"/>'%RED,
  P('M29 50 V36 L39 34 V47',"none",f'stroke="{INK}" stroke-width="2.4"'),E(26.5,50,3.2,2.400,INK),E(36.5,47.500,3.2,2.4,INK),
  S('M20 6 L38 22 M44 6 L26 22',GLOW,3),C(19.500,5.500,2.500,GLOW),C(44.500,5.500,2.500,GLOW)])
# ---- feelings: a round badge in the glow's colour, the cat's face
def cat(ears='up'):
    l={'up':'M15 34 L15 9 L30 19Z','down':'M17 32 L4 25 L24 19Z'}[ears]; r={'up':'M49 34 L49 9 L34 19Z','down':'M47 32 L60 25 L40 19Z'}[ears]
    il={'up':'M18.500 25 L18.500 15 L25 20Z','down':'M16 28 L9 25.500 L19 23Z'}[ears]; ir={'up':'M45.500 25 L45.500 15 L39 20Z','down':'M48 28 L55 25.500 L45 23Z'}[ears]
    return [P(l,CAT),P(r,CAT2),P(il,BRICK),P(ir,BRICK),P('M13 34 C13 20 22 17 32 17 C42 17 51 20 51 34 C51 45 42 53 32 53 C22 53 13 45 13 34Z',CAT),
      P('M32 17 C42 17 51 20 51 34 C51 45 42 53 32 53Z',CAT2),E(32,43,10,7.500,CREAM),P('M29.500 38 H34.500 L32 41Z',BRICK),S('M32 18 V23 M27 19 V22 M37 19 V22',BRICK,1.800)]
eye=lambda x,y,a=4.600,b=5.200,px=0,py=0,pr=2.500:E(x,y,a,b,'#FFFFFF')+C(x+px,y+py,pr,INK)
def feel(n,col,b,ears='up'): save('feeling-'+n,'\n'.join([C(32,32,31,col),f'<circle cx="32" cy="32" r="25.500" fill="{INK}" opacity=".38"/>']+cat(ears)+b))
star=lambda x,y,r,f:P(f'M{x} {y-r} L{x+r*.28} {y-r*.28} L{x+r} {y} L{x+r*.28} {y+r*.28} L{x} {y+r} L{x-r*.28} {y+r*.28} L{x-r} {y} L{x-r*.28} {y-r*.28}Z',f)
feel('hopeful',GLOW,[eye(23,32,5,5.800,1,-2.600),eye(41,32,5,5.800,1,-2.600),S('M27 44 Q32 49 37 44',INK,2),star(51,12,10,BULB),star(38,6.500,4.500,BULB)])
feel('touched',CLAY,[S('M18 33 Q23 28 28 33 M36 33 Q41 28 46 33',INK,2.600),S('M27.500 43.500 Q32 48 36.500 43.500',INK,2),
  P('M20 36 C16 42 17 45 20 45 C23 45 24 42 20 36Z','#A9D3DC'),P('M44 36 C40 42 41 45 44 45 C47 45 48 42 44 36Z','#A9D3DC'),
  P('M32 17 C23 11 22 6 24.500 3.500 C27 1.500 31 3 32 6 C33 3 37 1.500 39.500 3.500 C42 6 41 11 32 17Z',RED)])
feel('nervous',VIO,[eye(23,32,4.600,5.400,3,0,1.900),eye(41,32,4.600,5.400,3,0,1.900),S('M18 25 L26 23 M46 25 L38 23',INK,2),
  S('M24.500 45.500 L27.500 43 L30.500 46 L33.500 43 L36.500 46 L39.500 43.500',INK,2),
  P('M54 14 C48 23 50 27 54 27 C58 27 60 23 54 14Z','#A9D3DC'),P('M10 20 C6 26 7 29 10 29 C13 29 14 26 10 20Z','#A9D3DC')])
feel('angry',RED,[P('M17 29 L28 34 C27 38 19 38 17 29Z','#FFFFFF'),P('M47 29 L36 34 C37 38 45 38 47 29Z','#FFFFFF'),C(24.500,33.800,2,INK),C(39.500,33.800,2,INK),S('M16 26 L28.500 32 M48 26 L35.500 32',INK,3.400),
  P('M25 42 H39 V48 H25Z','#FFFFFF',f'stroke="{INK}" stroke-width="1.800"'),S('M29.600 42 V48 M34.400 42 V48 M25 45 H39',INK,1.200),
  S('M26 9 C22 6 29 5 25 1.500 M38 9 C34 6 41 5 37 1.500',CREAM,2.600)],'down')
feel('cheeky',TEAL,[eye(23,32,5,5.400,.500,.500,2.700),S('M36 30 L46 33 L36 35.500',INK,2.600),S('M17 24 Q22 20 28 24',INK,2),S('M24 42 Q31 49 41 41',INK,2.200),P('M31 46 Q37 47 38.500 43.500 L41 49 C41 54 33 54 32 49Z',RED),S('M36 47 L36.800 50',BRICK2,1.300)])
feel('proud',BULB,[S('M18 31 Q23 36 28 31 M36 31 Q41 36 46 31',INK,2.600),S('M24 42 Q32 50 40 42',INK,2.400),
  P('M19 18 L17 3 L25 9 L32 1 L39 9 L47 3 L45 18Z',GLOW),P('M32 1 L39 9 L47 3 L45 18 H32Z',AMBER),C(32,13,2.200,RED),C(24,14,1.600,TEAL),C(40,14,1.600,TEAL)])
feel('afraid',GREY,[eye(22.500,31,6.500,7.500,0,0,1.500),eye(41.500,31,6.500,7.500,0,0,1.500),E(32,46,4.500,5.200,INK),E(32,48.500,2.600,2,RED),
  S('M10 40 L6 43 M10 46 L7 50 M54 40 L58 43 M54 46 L57 50',CREAM,2)],'down')
feel('sad',BLUE,[eye(23,34,4.600,4.400,0,1.200),eye(41,34,4.600,4.400,0,1.200),P('M17 32 Q22 26 29 28.500 V32 Q23 30 17 34Z',CAT2),P('M47 32 Q42 26 35 28.500 V32 Q41 30 47 34Z','#9B5626'),
  S('M17 29 L27 24.500 M47 29 L37 24.500',INK,2.200),S('M26.500 48 Q32 42 37.500 48',INK,2.200),P('M21 39 C16 47 17.500 51 21 51 C24.500 51 26 47 21 39Z','#A9D3DC')],'down')
# ---- listeners: an arch, like a stage door, with who is in it
ARCH='M3 63 V31 A29 29 0 0 1 61 31 V63Z'
def lis(n,bg,b): save('listener-'+n,'\n'.join(['<g clip-path="url(#a)">',P(ARCH,bg)]+b+['</g>',f'<path d="M4.250 61.750 V31 A27.750 27.750 0 0 1 59.750 31 V61.750Z" fill="none" stroke="{GOLD}" stroke-width="2.500"/>']),f'<clipPath id="a"><path d="{ARCH}"/></clipPath>\n')
def head(x,y,s,f,ears):
    e={'cat':P('M-8 -3 L-8 -14 L-1 -8Z',f)+P('M8 -3 L8 -14 L1 -8Z',f),'hare':E(-4,-14,2.600,9,f)+E(4,-14,2.600,9,f),'round':C(-7,-7,4.500,f)+C(7,-7,4.500,f),'bird':P('M-2 -7 L0 -15 L4 -7Z',f)+P('M7 -2 L15 1 L7 4Z',f),'none':P('M-5 -6 L-7 -13 L0 -9 L3 -15 L5 -7Z',f)}[ears]
    return f'<g transform="translate({x} {y}) scale({s})">'+e+C(0,0,8.500,f)+P('M-14 24 C-14 11 -8 8 0 8 C8 8 14 11 14 24Z',f)+'</g>'
lis('crowd',BLUE,[P('M14 0 L4 63 H28Z',BULB,'opacity=".3"'),P('M50 0 L36 63 H60Z',BULB,'opacity=".3"'),
  head(13,33,.8,HAZE,'round'),head(32,27,.8,HAZE,'hare'),head(51,33,.8,HAZE,'bird'),
  head(20,47,1.150,CLAY,'cat'),head(45,47,1.150,TEAL,'round'),
  *[C(x,y,1.400,INK) for x,y in((16.5,46),(23.5,46),(41.5,46),(48.5,46),(10.5,33),(16,33),(29.5,27),(35,27),(48,33),(53,33))],
  S('M17.500 50.500 Q20 53 22.500 50.500 M42.500 50.500 Q45 53 47.500 50.500',INK,1.600)])
lis('someone',BLUE,[P('M32 -4 L10 58 H54Z',BULB,'opacity=".45"'),E(32,57,22,5,GLOW),
  S('M25 45 V58 M39 45 V58 M25 52 H39',INK,3),R(21,42,22,4,INK,2),
  P('M24 43 C22 31 26 27 32 27 C38 27 42 31 40 43Z',RED),P('M32 27 C38 27 42 31 40 43 H32Z','#A23A33'),
  E(28.500,9,2.600,8,PAPER),E(35.500,9,2.600,8,'#BFB196'),C(32,20,7.500,PAPER),P('M32 12.500 A7.500 7.500 0 0 1 32 27.500Z','#BFB196'),C(29.500,19.500,1.200,INK),C(34.500,19.500,1.200,INK)])
# The cat alone with his headphones on, from behind: not another face.
lis('me',BLUE,[C(32,31,24,VIO),P('M8 64 C8 50 19 46 32 46 C45 46 56 50 56 64Z','#4A6E96'),P('M32 46 C45 46 56 50 56 64 H32Z','#3A5878'),
  P('M17 36 L16 11 L27 20 H32 V50 C24 50 17 45 17 36Z',CAT),P('M47 36 L48 11 L37 20 H32 V50 C40 50 47 45 47 36Z',CAT2),
  S('M32 21 V30 M27.500 21.500 V27 M36.500 21.500 V27 M20 38 H25 M44 38 H39 M22 43 H26 M42 43 H38',BRICK,2.200),P('M20 47 Q32 57 44 47 L42 45 Q32 51 22 45Z',BLUE),
  S('M14 34 C12 9 52 9 50 34',INK,3.500),R(9,29,9,15,RED,4),R(46,29,9,15,'#A23A33',4)])
for n in os.listdir(OUT):
    t=open(OUT+n).read(); t=re.sub(r'(\.\d*?[1-9])0+(?=\D)',r'\1',t); open(OUT+n,'w').write(t)
