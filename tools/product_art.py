"""Generates stylised SVG product illustrations in the NEXORA palette (no external assets needed)."""
NAVY, CHAR, BLUE, ORANGE, WHITE, GRAY = "#0B1120", "#151B2B", "#4D8DFF", "#FF8A3D", "#F5F7FA", "#94A3B8"

def _wrap(body, label, accent):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" role="img" aria-label="{label}">
<rect width="800" height="600" fill="{CHAR}"/>
<ellipse cx="400" cy="500" rx="260" ry="28" fill="{NAVY}" opacity=".75"/>
<circle cx="400" cy="290" r="210" fill="{accent}" opacity=".07"/>
{body}
</svg>'''

def keyboard(a, rows=5, cols=14, compact=False):
    w = 560 if not compact else 440
    x0 = 400 - w/2
    out = f'<rect x="{x0-18}" y="190" width="{w+36}" height="{rows*46+30}" rx="22" fill="{NAVY}" stroke="{GRAY}" stroke-opacity=".35" stroke-width="3"/>'
    kw = w/cols
    for r in range(rows):
        for c in range(cols):
            hot = (r == 0 and c == 0) or (r == rows-1 and c in (cols-1,))
            col = a if hot else (WHITE if (r+c) % 7 else GRAY)
            out += f'<rect x="{x0+c*kw+3:.1f}" y="{205+r*46}" width="{kw-6:.1f}" height="38" rx="7" fill="{col}" opacity="{1 if hot else .88}"/>'
    return out

def mouse(a):
    return f'''<path d="M400 150c-70 0-110 55-110 130v70c0 80 50 130 110 130s110-50 110-130v-70c0-75-40-130-110-130z" fill="{WHITE}"/>
<path d="M400 150v130M290 280h220" stroke="{NAVY}" stroke-width="5" fill="none"/>
<rect x="385" y="190" width="30" height="58" rx="15" fill="{a}"/>
<path d="M300 400c30 40 70 60 100 60s70-20 100-60" stroke="{a}" stroke-width="5" fill="none" opacity=".9"/>'''

def mousepad(a):
    return f'''<rect x="120" y="200" width="560" height="250" rx="34" fill="{NAVY}" stroke="{a}" stroke-width="5" stroke-dasharray="14 10"/>
<rect x="140" y="220" width="520" height="210" rx="24" fill="{CHAR}"/>
<path d="M170 400l90-70 70 40 90-90 80 60 80-70" stroke="{a}" stroke-width="5" fill="none"/>
<rect x="520" y="290" width="62" height="92" rx="30" fill="{WHITE}"/>'''

def gamepad(a):
    return f'''<path d="M250 230h300c60 0 100 60 110 140 6 60-36 90-76 60l-70-60H286l-70 60c-40 30-82 0-76-60 10-80 50-140 110-140z" fill="{WHITE}"/>
<circle cx="290" cy="290" r="38" fill="{NAVY}"/><circle cx="290" cy="290" r="18" fill="{a}"/>
<circle cx="470" cy="340" r="32" fill="{NAVY}"/><circle cx="470" cy="340" r="14" fill="{GRAY}"/>
<g fill="{a}"><circle cx="540" cy="270" r="14"/><circle cx="580" cy="300" r="14" fill="{BLUE}"/><circle cx="500" cy="300" r="14" fill="{GRAY}"/><circle cx="540" cy="330" r="14" fill="{ORANGE}"/></g>
<path d="M340 330h60M370 300v60" stroke="{NAVY}" stroke-width="12" stroke-linecap="round"/>'''

def headphones(a):
    return f'''<path d="M230 330V300c0-100 80-170 170-170s170 70 170 170v30" stroke="{WHITE}" stroke-width="22" fill="none" stroke-linecap="round"/>
