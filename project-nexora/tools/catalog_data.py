# Catalogue content for the NEXORA demo data. Brand names are fictional.
from product_art import BLUE, ORANGE, WHITE, GRAY

ADMIN_HASH = "$2b$12$2FK44U7tpBEQXGufM5sosO0Z9ua2A2obCyNBJylXirsc4COLf7g4K"      # Admin#12345   (dev only)
CUSTOMER_HASH = "$2b$12$gGQop8wPm.kjLnnTNKIG4emVDR1Y2oOXYjkTy2NwWsT7AeC6t3/zy"   # Customer#12345 (dev only)

CATEGORIES = [
    ("Gaming Peripherals", "gaming-peripherals", "Mice, controllers and surfaces tuned for competitive play."),
    ("Mechanical Keyboards", "mechanical-keyboards", "Hot-swappable boards, premium switches and keycaps."),
    ("Headphones", "headphones", "Noise cancelling, studio and gaming audio."),
    ("Monitors", "monitors", "High refresh rate, colour accurate and ultrawide displays."),
    ("Computer Accessories", "computer-accessories", "Hubs, storage, cables, chargers and webcams."),
    ("Smart Devices", "smart-devices", "Lighting, plugs and sensors for a connected desk and home."),
    ("Workspace Equipment", "workspace-equipment", "Chairs, desks, arms and stands for long working days."),
    ("Networking", "networking", "Routers, mesh systems and switches for fast, stable connections."),
]

SUPPLIERS = [
    ("TechSource Global", "Mariam Sedky", "orders@techsource-global.example", "+20 3 555 0101", "12 Corniche Rd, Alexandria, Egypt", 10),
    ("Pixel Display Co.", "Hannah Lee", "sales@pixeldisplay.example", "+82 2 555 0144", "88 Teheran-ro, Seoul, South Korea", 21),
    ("SoundWave Audio", "Marco Bianchi", "b2b@soundwave-audio.example", "+39 02 555 0188", "Via Torino 41, Milan, Italy", 14),
    ("NetCore Distribution", "Daniel Okafor", "supply@netcore-dist.example", "+44 20 5550 0123", "5 Canada Sq, London, United Kingdom", 12),
    ("ErgoWorks Furniture", "Ingrid Larsen", "wholesale@ergoworks.example", "+45 33 55 01 77", "Havnegade 20, Copenhagen, Denmark", 28),
    ("SmartHome Supply", "Priya Nair", "hello@smarthomesupply.example", "+971 4 555 0166", "Dubai Silicon Oasis, Dubai, UAE", 9),
]

# sku, name, category index, price, cost, art, accent, target_stock, reorder_threshold, reorder_qty, featured, supplier idx, description, specs
P = []
def add(*a): P.append(a)

add("NX-MS-001", "Vector Pro Wireless Mouse", 0, 89.99, 52.00, "mouse", BLUE, 42, 8, 30, True, 0,
    "A 58 g wireless mouse with a 26,000 DPI optical sensor, optical switches rated for 90 million clicks and 70 hours of battery life.",
    {"Sensor": "26,000 DPI optical", "Weight": "58 g", "Battery": "70 hours", "Connectivity": "2.4 GHz + Bluetooth"})
add("NX-MS-002", "Apex Ultralight Mouse", 0, 69.99, 38.00, "mouse", ORANGE, 35, 8, 30, False, 0,
    "Honeycomb-free shell, 49 g and PTFE feet. Built for fast flicks with a 20,000 DPI sensor and a 1000 Hz polling rate.",
    {"Sensor": "20,000 DPI optical", "Weight": "49 g", "Polling": "1000 Hz", "Cable": "Braided USB-C"})
add("NX-MP-003", "Nova Control Mousepad XL", 0, 29.99, 11.50, "mousepad", BLUE, 60, 10, 40, False, 0,
    "900 x 400 mm micro-weave cloth surface with stitched edges and a non-slip rubber base.",
    {"Size": "900 x 400 mm", "Thickness": "4 mm", "Surface": "Micro-weave cloth", "Base": "Natural rubber"})
add("NX-GP-004", "Pulse Wireless Gamepad", 0, 59.99, 33.00, "gamepad", ORANGE, 28, 6, 20, False, 0,
    "Hall-effect sticks, adaptive triggers and 40 hours of battery. Works with PC, Android and iOS.",
    {"Sticks": "Hall-effect", "Battery": "40 hours", "Connectivity": "Bluetooth 5.2 / USB-C", "Compatibility": "PC, Android, iOS"})

