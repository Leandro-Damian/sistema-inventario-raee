from __future__ import annotations

# ---------------------------------------------------------------------------
# Catálogos cerrados y factores base del sistema
# ---------------------------------------------------------------------------

ESTADOS = [
    "En recepción",
    "En revisión",
    "Recuperado",
    "Para donar",
    "Donado",
    "Reciclado",
    "Desguazado",
]

ESTADOS_STOCK_ACTIVO = [
    "En recepción",
    "En revisión",
    "Recuperado",
    "Para donar",
]

TIPOS_ENTIDAD = [
    "Generador",
    "Receptor de donaciones",
    "Operador / Reciclador",
    "Otro",
]

CATEGORIAS = [
    "Computadoras de escritorio (Gabinete)",
    "Notebooks",
    "Monitores",
    "Impresoras y Escáneres",
    "Periféricos",
    "Cables",
    "Unidades de Almacenamiento",
    "Disqueteras",
    "Unidades ópticas",
    "Memorias RAM",
    "Procesadores (CPU)",
    "Placa madre",
    "Placas verde",
    "Placas marrones",
    "Fuentes y cargadores",
    "Placas de Expansión / Video",
    "Redes / CCTV / Comunicaciones",
    "Celulares",
    "Pequeños electrodomésticos / Climatización / Hogar",
    "Luminarias",
    "Baterías y UPS",
    "Otros RAEE",
]

# Nombres usados por registros históricos. Se normalizan al leer filtros,
# edición, fichas e impacto para no perder trazabilidad.
CATEGORIAS_LEGADO = {
    "Fuentes de Alimentación": "Fuentes y cargadores",
    "Redes y Telecomunicaciones": "Redes / CCTV / Comunicaciones",
    "Electrodomésticos menores": "Pequeños electrodomésticos / Climatización / Hogar",
    "Placas Madre": "Placa madre",
}

TIPOS_CABLE = [
    "RJ45 / Red",
    "RJ11 (Teléfono fijo)",
    "VGA",
    "DVI",
    "HDMI",
    "DisplayPort",
    "USB",
    "USB 2.0",
    "USB 3.0",
    "USB-C",
    "Thunderbolt (USB-C v.3 / v.4)",
    "Jack / Audio",
    "RCA",
    "Impresora / Datos",
    "Paralelo (DB-25 / Centronics)",
    "PS/2",
    "Power C13",
    'IEC C13 / C14',
    'IEC C5 ("Trébol")',
    'IEC C7 ("Ocho" / Alimentación)',
    'IEC C19 / C20',
    "SATA 1",
    "SATA 2",
    "SATA 3",
    "Alimentación SATA",
    "Molex",
    "PCIe",
    "Fibra óptica (LC / SC)",
    "Cables del panel frontal",
    "Otros",
]

# Plantillas sugeridas: el usuario siempre puede agregar, editar o borrar filas.
PLANTILLAS_ATRIBUTOS = {}