<rect x="190" y="300" width="100" height="170" rx="46" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/>
<rect x="510" y="300" width="100" height="170" rx="46" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/>
<circle cx="240" cy="385" r="26" fill="{a}"/><circle cx="560" cy="385" r="26" fill="{a}"/>'''

def earbuds(a):
    return f'''<rect x="270" y="300" width="260" height="170" rx="60" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/>
<path d="M270 360h260" stroke="{GRAY}" stroke-width="3"/><circle cx="400" cy="335" r="9" fill="{a}"/>
<g fill="{WHITE}"><ellipse cx="330" cy="220" rx="34" ry="44"/><rect x="316" y="240" width="22" height="70" rx="11"/>
<ellipse cx="470" cy="220" rx="34" ry="44"/><rect x="462" y="240" width="22" height="70" rx="11"/></g>
<circle cx="330" cy="216" r="12" fill="{a}"/><circle cx="470" cy="216" r="12" fill="{a}"/>'''

def monitor(a, w=480, h=290):
    x = 400 - w/2
    return f'''<rect x="{x-14}" y="{250-h/2-14:.0f}" width="{w+28}" height="{h+28}" rx="18" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/>
<rect x="{x}" y="{250-h/2:.0f}" width="{w}" height="{h}" rx="8" fill="{CHAR}"/>
<rect x="{x+28}" y="{250-h/2+28:.0f}" width="{w*0.38:.0f}" height="16" rx="8" fill="{a}"/>
<g fill="{BLUE}" opacity=".85"><rect x="{x+28}" y="{250+h/2-110:.0f}" width="34" height="80"/><rect x="{x+76}" y="{250+h/2-140:.0f}" width="34" height="110"/><rect x="{x+124}" y="{250+h/2-90:.0f}" width="34" height="60"/><rect x="{x+172}" y="{250+h/2-125:.0f}" width="34" height="95" fill="{a}"/></g>
<path d="M{x+w*0.55:.0f} {250+h/2-60:.0f}l60-50 50 30 60-70 60 50" stroke="{WHITE}" stroke-width="5" fill="none"/>
<rect x="385" y="{250+h/2+14:.0f}" width="30" height="{max(30, 440-(250+h/2+14)):.0f}" fill="{GRAY}"/><rect x="320" y="{max(250+h/2+40, 430):.0f}" width="160" height="14" rx="7" fill="{WHITE}"/>'''

def hub(a):
    ports = "".join(f'<rect x="{240+i*56}" y="330" width="40" height="22" rx="4" fill="{a if i in (0,7) else GRAY}"/>' for i in range(8))
    return f'''<rect x="200" y="290" width="400" height="110" rx="26" fill="{WHITE}"/>{ports}
<rect x="240" y="362" width="320" height="10" rx="5" fill="{NAVY}" opacity=".35"/>
<path d="M600 345c60 0 90-20 90-70s30-80 60-80" stroke="{a}" stroke-width="10" fill="none" stroke-linecap="round"/>'''

def webcam(a):
    return f'''<rect x="330" y="150" width="140" height="150" rx="40" fill="{WHITE}"/>
<circle cx="400" cy="215" r="48" fill="{NAVY}"/><circle cx="400" cy="215" r="28" fill="{CHAR}" stroke="{a}" stroke-width="6"/><circle cx="400" cy="215" r="9" fill="{BLUE}"/>
<circle cx="446" cy="172" r="6" fill="{a}"/>
<rect x="385" y="300" width="30" height="60" fill="{GRAY}"/><rect x="300" y="355" width="200" height="30" rx="15" fill="{NAVY}" stroke="{GRAY}" stroke-width="3"/>'''

def ssd(a):
    return f'''<rect x="250" y="200" width="300" height="220" rx="34" fill="{WHITE}" transform="rotate(-8 400 310)"/>