add("NX-KB-005", "Forge 75 Mechanical Keyboard", 1, 129.99, 74.00, "keyboard", ORANGE, 4, 8, 25, True, 0,
    "Gasket-mounted 75% board with a CNC aluminium case, pre-lubed linear switches and tri-mode wireless.",
    {"Layout": "75% (84 keys)", "Switches": "Hot-swappable linear", "Case": "CNC aluminium", "Connectivity": "USB-C, Bluetooth, 2.4 GHz"})
add("NX-KB-006", "Atlas TKL Hot-Swap Keyboard", 1, 109.99, 62.00, "keyboard_tkl", BLUE, 31, 8, 25, False, 0,
    "Tenkeyless layout with south-facing RGB, PBT double-shot keycaps and a detachable USB-C cable.",
    {"Layout": "TKL (87 keys)", "Switches": "Hot-swappable tactile", "Keycaps": "PBT double-shot", "Lighting": "Per-key RGB"})
add("NX-KB-007", "Lumen 60% Wireless Keyboard", 1, 99.99, 55.00, "keyboard_60", BLUE, 26, 6, 20, True, 0,
    "A compact 60% board that fits any bag. Three device slots, 200 hours of backlight-off battery and a programmable layer system.",
    {"Layout": "60% (61 keys)", "Battery": "4000 mAh", "Devices": "3 Bluetooth + 2.4 GHz", "Firmware": "Open-source remapping"})
add("NX-KC-008", "Obsidian PBT Keycap Set", 1, 39.99, 15.00, "keycaps", ORANGE, 52, 10, 40, False, 0,
    "137-key Cherry-profile PBT set with dye-sublimated legends. Fits most MX-style layouts.",
    {"Keys": "137", "Profile": "Cherry", "Material": "PBT", "Legends": "Dye-sublimated"})

add("NX-HP-009", "Aether ANC Wireless Headphones", 2, 249.99, 142.00, "headphones", BLUE, 3, 6, 20, True, 2,
    "Adaptive noise cancelling, 40 mm dynamic drivers and 45 hours of playback. Multipoint Bluetooth with lossless USB-C audio.",
    {"Driver": "40 mm dynamic", "Battery": "45 hours (ANC on)", "Noise cancelling": "Adaptive hybrid", "Codecs": "LDAC, AAC, SBC"})
add("NX-HP-010", "Pulse 7.1 Gaming Headset", 2, 119.99, 66.00, "headphones", ORANGE, 24, 6, 20, False, 2,
    "Virtual 7.1 surround, detachable broadcast-grade microphone and memory-foam cushions for long sessions.",
    {"Driver": "50 mm", "Microphone": "Detachable cardioid", "Surround": "Virtual 7.1", "Connectivity": "USB, 3.5 mm"})
add("NX-HP-011", "Drift True Wireless Earbuds", 2, 79.99, 41.00, "earbuds", BLUE, 38, 8, 30, False, 2,
    "In-ear ANC earbuds with 8 hours per charge, 32 hours with the case and IPX5 sweat resistance.",
    {"Battery": "8 h + 24 h case", "Rating": "IPX5", "Noise cancelling": "Active", "Charging": "USB-C / wireless"})
add("NX-HP-012", "Studio Reference Headphones", 2, 149.99, 82.00, "headphones", WHITE, 17, 5, 15, False, 2,
    "Closed-back studio monitors with a flat response, detachable cables and replaceable pads.",
    {"Driver": "45 mm", "Impedance": "38 ohm", "Response": "10 Hz – 40 kHz", "Cable": "3 m coiled + 1.2 m straight"})

add("NX-MN-013", "Horizon 27\" QHD 165 Hz Monitor", 3, 329.99, 205.00, "monitor", BLUE, 14, 4, 12, True, 1,
    "27-inch fast-IPS panel at 2560 x 1440 with 165 Hz refresh, 1 ms response and 95% DCI-P3 coverage.",
    {"Panel": "27\" Fast IPS", "Resolution": "2560 x 1440", "Refresh": "165 Hz", "Colour": "95% DCI-P3"})