# Fichas específicas por categoría. Cada campo se guarda como
# ItemEspecificacion usando su etiqueta visible como clave.
# Los campos con "opciones" se muestran como listas; si el valor guardado no
# coincide con ninguna opción, se precarga "Otro" + el texto personalizado.
FICHAS_DINAMICAS = {
    "Luminarias": [
        {
            "clave": "Tipo",
            "opciones": [
                "Tubo fluorescente",
                "Tubo LED",
                "Lámpara LED",
                "Lámpara incandescente / halógena",
                "Panel LED",
                "Reflector LED",
                "Luminaria de emergencia",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Tecnología",
            "opciones": [
                "LED",
                "Fluorescente",
                "Incandescente",
                "Halógena",
                "Sodio / Mercurio",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Potencia (W)",
            "tipo": "text",
            "placeholder": "Ej.: 18",
        },
        {
            "clave": "Tensión / Conexión",
            "opciones": ["220 V", "110 V", "12 V", "Bajo consumo / Batería", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Protección IP",
            "opciones": ["IP20", "IP44", "IP65", "IP67", "IP68", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Materiales principales",
            "opciones": ["Plástico", "Vidrio", "Metal", "Mixto", "Otro"],
            "permite_otro": True,
        },
    ],
    "Fuentes y cargadores": [
        {
            "clave": "Tipo",
            "opciones": ["ATX", "SFX", "SFX-L", "TFX", "Notebook", "Celular", "Genérica", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Voltaje (V)",
            "tipo": "text",
            "placeholder": "Ej.: 12",
        },
        {
            "clave": "Amperaje (A)",
            "tipo": "text",
            "placeholder": "Ej.: 2.5",
        },
        {
            "clave": "Ficha / Conector",
            "opciones": [
                "24 pines ATX",
                "8 pines PCIe",
                "6 pines PCIe",
                "SATA",
                "Molex",
                "USB-C",
                "Micro USB",
                "Jack / Barrel",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Polaridad",
            "opciones": ["Positivo al centro", "Negativo al centro", "No aplica", "Otro"],
            "permite_otro": True,
        },
    ],
    "Redes / CCTV / Comunicaciones": [
        {
            "clave": "Tipo de equipo",
            "opciones": [
                "Router",
                "Switch",
                "Access Point",
                "Módem",
                "Cámara IP",
                "Cámara analógica",
                "DVR / NVR",
                "Teléfono IP",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Conectividad",
            "opciones": ["Ethernet", "Wi-Fi", "Fibra óptica", "Coaxial", "Telefonía", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Alimentación",
            "opciones": ["220 V AC", "110 V AC", "PoE", "12 V DC", "USB", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Puertos / Canales",
            "tipo": "text",
            "placeholder": "Ej.: 8 puertos, 4 canales",
        },
    ],
    "Pequeños electrodomésticos / Climatización / Hogar": [
        {
            "clave": "Tipo de artefacto",
            "opciones": [
                "Microondas",
                "Pava eléctrica",
                "Tostadora",
                "Licuadora",
                "Plancha",
                "Ventilador",
                "Calefactor",
                "Aire acondicionado",
                "Aspiradora",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Potencia (W)",
            "tipo": "text",
            "placeholder": "Ej.: 1200",
        },
        {
            "clave": "Tensión",
            "opciones": ["220 V", "110 V", "12 V", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Material principal",
            "opciones": ["Plástico", "Metal", "Vidrio", "Mixto", "Otro"],
            "permite_otro": True,
        },
    ],
    "Monitores": [
        {
            "clave": "Tecnología de panel",
            "opciones": ["CRT", "LCD", "LED", "Plasma (PDP)", "QLED", "Mini-LED", "OLED", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Pulgadas / Tamaño",
            "opciones": ['15"', '17"', '19"', '20"', '22"', '24"', '27"', '32"', "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Conectividad / Entradas",
            "opciones": ["VGA", "DVI", "HDMI", "DisplayPort", "VGA + DVI", "VGA + HDMI", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Tipo de alimentación",
            "opciones": [
                "Cable directo (220V interna)",
                "Fuente externa (12V / 19V)",
                "Otro",
            ],
            "permite_otro": True,
        },
    ],
    "Memorias RAM": [
        {
            "clave": "Tecnología RAM",
            "opciones": [
                "FPM",
                "EDO",
                "SDR",
                "RDRAM",
                "DDR",
                "DDR2",
                "DDR3",
                "DDR3L",
                "DDR4",
                "DDR5",
                "LPDDRx",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Formato del módulo",
            "opciones": [
                "SIMM30",
                "SIMM72",
                "DIMM",
                "SO-DIMM",
                "RIMM",
                "MicroDIMM",
                "CAMM2",
                "Soldada",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Tipo de buffer",
            "opciones": ["UDIMM", "RDIMM", "LRDIMM", "FB-DIMM", "No aplica / Estándar", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Capacidad (GB)",
            "tipo": "number",
            "placeholder": "Ej.: 8",
        },
        {
            "clave": "ECC",
            "opciones": ["Sí", "No"],
            "permite_otro": False,
        },
        {
            "clave": "Extraíble",
            "opciones": ["Sí", "No"],
            "permite_otro": False,
        },
    ],
    "Disqueteras": [
        {
            "clave": "Formato / Pulgada",
            "opciones": ['3.5"', '5.25"', "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Interfaz",
            "opciones": ["Faja / Floppy (34 pines)", "USB", "Otro"],
            "permite_otro": True,
        },
    ],
    "Unidades ópticas": [
        {
            "clave": "Tipo de unidad",
            "opciones": [
                "CD-ROM",
                "CD-RW",
                "DVD-ROM",
                "DVD-RW",
                "Combo CD-RW / DVD",
                "Blu-ray (BD-ROM / BD-RE)",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Pulgada / Factor de forma",
            "opciones": ['5.25"', "Slim / Notebook", "Externa / Portátil", "Otro"],
            "permite_otro": True,
        },
        {
            "clave": "Interfaz",
            "opciones": ["IDE / PATA", "SATA", "USB", "Otro"],
            "permite_otro": True,
        },
    ],
    "Procesadores (CPU)": [
        {
            "clave": "Familia / serie",
            "opciones": [
                "Core i3",
                "Core i5",
                "Core i7",
                "Core i9",
                "Pentium",
                "Celeron",
                "Atom",
                "Xeon",
                "Ryzen 3",
                "Ryzen 5",
                "Ryzen 7",
                "Ryzen 9",
                "Athlon",
                "Sempron",
                "FX",
                "Phenom",
                "A-Series",
                "EPYC",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Microarquitectura / generación",
            "tipo": "text",
            "placeholder": "Ej.: Haswell, Zen 3, Alder Lake",
        },
        {
            "clave": "Núcleos",
            "tipo": "number",
            "placeholder": "Ej.: 4",
        },
        {
            "clave": "Hilos",
            "tipo": "number",
            "placeholder": "Ej.: 8",
        },
        {
            "clave": "Frecuencia base (GHz)",
            "tipo": "number",
            "placeholder": "Ej.: 3.6",
        },
        {
            "clave": "Caché (MB)",
            "tipo": "number",
            "placeholder": "Ej.: 8",
        },
        {
            "clave": "Socket",
            "opciones": [
                "LGA 775",
                "LGA 1156",
                "LGA 1155",
                "LGA 1150",
                "LGA 1151",
                "LGA 1200",
                "LGA 1700",
                "LGA 2011",
                "AM2 / AM2+",
                "AM3 / AM3+",
                "AM4",
                "AM5",
                "FM1 / FM2 / FM2+",
                "Soldado (BGA)",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "TDP (W)",
            "tipo": "number",
            "placeholder": "Ej.: 65",
        },
        {
            "clave": "GPU integrada",
            "opciones": ["Sí", "No"],
            "permite_otro": False,
        },
    ],
    "Placa madre": [
        {
            "clave": "Tipo de equipo / origen",
            "opciones": [
                "Escritorio (Desktop)",
                "Notebook / Laptop",
                "Servidor / Workstation",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Factor de forma",
            "opciones": [
                "ATX",
                "Micro-ATX (mATX)",
                "Mini-ITX",
                "E-ATX",
                "Notebook / OEM",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Socket de CPU",
            "opciones": [
                "LGA 775",
                "LGA 1155",
                "LGA 1150",
                "LGA 1151",
                "LGA 1200",
                "LGA 1700",
                "LGA 2011",
                "LGA 2066",
                "AM3 / AM3+",
                "AM4",
                "AM5",
                "FM2 / FM2+",
                "TR4 / sTRX4",
                "SP3",
                "Soldada (BGA / Notebook)",
                "Otro",
            ],
            "permite_otro": True,
        },
    ],
    "Impresoras y Escáneres": [
        {
            "clave": "Tipo de equipo",
            "opciones": [
                "Solo impresora",
                "Multifunción (Impresora / Escáner / Copiadora)",
                "Escáner dedicado",
                "Plotter / Gran formato",
                "Impresora térmica / Ticket / Etiquetas",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Tecnología de impresión / escaneo",
            "opciones": [
                "Inyección de tinta (Cartuchos)",
                "Sistema continuo de tinta (Ecotank / Tanque)",
                "Láser / LED (Tóner)",
                "Matriz de punto",
                "Térmica directa / Transferencia térmica",
                "Solo escaneo óptico (CIS / CCD)",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Modo de color",
            "opciones": [
                "Monocromática (Blanco y negro)",
                "Color",
                "No aplica (Solo escáner)",
            ],
            "permite_otro": False,
        },
        {
            "clave": "Conectividad principal",
            "opciones": [
                "Solo USB",
                "USB + Wi-Fi",
                "USB + Ethernet (Red cableada)",
                "USB + Ethernet + Wi-Fi",
                "Paralelo / Serie (Legacy)",
                "Otro",
            ],
            "permite_otro": True,
        },
        {
            "clave": "Estado de consumibles / cabezal",
            "opciones": [
                "Con consumibles (tinta / tóner con carga)",
                "Sin cartuchos / sin tóner",
                "Cabezal tapado / requiere limpieza",
                "No aplica / Sin verificar",
            ],
            "permite_otro": False,
        },
    ],
}

TIPOS_UNIDAD_ALMACENAMIENTO = [
    "HDD",
    "SSD",
    "SSD SATA",
    "SSD NVMe",
    "NVMe",
    "USB",
    "Unidad externa / USB",
    "Otro",
]
FACTORES_FORMA = ['3.5"', '2.5"', "M.2", "mSATA", "Externo / Portátil", "Otro"]
INTERFACES_ALMACENAMIENTO = ["SATA", "IDE", "NVMe / PCIe", "USB", "SAS", "Otro"]
SALUD_SMART = ["Saludable", "En observación", "Dañado / No funcional"]
DISPOSICIONES = [
    "Uso propio",
    "Para donar",
    "Reciclado",
    "Pendiente de borrado/destrucción",
]

MODALIDADES_BORRADO = ["Destrucción física", "Borrado por software"]
ESTANDARES_BORRADO = [
    "NIST SP 800-88",
    "NIST SP 800-88 Rev. 2",
    "IEEE 2883",
    "IEEE 2883-2022",
    "DoD 5220.22-M",
    "ISO/IEC 27040",
    "ISO/IEC 27001",
    "DIN 66399 / ISO 21964",
    "NAID AAA",
    "R2v3 / e-Stewards",
    "Físico",
    "Otro",
]

HERRAMIENTAS_BORRADO = [
    "Blancco Drive Eraser",
    "nwipe / ShredOS",
    "DBAN",
    "hdparm",
    "nvme-cli",
    "SeaChest",
    "Destrucción física (Prensa / Taladro / Trituradora)",
    "Otro",
]

METODOS_BORRADO = [
    "Clear — Sobrescritura lógica",
    "Purge — ATA Secure Erase / Sanitize",
    "Purge — Crypto Erase",
    "Purge — NVMe Sanitize",
    "Destroy — Triturado / Perforación física",
    "Otro",
]

TIPO_MOVIMIENTO_ALTA = "alta"
TIPO_MOVIMIENTO_SALIDA = "salida"

# Materiales base: solo catálogos y factores, sin registros ficticios.
TIPOS_MATERIAL_BASE = [
    ("Cobre de cables", 2.6),
    ("Aluminio", 8.0),
    ("Hierro / Chatarra ferrosa", 0.6),
    ("Plástico", 1.5),
    ("Placas electrónicas", 12.0),
    ("Cables sin pelar", 1.2),
]

# kg CO2e evitados por unidad reutilizada/donada, según categoría.
FACTORES_CO2E_POR_CATEGORIA = {
    "Computadoras de escritorio (Gabinete)": 150.0,
    "Notebooks": 120.0,
    "Monitores": 80.0,
    "Impresoras y Escáneres": 50.0,
    "Periféricos": 5.0,
    "Cables": 1.0,
    "Unidades de Almacenamiento": 20.0,
    "Disqueteras": 5.0,
    "Unidades ópticas": 5.0,
    "Memorias RAM": 3.0,
    "Procesadores (CPU)": 10.0,
    "Placa madre": 8.0,
    "Placas verde": 6.0,
    "Placas marrones": 4.0,
    "Fuentes y cargadores": 5.0,
    "Placas de Expansión / Video": 10.0,
    "Redes / CCTV / Comunicaciones": 8.0,
    "Celulares": 60.0,
    "Pequeños electrodomésticos / Climatización / Hogar": 40.0,
    "Luminarias": 15.0,
    "Baterías y UPS": 15.0,
    "Otros RAEE": 10.0,
}

# Equivalencias comprensibles
KG_CO2E_POR_ARBOL_ANIO = 21.0
KG_CO2E_POR_KM_AUTO = 0.17