<rect x="290" y="245" width="130" height="14" rx="7" fill="{NAVY}" transform="rotate(-8 400 310)"/>
<rect x="290" y="275" width="80" height="10" rx="5" fill="{GRAY}" transform="rotate(-8 400 310)"/>
<rect x="470" y="372" width="54" height="22" rx="5" fill="{a}" transform="rotate(-8 400 310)"/>'''

def cable(a):
    return f'''<path d="M180 400c140-220 300 100 440-120" stroke="{WHITE}" stroke-width="16" fill="none" stroke-linecap="round"/>
<path d="M180 400c140-220 300 100 440-120" stroke="{a}" stroke-width="4" fill="none" stroke-dasharray="3 24" stroke-linecap="round"/>
<rect x="130" y="385" width="70" height="40" rx="8" fill="{GRAY}" transform="rotate(-30 165 405)"/><rect x="600" y="245" width="70" height="40" rx="8" fill="{GRAY}" transform="rotate(-18 635 265)"/>'''

def charger(a):
    return f'''<rect x="300" y="210" width="200" height="200" rx="38" fill="{WHITE}"/>
<rect x="355" y="170" width="16" height="48" rx="3" fill="{GRAY}"/><rect x="429" y="170" width="16" height="48" rx="3" fill="{GRAY}"/>
<rect x="340" y="340" width="120" height="34" rx="17" fill="{NAVY}"/><rect x="352" y="349" width="96" height="16" rx="8" fill="{a}"/>
<circle cx="400" cy="275" r="22" fill="none" stroke="{NAVY}" stroke-width="6"/>'''

def lamp(a):
    return f'''<ellipse cx="330" cy="440" rx="110" ry="22" fill="{WHITE}"/><path d="M330 430L380 250 520 190" stroke="{WHITE}" stroke-width="16" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M470 170l110 40-50 90z" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/><path d="M505 285l50-80" stroke="{a}" stroke-width="8"/>
<path d="M515 310l30 90M545 305l50 80M485 318l-10 90" stroke="{a}" stroke-width="5" opacity=".5"/>
<circle cx="330" cy="430" r="14" fill="{a}"/>'''

def plug(a):
    return f'''<rect x="260" y="200" width="150" height="200" rx="30" fill="{WHITE}"/><circle cx="335" cy="250" r="9" fill="{NAVY}"/><circle cx="305" cy="300" r="8" fill="{NAVY}"/><circle cx="365" cy="300" r="8" fill="{NAVY}"/>
<circle cx="335" cy="360" r="12" fill="{a}"/>
<rect x="440" y="250" width="110" height="150" rx="26" fill="{WHITE}" opacity=".85"/><circle cx="495" cy="375" r="9" fill="{a}"/>'''

def sensor(a):
    return f'''<rect x="300" y="170" width="200" height="270" rx="60" fill="{WHITE}"/>
<circle cx="400" cy="270" r="62" fill="{NAVY}"/><circle cx="400" cy="270" r="62" fill="none" stroke="{a}" stroke-width="8" stroke-dasharray="120 60"/>
<text x="400" y="282" font-family="Arial, sans-serif" font-size="34" font-weight="700" fill="{WHITE}" text-anchor="middle">42</text>
<g stroke="{GRAY}" stroke-width="5" stroke-linecap="round"><path d="M340 372h120M340 392h120M340 412h120"/></g>'''

def ledstrip(a):
    dots = "".join(f'<circle cx="{150+i*38}" cy="{300+ (i%2)*0 + 70*__import__("math").sin(i/2.2):.0f}" r="9" fill="{[a,BLUE,WHITE,ORANGE][i%4]}"/>' for i in range(17))
    return f'''<path d="M150 300 C 260 220, 330 380, 400 300 S 540 220, 650 300" stroke="{NAVY}" stroke-width="26" fill="none" stroke-linecap="round"/>{dots}
<rect x="610" y="380" width="80" height="48" rx="12" fill="{WHITE}"/><circle cx="650" cy="404" r="9" fill="{a}"/>'''

def chair(a):
    return f'''<rect x="310" y="120" width="180" height="210" rx="50" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/><rect x="335" y="150" width="130" height="150" rx="34" fill="{a}" opacity=".9"/>