add("NX-MN-014", "Vista 32\" 4K Monitor", 3, 499.99, 318.00, "monitor", BLUE, 2, 5, 10, False, 1,
    "Colour-accurate 4K IPS display with USB-C 90 W power delivery and a built-in KVM switch.",
    {"Panel": "32\" IPS", "Resolution": "3840 x 2160", "USB-C": "90 W PD", "Extras": "KVM switch"})
add("NX-MN-015", "Edge 24\" FHD 144 Hz Monitor", 3, 169.99, 102.00, "monitor_small", ORANGE, 33, 6, 15, False, 1,
    "An affordable esports panel: 24 inches, 144 Hz, adaptive sync and a height-adjustable stand.",
    {"Panel": "24\" IPS", "Resolution": "1920 x 1080", "Refresh": "144 Hz", "Stand": "Height + tilt"})
add("NX-MN-016", "Ultra 34\" Ultrawide Curved Monitor", 3, 599.99, 392.00, "monitor_wide", ORANGE, 9, 4, 8, True, 1,
    "A 1500R curved ultrawide with 3440 x 1440 resolution and 144 Hz for immersive work and play.",
    {"Panel": "34\" VA curved", "Resolution": "3440 x 1440", "Refresh": "144 Hz", "Curvature": "1500R"})

add("NX-AC-017", "Dock 8-in-1 USB-C Hub", 4, 49.99, 24.00, "hub", BLUE, 55, 10, 40, False, 0,
    "HDMI 4K60, SD and microSD, gigabit Ethernet, two USB-A and 100 W USB-C pass-through in an aluminium shell.",
    {"Ports": "8", "Video": "HDMI 4K @ 60 Hz", "Power": "100 W pass-through", "Ethernet": "1 Gbps"})
add("NX-AC-018", "Lens 4K Webcam", 4, 89.99, 48.00, "webcam", ORANGE, 29, 6, 20, False, 0,
    "4K sensor with autofocus, dual noise-reducing microphones and a physical privacy shutter.",
    {"Sensor": "8 MP", "Video": "4K / 30 fps, 1080p / 60 fps", "Audio": "Dual mic", "Privacy": "Physical shutter"})
add("NX-AC-019", "Vault Portable SSD 1 TB", 4, 119.99, 68.00, "ssd", BLUE, 40, 8, 25, True, 0,
    "Shock-resistant USB 3.2 Gen 2 storage with read speeds up to 1,050 MB/s and hardware encryption.",
    {"Capacity": "1 TB", "Read": "1,050 MB/s", "Interface": "USB 3.2 Gen 2", "Security": "AES-256"})
add("NX-AC-020", "Braid USB-C Cable 2 m", 4, 14.99, 4.50, "cable", ORANGE, 120, 20, 100, False, 0,
    "Double-braided USB-C to USB-C cable supporting 240 W charging and 40 Gbps data.",
    {"Length": "2 m", "Power": "240 W", "Data": "40 Gbps", "Build": "Double-braided nylon"})
add("NX-AC-021", "Surge 65W GaN Charger", 4, 39.99, 17.00, "charger", BLUE, 47, 10, 40, False, 0,
    "Palm-sized GaN charger with two USB-C ports and one USB-A that can power a laptop and a phone together.",
    {"Output": "65 W total", "Ports": "2x USB-C, 1x USB-A", "Tech": "GaN III", "Protection": "Over-temperature, short-circuit"})

add("NX-SD-022", "Halo Smart Desk Lamp", 5, 59.99, 29.00, "lamp", ORANGE, 23, 6, 20, True, 5,
    "Adjustable-colour-temperature LED lamp with ambient light sensing and app or voice control.",
    {"Colour temp": "2700–6500 K", "Brightness": "1000 lm", "Control": "App, Matter, voice", "Power": "12 W"})
add("NX-SD-023", "Link Smart Plug 4-Pack", 5, 34.99, 15.00, "plug", BLUE, 64, 12, 50, False, 5,
    "Four Matter-compatible Wi-Fi plugs with energy monitoring and scheduling.",
    {"Pack": "4 plugs", "Load": "16 A", "Standard": "Matter, Wi-Fi 2.4 GHz", "Monitoring": "Real-time energy"})
add("NX-SD-024", "Breeze Air Quality Monitor", 5, 69.99, 36.00, "sensor", BLUE, 19, 5, 15, False, 5,
    "Tracks CO2, PM2.5, VOC, temperature and humidity with a clear display and app history.",
    {"Sensors": "CO2, PM2.5, VOC, T/RH", "Display": "Colour LCD", "Power": "USB-C + 1.5 h battery", "Connectivity": "Wi-Fi, Bluetooth"})