<rect x="290" y="345" width="220" height="56" rx="26" fill="{WHITE}"/><path d="M300 360h-50v-60h40M500 360h50v-60h-40" stroke="{GRAY}" stroke-width="12" fill="none" stroke-linecap="round"/>
<rect x="388" y="400" width="24" height="60" fill="{GRAY}"/><path d="M290 480h220M330 470l-50 24M470 470l50 24" stroke="{WHITE}" stroke-width="12" stroke-linecap="round"/>
<g fill="{NAVY}"><circle cx="270" cy="500" r="14"/><circle cx="400" cy="500" r="14"/><circle cx="530" cy="500" r="14"/></g>'''

def desk(a):
    return f'''<rect x="150" y="230" width="500" height="34" rx="10" fill="{WHITE}"/><rect x="190" y="264" width="26" height="210" fill="{GRAY}"/><rect x="584" y="264" width="26" height="210" fill="{GRAY}"/>
<rect x="160" y="466" width="100" height="16" rx="8" fill="{GRAY}"/><rect x="540" y="466" width="100" height="16" rx="8" fill="{GRAY}"/>
<rect x="340" y="272" width="120" height="44" rx="10" fill="{NAVY}" stroke="{a}" stroke-width="4"/><circle cx="380" cy="294" r="8" fill="{a}"/><circle cx="420" cy="294" r="8" fill="{GRAY}"/>
<path d="M190 330h420" stroke="{GRAY}" stroke-width="10"/>'''

def montiorarm(a):
    return f'''<rect x="170" y="150" width="30" height="330" rx="10" fill="{GRAY}"/><path d="M185 200h200l70 40" stroke="{WHITE}" stroke-width="22" fill="none" stroke-linejoin="round" stroke-linecap="round"/>
<path d="M185 300h160l60 36" stroke="{WHITE}" stroke-width="22" fill="none" stroke-linejoin="round" stroke-linecap="round"/>
<rect x="450" y="190" width="170" height="110" rx="10" fill="{NAVY}" stroke="{a}" stroke-width="5"/><rect x="430" y="300" width="170" height="110" rx="10" fill="{NAVY}" stroke="{GRAY}" stroke-width="5"/>
<circle cx="385" cy="200" r="12" fill="{a}"/><circle cx="345" cy="300" r="12" fill="{a}"/>'''

def laptopstand(a):
    return f'''<path d="M220 440L400 330l180 110" stroke="{WHITE}" stroke-width="20" fill="none" stroke-linejoin="round" stroke-linecap="round"/><path d="M400 330v110" stroke="{GRAY}" stroke-width="14"/>
<path d="M260 310l300-70 20 80-300 70z" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/><path d="M285 305l230-52 10 38-230 52z" fill="{CHAR}"/><circle cx="520" cy="272" r="7" fill="{a}"/>
<path d="M200 460h400" stroke="{a}" stroke-width="6" stroke-linecap="round"/>'''

def cablekit(a):
    return f'''<circle cx="400" cy="300" r="120" fill="none" stroke="{WHITE}" stroke-width="22"/><circle cx="400" cy="300" r="70" fill="none" stroke="{GRAY}" stroke-width="18"/>
<circle cx="400" cy="300" r="26" fill="{a}"/><path d="M510 340c50 30 90 60 130 40" stroke="{WHITE}" stroke-width="16" fill="none" stroke-linecap="round"/>
<g fill="{NAVY}" stroke="{a}" stroke-width="4"><rect x="170" y="400" width="70" height="30" rx="15"/><rect x="250" y="425" width="70" height="30" rx="15"/></g>'''

def router(a):
    return f'''<g stroke="{WHITE}" stroke-width="16" stroke-linecap="round"><path d="M300 290L250 130"/><path d="M500 290l50-160"/><path d="M400 290V110"/></g>