add("NX-SD-025", "Strand Smart LED Strip 5 m", 5, 44.99, 19.00, "ledstrip", ORANGE, 0, 10, 40, False, 5,
    "5 metres of individually addressable RGBIC LEDs with music sync and a cuttable design.",
    {"Length": "5 m", "LEDs": "RGBIC", "Control": "App, voice, Matter", "Features": "Music sync, scenes"})

add("NX-WS-026", "Ergo One Mesh Office Chair", 6, 379.99, 214.00, "chair", ORANGE, 11, 4, 10, True, 4,
    "Breathable mesh back with adjustable lumbar, 4D armrests, synchro-tilt and a 150 kg load rating.",
    {"Back": "Breathable mesh", "Armrests": "4D adjustable", "Load": "150 kg", "Warranty": "5 years"})
add("NX-WS-027", "Rise Electric Standing Desk Frame", 6, 449.99, 262.00, "desk", BLUE, 8, 4, 10, False, 4,
    "Dual-motor sit-stand frame with four memory presets and a 120 kg capacity. Tabletop not included.",
    {"Motors": "Dual", "Height": "62–128 cm", "Capacity": "120 kg", "Presets": "4"})
add("NX-WS-028", "Span Dual Monitor Arm", 6, 99.99, 48.00, "montiorarm", BLUE, 21, 5, 15, False, 4,
    "Gas-spring dual arm for screens up to 32 inches with cable channels and a clamp or grommet mount.",
    {"Supports": "2 x 32\" / 9 kg each", "Mount": "Clamp / grommet", "VESA": "75 / 100", "Finish": "Aluminium"})
add("NX-WS-029", "Lift Aluminium Laptop Stand", 6, 49.99, 21.00, "laptopstand", ORANGE, 36, 8, 30, False, 4,
    "Foldable six-angle aluminium stand for laptops from 10 to 17 inches.",
    {"Fits": "10–17\" laptops", "Angles": "6", "Material": "Aluminium alloy", "Weight": "0.5 kg"})
add("NX-WS-030", "Tidy Cable Management Kit", 6, 19.99, 6.50, "cablekit", BLUE, 70, 12, 50, False, 4,
    "Under-desk tray, cable sleeves, clips and ties to hide the mess.",
    {"Contents": "Tray, sleeves, clips, ties", "Mount": "Screw-free adhesive", "Colour": "Matte black"})

add("NX-NT-031", "Stream Wi-Fi 6E Router", 7, 179.99, 104.00, "router", BLUE, 22, 6, 20, True, 3,
    "Tri-band Wi-Fi 6E with a 2.5 Gbps WAN port, WPA3 and automatic firmware updates.",
    {"Standard": "Wi-Fi 6E tri-band", "Speed": "AXE5400", "WAN": "2.5 Gbps", "Security": "WPA3"})
add("NX-NT-032", "Mesh Home System 3-Pack", 7, 299.99, 178.00, "mesh", ORANGE, 5, 6, 15, False, 3,
    "Whole-home mesh covering up to 650 m2 with a dedicated wireless backhaul and easy app setup.",
    {"Coverage": "650 m2", "Nodes": "3", "Backhaul": "Dedicated 5 GHz", "Ports": "2 x 2.5 GbE per node"})
add("NX-NT-033", "Gig 8-Port 2.5G Switch", 7, 79.99, 42.00, "switch", ORANGE, 27, 6, 20, False, 3,
    "Unmanaged 8-port 2.5 Gigabit switch in a fanless metal case.",
    {"Ports": "8 x 2.5 GbE", "Fan": "Fanless", "Management": "Plug and play", "Case": "Metal"})
add("NX-NT-034", "Link Wi-Fi 6 USB Adapter", 7, 29.99, 12.00, "dongle", BLUE, 44, 8, 30, False, 3,
    "AX1800 USB 3.0 adapter that adds Wi-Fi 6 and Bluetooth 5.3 to any desktop.",
    {"Speed": "AX1800", "Interface": "USB 3.0", "Bluetooth": "5.3", "OS": "Windows 10/11, Linux"})

PRODUCTS = P
assert len({p[0] for p in PRODUCTS}) == len(PRODUCTS)