<rect x="210" y="285" width="380" height="120" rx="30" fill="{NAVY}" stroke="{GRAY}" stroke-width="4"/>
<g fill="{a}"><circle cx="270" cy="345" r="10"/><circle cx="310" cy="345" r="10" fill="{BLUE}"/><circle cx="350" cy="345" r="10" fill="{GRAY}"/></g>
<g fill="{GRAY}"><rect x="440" y="330" width="26" height="30" rx="4"/><rect x="476" y="330" width="26" height="30" rx="4"/><rect x="512" y="330" width="26" height="30" rx="4"/></g>'''

def mesh(a):
    pod = lambda x, y, s=1: f'<g transform="translate({x} {y}) scale({s})"><rect x="-60" y="-110" width="120" height="220" rx="56" fill="{WHITE}"/><circle cx="0" cy="-50" r="10" fill="{a}"/><rect x="-24" y="60" width="48" height="8" rx="4" fill="{GRAY}"/></g>'
    return pod(260, 320, .9) + pod(400, 290, 1.1) + pod(540, 320, .9)

def switch(a):
    ports = "".join(f'<rect x="{225+i*58}" y="320" width="42" height="34" rx="5" fill="{NAVY}" stroke="{a if i<3 else GRAY}" stroke-width="3"/>' for i in range(8))
    return f'''<rect x="180" y="270" width="440" height="140" rx="22" fill="{WHITE}"/>{ports}<circle cx="215" cy="296" r="6" fill="{a}"/><rect x="250" y="292" width="100" height="8" rx="4" fill="{GRAY}"/>
<path d="M300 354v60M520 354v60" stroke="{a}" stroke-width="8"/>'''

def dongle(a):
    return f'''<rect x="230" y="270" width="140" height="100" rx="16" fill="{WHITE}"/><rect x="370" y="290" width="150" height="60" rx="6" fill="{GRAY}"/><rect x="520" y="302" width="40" height="36" rx="4" fill="{NAVY}"/>
<g stroke="{a}" stroke-width="7" fill="none" stroke-linecap="round"><path d="M270 240c30-30 60-30 90 0"/><path d="M250 215c50-50 100-50 150 0"/></g><circle cx="300" cy="320" r="8" fill="{a}"/>'''

def keycaps(a):
    out = ""
    for i in range(3):
        for j in range(4):
            x, y = 230 + j*100, 200 + i*84
            col = a if (i+j) % 5 == 0 else (WHITE if (i+j) % 2 else GRAY)
            out += f'<rect x="{x}" y="{y}" width="82" height="70" rx="12" fill="{col}"/><rect x="{x+10}" y="{y+8}" width="62" height="40" rx="9" fill="{NAVY}" opacity=".12"/>'
    return out

ART = {
    "keyboard": lambda a: keyboard(a), "keyboard_tkl": lambda a: keyboard(a, 5, 15), "keyboard_60": lambda a: keyboard(a, 5, 12, True),
    "keycaps": keycaps, "mouse": mouse, "mousepad": mousepad, "gamepad": gamepad, "headphones": headphones, "earbuds": earbuds,
    "monitor": lambda a: monitor(a), "monitor_wide": lambda a: monitor(a, 580, 250), "monitor_small": lambda a: monitor(a, 400, 250),
    "hub": hub, "webcam": webcam, "ssd": ssd, "cable": cable, "charger": charger, "lamp": lamp, "plug": plug, "sensor": sensor,
    "ledstrip": ledstrip, "chair": chair, "desk": desk, "montiorarm": montiorarm, "laptopstand": laptopstand, "cablekit": cablekit,
    "router": router, "mesh": mesh, "switch": switch, "dongle": dongle,
}

def render(kind, accent, label, variant=0):
    body = ART[kind](accent)
    return _wrap(body, label, accent)
