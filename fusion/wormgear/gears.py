# Matemática de los engranajes rectos, helicoidales, doble helicoidales y cónicos (rectos y espirales), sin
# dependencias de Fusion (se puede probar con Python normal: python gears.py). Unidades: mm y radianes.
#
# Convenios (marco del mundo):
#   - paralelos: rueda 1 con eje Z por el origen, rueda 2 con eje Z por (0, a, 0); plano medio z = 0. En z = 0
#     la rueda 1 tiene un hueco centrado en +Y (hacia la 2) y la rueda 2 un diente centrado en -Y.
#   - cónicos (ejes a 90°): vértice común en (0, 0, z_apex); rueda 1 con eje Z, debajo del vértice y con la cara
#     de atrás en z = 0; rueda 2 con eje Y, hacia +Y. Generatriz primitiva común e = (0, sin δ1, -cos δ1): ahí la
#     rueda 1 tiene un hueco y la rueda 2, después de girarla medio paso, un diente.
#
# Perfil del hueco: lo que barre la cremallera de referencia (la herramienta) al rodar sobre el primitivo de talla,
# como hace flank() de geometry.py con el sinfín. En el marco de la rueda, un punto (s, y) de la cremallera, con
# la rueda girada θ, está en Rot(-θ)·(s - r·θ, y). Del flanco recto sale la evolvente (ecuación de engrane:
# θ = (s + (y - r)/s')/r) y del redondeo de la cabeza, la trocoide del pie; con pocos dientes, también el
# socavado. A cada radio vale el punto que más entra en el diente: todos son puntos reales de la herramienta.
#   - desplazamiento x: la línea de referencia de la cremallera queda a r + x·m del centro;
#   - juego j (arco en el primitivo, total): cada rueda adelgaza j/2, la herramienta engorda j/4 por flanco;
#   - helicoidal: en la sección transversal, mt = mn/cos β y tan αt = tan αn/cos β; el perfil del plano z es el
#     de z = 0 girado z·tan β/r (el redondeo de la cabeza se toma circular también en la transversal);
#   - cónico: las medidas (desplazamiento, cabeza, recubrimiento, resumen) salen de la rueda recta virtual de
#     Tredgold (r/cos δ, z/cos δ). El perfil que se construye, en cambio, se talla con el movimiento real
#     (bevel_gap_profile): la rueda plana de referencia (la "cremallera" de los cónicos: dientes de flancos rectos
#     en cada sección) gira alrededor de su eje y la rueda alrededor del suyo, y el hueco es lo que barre en el
#     plano perpendicular a la generatriz en el talón. Las dos ruedas talladas por la misma rueda plana engranan
#     sin error; Tredgold, en cambio, se come juego (poco en el recto, mucho en el espiral). La punta es el mismo
#     perfil a escala hacia el vértice.
#   - cónico espiral: espiral logarítmica de ángulo β constante en la rueda plana de referencia (la "cremallera"
#     de los cónicos). En el desarrollo, el diente a la distancia s del vértice está girado θ(s) = tan β·ln(s/sm)
#     (sm: la mitad del dentado) y, sobre el cono de cada rueda, eso es girar la sección θ/sin δ alrededor de su
#     eje. Con β constante, cada sección es el perfil del talón a escala, con los valores transversales del
#     helicoidal (el módulo del diálogo es el transversal en el talón; las alturas van con el normal).
import math

try:
    from .i18n import tr
    from . import geometry as G
except ImportError:   # python gears.py, sin paquete
    from i18n import tr
    import geometry as G

GEAR_TYPES = [('spur', 'Recto'), ('helical', 'Helicoidal'), ('herringbone', 'Doble helicoidal'),
              ('bevel', 'Cónico recto'), ('spiral_bevel', 'Cónico espiral')]

DEFAULTS = dict(
    gear_type='spur',
    module=1.5,          # módulo normal (en los cónicos, el transversal en el talón)
    teeth1=12,
    teeth2=24,
    pressure_deg=20.0,   # ángulo de presión normal
    helix_deg=20.0,      # ángulo de hélice en el primitivo (en los cónicos espirales, el de la espiral)
    left_handed=False,   # rueda 1 a izquierdas (la 2 siempre al revés)
    auto_shift=True,     # desplazamiento de perfil: lo justo para que el piñón no se socave
    shift1=0.0,          # desplazamientos a mano (× módulo)
    shift2=0.0,
    addendum_f=1.0,      # cabeza (× módulo)
    clearance=0.4,       # holgura radial (mm): pie = cabeza + holgura
    backlash=0.1,        # juego entre flancos (mm de arco en el primitivo, total)
    tip_chamfer=0.5,     # chaflán de 45° en las cabezas de las caras (mm; 0 = sin chaflán)
    back_thickness=2.0,  # cónicos: material detrás del fondo de los dientes en el talón (mm)
    sections=9,          # perfiles de la solevación de los helicoidales
    width1=10.0,         # ancho de las ruedas paralelas
    width2=10.0,
    face_width=6.0,      # cónicos: ancho del dentado a lo largo de la generatriz
    bore1_shape='round',
    bore1=5.1,
    bore1_flat=4.6,
    bore2_shape='round',
    bore2=5.1,
    bore2_flat=4.6,
)

RACK_TIP_RADIUS = 0.38   # radio de la cabeza de la cremallera de referencia (× módulo, ISO 53)
MIN_TIP_FLAT = 0.05      # la cabeza de la herramienta deja siempre un fondo plano de al menos 2 × esto (mm)
MIN_TIP_LAND = 0.4       # cabeza mínima del diente (mm, en la normal): si sale más fina, se recorta el diente
SPIRAL_MIN_SECTIONS = 13 # cónico espiral: secciones mínimas de la solevación del hueco
SPIRAL_SECTION_STEP = 1.8  # y como mucho tanto avance de la espiral (mm de arco en el talón) entre dos secciones:
                           # con 13 secciones, el 45° 10:40 perdía 0.007 mm de juego en la rueda grande


def inv(a):
    """Función evolvente."""
    return math.tan(a) - a


def inv_inverse(v):
    """Ángulo cuya evolvente es v (Newton)."""
    a = (3 * v) ** (1 / 3) if v > 0 else 0.0
    for _ in range(50):
        f = inv(a) - v
        a -= f / math.tan(a) ** 2 if a > 0 else 0.0
        if abs(f) < 1e-15:
            break
    return a


# ---------------------------------------------------------------- una rueda (sección transversal)

def _gear(q, z, r, x):
    """Medidas de una rueda de z dientes y primitivo de talla r (transversal; en los cónicos, la virtual),
    con desplazamiento x (× módulo normal)."""
    mn, alpha = q['mn'], q['alpha_t']
    ta, sa, ca = math.tan(alpha), math.sin(alpha), math.cos(alpha)
    g = dict(z=z, r=r, x=x, alpha=alpha, rb=r * ca, pitch=2 * math.pi / z)
    g['yd'] = r + x * mn                                   # línea de referencia de la cremallera
    g['w0'] = math.pi * q['mt'] / 4 + q['backlash'] / 4    # semiancho de la herramienta en esa línea
    g['rf'] = g['yd'] - q['hf']                            # fondo
    g['w_tip'] = g['w0'] - q['hf'] * ta                    # semiancho de la cabeza de la herramienta, sin redondeo
    # redondeo de la cabeza: el de la norma, sin pasar de la holgura y dejando un poco de fondo plano
    k = ca / (1 - sa)
    g['rho'] = max(0.0, min(RACK_TIP_RADIUS * mn, q['clearance'] / (1 - sa), (g['w_tip'] - MIN_TIP_FLAT) * k))
    yc = g['rf'] + g['rho']
    g['fillet'] = (g['w0'] + (yc - g['yd']) * ta - g['rho'] / ca, yc)   # centro del redondeo del lado +x
    g['y_flank'] = yc - g['rho'] * sa                                   # el flanco recto empieza aquí
    # socavado: el flanco recto de la herramienta baja de r·cos²α (el punto de interferencia)
    g['x_min'] = x + (r * ca * ca - g['y_flank']) / mn
    return g


def _fill(best, radii, sign, pts):
    """Marca en best (ángulo por radio) lo que más entra en el diente de la curva pts, interpolando entre puntos."""
    N = len(radii) - 1
    r0, span = radii[0], radii[-1] - radii[0]
    prev = None
    for p in pts:
        cur = (math.hypot(*p), G.angle_from_y(p))
        if prev is not None and cur[0] != prev[0]:
            lo, hi = min(prev[0], cur[0]), max(prev[0], cur[0])
            k0 = max(0, math.ceil(N * math.sqrt(max(lo - r0, 0.0) / span)))
            k1 = min(N, math.floor(N * math.sqrt(max(hi - r0, 0.0) / span)))
            for k in range(k0, k1 + 1):
                a = prev[1] + (radii[k] - prev[0]) / (cur[0] - prev[0]) * (cur[1] - prev[1])
                if best[k] is None or sign * a > sign * best[k]:
                    best[k] = a
        prev = cur


def flank(g, n=50):
    """Flanco derecho (+x) del hueco de la rueda g, centrado en +Y: puntos del fondo (rf) a R_OUT, radio
    creciente, remuestreados a n+1 por longitud."""
    r, alpha = g['r'], g['alpha']
    ta = math.tan(alpha)
    rf, ro = g['rf'], g['R_OUT']
    N = 400
    span = ro - rf
    radii = [rf + span * (k / N) ** 2 for k in range(N + 1)]   # más juntos cerca del fondo
    best = [None] * (N + 1)
    sc, yc = g['fillet']
    rho = g['rho']
    best[0] = sc / r   # el fondo plano de la herramienta talla el círculo de fondo hasta aquí

    def rot(t, x, y):
        return G._rot(-t, x - r * t, y)

    # flanco recto de la herramienta: evolvente (y su prolongación por debajo de la base, si hay socavado)
    pts = []
    steps = 400
    for i in range(steps + 1):
        y = g['y_flank'] + (ro + 1.0 - g['y_flank']) * i / steps
        s = g['w0'] + (y - g['yd']) * ta
        t = (s + (y - r) / ta) / r
        pts.append(rot(t, s, y))
    _fill(best, radii, +1, pts)
    # redondeo de la cabeza: en cada posición, el punto del círculo en la recta que pasa por el punto primitivo
    if rho > 0:
        dt = math.sqrt(max((ro + rho) ** 2 - yc * yc, 0.0)) / r + 0.05
        t0 = sc / r
        M = 600
        for side in (1, -1):
            pts = []
            for i in range(M + 1):
                t = t0 - dt + 2 * dt * i / M
                dx, dy = sc - r * t, yc - r
                d = math.hypot(dx, dy)
                if d < 1e-12:
                    continue
                pts.append(rot(t, sc + side * rho * dx / d, yc + side * rho * dy / d))
            _fill(best, radii, +1, pts)
    return _envelope_from(g, radii, best, n)


def _envelope_from(g, radii, best, n):
    """Cierra un flanco a partir de best (ángulo por radio): rellena huecos y remuestrea a n+1 por longitud."""
    N = len(radii) - 1
    if best[0] is None:   # sin dato en el fondo: el primero que haya (el fondo es casi plano)
        first = next((k for k in range(N + 1) if best[k] is not None), None)
        if first is not None:
            best[0] = best[first]
    # huecos sin dato (cerca del fondo, entre el primer radio y el primer punto): interpolación lineal
    known = [k for k in range(N + 1) if best[k] is not None]
    if not known or known[-1] != N:
        raise ValueError(tr('no se pudo calcular el flanco de la rueda de %d dientes') % g['z'])
    for k in range(N + 1):
        if best[k] is None:
            k0 = max(j for j in known if j < k)
            k1 = min(j for j in known if j > k)
            best[k] = best[k0] + (best[k1] - best[k0]) * (k - k0) / (k1 - k0)
    pts = [(rr * math.sin(a), rr * math.cos(a)) for rr, a in zip(radii, best)]
    L = [0.0]
    for a, b in zip(pts, pts[1:]):
        L.append(L[-1] + math.dist(a, b))
    res = []
    j = 0
    for i in range(n + 1):
        s = L[-1] * i / n
        while j < len(L) - 2 and L[j + 1] < s:
            j += 1
        t = 0 if L[j + 1] == L[j] else (s - L[j]) / (L[j + 1] - L[j])
        res.append((pts[j][0] + t * (pts[j + 1][0] - pts[j][0]), pts[j][1] + t * (pts[j + 1][1] - pts[j][1])))
    return res


def gap_profile(g, n=50):
    """Hueco de un diente: (flanco izquierdo, flanco derecho, radio de fondo, radio exterior), centrado en +Y.
    Los flancos van del fondo hacia fuera; el izquierdo es el simétrico del derecho."""
    right = flank(g, n)
    return [(-x, y) for x, y in right], right, g['rf'], g['R_OUT']


def tooth_thickness(g, right, radius):
    """Grosor del diente (arco, mm) a ese radio, o None si el flanco no llega."""
    a = G._angle_at_radius(right, radius)
    if a is None:
        return None
    return (g['pitch'] - 2 * a) * radius


# ---------------------------------------------------------------- la pareja

def derive(prm):
    """Añade las medidas derivadas a una copia de los parámetros."""
    q = dict(DEFAULTS)
    q.update(prm)
    q['bevel'] = q['gear_type'] in ('bevel', 'spiral_bevel')
    q['spiral'] = q['gear_type'] == 'spiral_bevel'
    q['helical'] = q['gear_type'] in ('helical', 'herringbone')
    q['herringbone'] = q['gear_type'] == 'herringbone'
    z1, z2 = int(q['teeth1']), int(q['teeth2'])
    q['teeth'] = (z1, z2)
    q['hand'] = -1 if q['left_handed'] else 1
    beta = math.radians(q['helix_deg']) if q['helical'] or q['spiral'] else 0.0
    q['beta'] = beta
    q['alpha_n'] = an = math.radians(q['pressure_deg'])
    q['alpha_t'] = at = math.atan(math.tan(an) / math.cos(beta))
    if q['bevel']:   # el módulo es el transversal en el talón (los diámetros son m·z); el normal da las alturas
        q['mt'] = q['module']
        q['mn'] = mn = q['module'] * math.cos(beta)
    else:
        q['mn'] = mn = q['module']
        q['mt'] = mn / math.cos(beta)
    q['ha'] = q['addendum_f'] * mn
    q['hf'] = q['ha'] + q['clearance']
    if q['bevel']:
        d1 = math.atan2(z1, z2)
        q['delta'] = (d1, math.pi / 2 - d1)
        q['R'] = q['mt'] * z1 / (2 * math.sin(d1))           # generatriz primitiva en el talón
        radii = [q['R'] * math.tan(d) for d in q['delta']]    # primitivos de las ruedas virtuales
        zs = [z / math.cos(d) for z, d in zip((z1, z2), q['delta'])]
    else:
        radii = [q['mt'] * z / 2 for z in (z1, z2)]
        zs = [z1, z2]
    # desplazamientos: en los cónicos, x2 = -x1 (la suma distinta de 0 cambiaría los conos)
    x_min = [_gear(q, z, r, 0.0)['x_min'] for z, r in zip(zs, radii)]
    if q['auto_shift']:
        x1 = max(0.0, x_min[0])
        x2 = -x1 if q['bevel'] else max(-x1, x_min[1])
    else:
        x1 = q['shift1']
        x2 = -x1 if q['bevel'] else q['shift2']
    q['shift'] = (x1, x2)
    g1, g2 = [_gear(q, z, r, x) for z, r, x in zip(zs, radii, (x1, x2))]
    # g['z'] y g['pitch'] son los de la sección (en los cónicos, la rueda virtual); g['teeth'], los de verdad
    for g, z in zip((g1, g2), (z1, z2)):
        g['teeth'] = z
    # distancia entre centros (en los cónicos, la de las virtuales)
    if q['bevel'] or abs(x1 + x2) < 1e-12:
        aw = at
    else:
        aw = inv_inverse(inv(at) + 2 * math.tan(an) * (x1 + x2) / (z1 + z2))
    q['alpha_w'] = aw
    q['a'] = (radii[0] + radii[1]) * math.cos(at) / math.cos(aw)
    # cabeza: la de la norma, recortada si hace falta para que quede la holgura con el fondo de la otra
    for g, o in ((g1, g2), (g2, g1)):
        g['ra'] = min(q['a'] - o['rf'] - q['clearance'], g['yd'] + q['ha'])
        g['R_OUT'] = g['ra'] + 1.0
        _cap_tip(q, g)
    q['gears'] = (g1, g2)
    q['widths'] = (q['face_width'],) * 2 if q['bevel'] else (q['width1'], q['width2'])
    if q['bevel']:
        _derive_bevel(q)
    else:
        _derive_parallel(q)
    return q


def _cap_tip(q, g):
    """Grosor de la cabeza (g['land'], en la normal) y, si sale más fino que MIN_TIP_LAND, cabeza recortada
    hasta el radio en que lo tiene (g['tip_cut'] = True). Con el flanco que no llega, land = None."""
    g['tip_cut'] = False
    g['land'] = None
    if g['w_tip'] <= MIN_TIP_FLAT:
        return
    try:
        _, right, _, _ = gap_profile(g, 200)
    except ValueError:
        return
    cb = math.cos(q['beta'])

    def land(radius):
        s = tooth_thickness(g, right, radius)
        return None if s is None else s * cb
    g['land'] = land(g['ra'] - 1e-6)
    if g['land'] is None or g['land'] >= MIN_TIP_LAND:
        return
    lo, hi = g['r'], g['ra']
    if (land(lo) or 0.0) < MIN_TIP_LAND:
        return   # ni en el primitivo: el aviso de diente en punta lo dice
    for _ in range(40):
        mid = (lo + hi) / 2
        if land(mid) >= MIN_TIP_LAND:
            lo = mid
        else:
            hi = mid
    g['ra'] = lo
    g['land'] = land(lo)
    g['tip_cut'] = True


def _derive_parallel(q):
    g1, g2 = q['gears']
    q['axes'] = (((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), ((0.0, q['a'], 0.0), (0.0, 0.0, 1.0)))
    q['turn_sign'] = -1   # las exteriores giran al revés (con los dos ejes hacia +Z)
    q['pitch_radius'] = g1['r']
    # zona de la comprobación: donde se cortan los dos círculos de cabeza, más lo que gira un paso
    a, ra1, ra2 = q['a'], g1['ra'], g2['ra']
    yi = (a * a + ra1 * ra1 - ra2 * ra2) / (2 * a)
    w = math.sqrt(max(ra1 * ra1 - yi * yi, 0.0))
    margin = max(ra1 * g1['pitch'], ra2 * g2['pitch']) + 1.0
    y0, y1 = a - ra2 - margin, ra1 + margin
    q['check_zone'] = ((0.013, (y0 + y1) / 2, 0.011), (1, 0, 0), (0, 1, 0),
                       2 * (w + margin) + 0.03, y1 - y0, max(q['widths']) + 2.07)


def twist(q, i, z):
    """Giro (rad) del perfil de la rueda i en el plano z, en su propio marco (positivo = antihorario)."""
    if not q['helical']:
        return 0.0
    hand = q['hand'] if i == 0 else -q['hand']
    zz = abs(z) if q['herringbone'] else z
    return hand * zz * math.tan(q['beta']) / q['gears'][i]['r']


def section_groups(q, i):
    """Planos z de las secciones de la rueda i: una lista por solevación (dos en el doble helicoidal)."""
    w = q['widths'][i] / 2 + 0.5
    n = max(3, int(q['sections']))
    if q['herringbone']:
        m = max(3, (n + 1) // 2 + 1)
        return [[-w + w * k / (m - 1) for k in range(m)], [w * k / (m - 1) for k in range(m)]]
    return [[-w + 2 * w * k / (n - 1) for k in range(n)]]


def place(q, i, pt, z):
    """Punto (x, y) del perfil de la rueda i (en su marco, hueco en +Y) en el plano z -> punto del mundo."""
    phi = twist(q, i, z)
    if i == 0:
        x, y = G._rot(phi, *pt)
        return (x, y, z)
    x, y = G._rot(phi + math.pi + math.pi / q['teeth'][1], *pt)
    return (x, q['a'] + y, z)


# ---------------------------------------------------------------- cónicos

def _v(*c):
    return tuple(float(x) for x in c)


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _mul(k, a):
    return tuple(k * x for x in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _derive_bevel(q):
    d1, d2 = q['delta']
    R = q['R']
    e = _v(0, math.sin(d1), -math.cos(d1))
    q['element'] = e
    axes = (_v(0, 0, -1), _v(0, 1, 0))                    # del vértice hacia cada rueda
    yv = (_v(0, math.cos(d1), math.sin(d1)), _v(0, -math.sin(d2), -math.cos(d2)))
    b = q['face_width']
    bev = []
    for i in (0, 1):
        g = q['gears'][i]
        a = axes[i]
        cb = _mul(R / math.cos(q['delta'][i]), a)          # centro de la rueda virtual (vértice del cono de atrás)

        def to3d(pt, k=1.0, cb=cb, y=yv[i]):
            return _mul(k, _add(_add(cb, _mul(pt[1], y)), _mul(pt[0], (1.0, 0.0, 0.0))))

        def meridian(p, a=a):
            s = _dot(p, a)
            return s, math.sqrt(max(_dot(p, p) - s * s, 0.0))
        ha3, hr3 = to3d((0.0, g['ra'])), to3d((0.0, g['rf']))
        (s_a, r_a), (s_r, r_r) = meridian(ha3), meridian(hr3)
        kt = (R - b) / R
        s_t, r_t = kt * s_a, kt * r_a                     # cabeza en la punta: la cara de la punta pasa por aquí
        # cara del talón: el cono de atrás, o 45° si es más tumbado (para imprimir la rueda sobre su espalda)
        slope = max(math.tan(q['delta'][i]), 1.0)
        s_back = s_a + slope * (r_a - r_r) + q['back_thickness']
        r_back = max(0.0, r_a - (s_back - s_a) / slope)
        poly = [(s_t, 0.0), (s_t, r_t), (s_a, r_a)]
        if r_back > 0:
            poly.append((s_back, r_back))
        poly.append((s_back, 0.0))
        left, right, rr, ro = gap_profile(g)
        prof = left + right
        s_vals = [meridian(to3d(p))[0] for p in prof] + [meridian(to3d((0.0, rr)))[0], meridian(to3d((0.0, ro)))[0]]
        k_heel = (s_back + 0.5) / min(s_vals)
        k_toe = (s_t - 0.5) / max(s_vals)
        bev.append(dict(axis=a, cb=cb, yv=yv[i], to3d=to3d, poly=poly, s_back=s_back, s_toe=s_t,
                        k_heel=k_heel, k_toe=k_toe, root_cone=r_r / s_r, tip_d=2 * r_a, root_d=2 * r_r))
    q['bevel_parts'] = bev
    z_apex = bev[0]['s_back']   # la cara de atrás de la rueda 1 en z = 0
    q['apex'] = _v(0, 0, z_apex)
    q['axes'] = ((q['apex'], (0.0, 0.0, 1.0)), (q['apex'], (0.0, 1.0, 0.0)))
    q['turn_sign'] = 1   # rueda 1 alrededor de +Z y rueda 2 alrededor de +Y: mismo signo
    q['pitch_radius'] = q['mt'] * q['teeth'][0] / 2
    q['gear2_turn'] = math.pi / q['teeth'][1]
    q['s_mean'] = R - b / 2   # la espiral tiene giro 0 aquí
    # zona de la comprobación: caja alrededor de la generatriz, con margen de un paso de giro
    h = q['ha'] + q['hf']
    p = math.pi * q['mt']
    n = yv[0]
    c = _add(q['apex'], _mul(R - b / 2, e))
    q['check_zone'] = (_add(c, (0.013, 0.0, 0.0)), e, n, b + 4 * h + 4, 4 * h + 4, 2 * (2 * p + 2 * h + 2))


def bevel_twist(q, i, k):
    """Giro (rad) de la sección a k·R del vértice de la rueda i alrededor de su eje (q['axes'][i]), para la
    espiral: θ(s)/sin δ, con el mismo θ en las dos ruedas (las dos ruedan sobre la misma rueda plana). Con giro
    positivo de las dos, el punto de la generatriz común va hacia -X: a la derecha (hand = 1), la mitad exterior
    del diente de la rueda 1 se tuerce en sentido horario visto desde el vértice."""
    if not q['spiral']:
        return 0.0
    theta = math.tan(q['beta']) * math.log(k * q['R'] / q['s_mean'])
    return -q['hand'] * theta / math.sin(q['delta'][i])


def _rotate(p, axis, a):
    """Gira p un ángulo a alrededor del eje unitario axis (por el origen), regla de la mano derecha."""
    c, s = math.cos(a), math.sin(a)
    d = _dot(axis, p)
    cx = (axis[1] * p[2] - axis[2] * p[1], axis[2] * p[0] - axis[0] * p[2], axis[0] * p[1] - axis[1] * p[0])
    return tuple(p[j] * c + cx[j] * s + axis[j] * d * (1 - c) for j in range(3))


def bevel_point(q, i, pt, k):
    """Punto (x, y) del perfil de la rueda i (marco de la rueda virtual) en la sección a k·R del vértice, con el
    giro de la espiral -> mundo."""
    p = q['bevel_parts'][i]['to3d'](pt, k)
    a = bevel_twist(q, i, k)
    if a:
        p = _rotate(p, q['axes'][i][1], a)
    return bevel_world(q, p)


def _bevel_tool_paths(q, i, side):
    """Trayectorias, vistas desde la rueda i y cortadas por el plano del talón (perpendicular a la generatriz a R
    del vértice), de los puntos del lado side (+1: +x) del diente de la rueda plana de referencia, mientras ruedan
    la una sobre la otra. Se devuelven en el marco del perfil (x a lo largo de X, y desde el centro de la rueda
    virtual), con x cambiado de signo si side = -1, para tratar los dos flancos como uno derecho.

    Movimiento real: la rueda plana gira τ alrededor de su eje y la rueda i, -τ/sin δ alrededor del suyo. El
    diente de la rueda plana es el de la cremallera de gears._gear (en el talón; a escala ρ/R a la distancia ρ del
    vértice) siguiendo la espiral, centrada en la generatriz en el talón. Cada punto se sigue solo cerca del
    giro en que toca en la aproximación plana (Tredgold), que es donde talla."""
    g = q['gears'][i]
    bp = q['bevel_parts'][i]
    R, e = q['R'], q['element']
    yv, cb = bp['yv'], bp['cb']
    ax = q['axes'][i][1]
    sd = math.sin(q['delta'][i])
    tb = q['hand'] * math.tan(q['beta']) if q['spiral'] else 0.0
    r, alpha = g['r'], g['alpha']
    ta = math.tan(alpha)
    sc, yc = g['fillet']
    rho = g['rho']
    # (s, y, t) del lado +s de la herramienta; t: giro de contacto en el plano. El hueco es el máximo de las
    # trayectorias de estos puntos sueltos: entre dos vecinas queda una cresta de material, así que hacen falta
    # muchos. Con 241 en el flanco los dientes salían hasta 0.007 mm más gruesos por flanco (el espiral de 15°,
    # 20:21 y 25° daba 0.083 mm de juego de 0.100); con 1921, menos de 0.0005 frente a una referencia de 3841.
    samples = []
    if rho > 0:          # redondeo: normal de (0, -1) a la del flanco (cos α, -sin α)
        for j in range(1, 81):
            a = (math.pi / 2 - alpha) * j / 80
            nx, ny = math.sin(a), -math.cos(a)
            s, y = sc + rho * nx, yc + rho * ny
            samples.append((s, y, (s + (r - y) * nx / ny) / r))
    y0, y1 = g['y_flank'], g['R_OUT'] + 1.0
    for j in range(1921):  # flanco recto
        y = y0 + (y1 - y0) * j / 1920
        s = g['w0'] + (y - g['yd']) * ta
        samples.append((s, y, (s + (y - r) / ta) / r))
    half = 2.5 / R        # ventana de giro alrededor del contacto plano (±2.5 mm en el talón)
    M = 10   # la precisión la dan los puntos de la herramienta, no los giros: con 40 sale igual y 4 veces más lento
    paths = []
    for s, y, t in samples:
        s_eff, h0 = side * s, y - r
        tau0 = -side * t * r / R
        path = []
        for m in range(-M, M + 1):
            tau = tau0 + half * (m / M) * abs(m / M)   # más juntos cerca del contacto plano
            rho_ = R
            ok = True
            for _ in range(4):   # la distancia al vértice que cae en el plano del talón
                k = rho_ / R
                a = tb * math.log(k) + s_eff / R + tau
                ca, sa = math.cos(a), math.sin(a)
                p = tuple(rho_ * ca * e[j] + rho_ * sa * (1.0 if j == 0 else 0.0) + k * h0 * yv[j] for j in range(3))
                p = _rotate(p, ax, tau / sd)
                d = _dot(e, p)
                if d <= 0.05 * R:   # tan lejos del contacto que el punto no llega al talón (ángulos de presión bajos)
                    ok = False
                    break
                rho_ *= R / d
            if ok and abs(d - R) > 0.01 * R:   # sin converger: tampoco vale
                ok = False
            if not ok:   # se corta la trayectoria: _fill no debe unir por encima del hueco
                if len(path) > 1:
                    paths.append(path)
                path = []
                continue
            path.append((side * p[0], _dot(yv, (p[0] - cb[0], p[1] - cb[1], p[2] - cb[2]))))
        if len(path) > 1:
            paths.append(path)
    return paths


def bevel_gap_profile(q, i, n=50):
    """Hueco de un diente del cónico i en el plano del talón, tallado por la rueda plana de referencia con el
    movimiento real (no el plano de Tredgold): (izquierdo, derecho, radio de fondo, radio exterior), como
    gap_profile. En el espiral los dos flancos son distintos (convexo y cóncavo)."""
    g = q['gears'][i]
    N = 400
    rf, ro = g['rf'], g['R_OUT']
    radii = [rf + (ro - rf) * (k / N) ** 2 for k in range(N + 1)]
    flanks = []
    for side in (1, -1):
        best = [None] * (N + 1)
        for path in _bevel_tool_paths(q, i, side):
            _fill(best, radii, +1, path)
        # junto al fondo, las trayectorias van casi por el círculo de fondo y dan ángulos de todo el fondo: como
        # en flank(), el fondo plano llega hasta sc/r y de ahí al primer radio con margen se interpola
        best[0] = g['fillet'][0] / g['r']
        for k in range(1, N + 1):
            if radii[k] >= rf + 0.03 * q['mn']:
                break
            best[k] = None
        flanks.append(_envelope_from(g, radii, best, n))
    right, left_m = flanks
    return [(-x, y) for x, y in left_m], right, rf, ro


def bevel_section_ks(q, i):
    """Escalas (k = s/R) de las secciones del hueco: punta y talón en el recto; en el espiral, n repartidas."""
    bp = q['bevel_parts'][i]
    if not q['spiral']:
        return [bp['k_toe'], bp['k_heel']]
    sweep = math.tan(q['beta']) * math.log(bp['k_heel'] / bp['k_toe']) * q['R']   # avance total de la espiral
    n = max(SPIRAL_MIN_SECTIONS, int(q['sections']), min(41, math.ceil(sweep / SPIRAL_SECTION_STEP) + 1))
    return [bp['k_toe'] + (bp['k_heel'] - bp['k_toe']) * j / (n - 1) for j in range(n)]


def bevel_thrust(q):
    """Empuje axial en la rueda 1 motora (× fuerza tangencial; positivo = hacia fuera del engrane), girando en
    el sentido bueno y en el otro. Sentido bueno: horario visto desde el vértice si hand = 1."""
    an, b, d1 = q['alpha_n'], q['beta'], q['delta'][0]
    a = math.tan(an) * math.sin(d1) / math.cos(b)
    sp = math.tan(b) * math.cos(d1)
    return a + sp, a - sp


def bevel_world(q, p):
    """Punto del marco del vértice (vértice en el origen) -> mundo."""
    return _add(p, q['apex'])


def meridian_world(q, i, s, rho):
    """Punto (s a lo largo del eje desde el vértice, ρ) del plano YZ (x = 0) -> mundo."""
    if i == 0:
        return (0.0, rho, q['apex'][2] - s)
    return (0.0, s, q['apex'][2] - rho)


def parallel_outline(q, i):
    """Silueta de revolución [(s, ρ)] de una rueda paralela, de eje a eje: disco con chaflán en las cabezas."""
    W = q['widths'][i] / 2
    ra = q['gears'][i]['ra']
    c = q['tip_chamfer']
    if c > 0:
        return [(-W, 0.0), (-W, ra - c), (-W + c, ra), (W - c, ra), (W, ra - c), (W, 0.0)]
    return [(-W, 0.0), (-W, ra), (W, ra), (W, 0.0)]


def parallel_meridian_world(q, i, s, rho):
    """Punto (s a lo largo del eje, ρ) de la silueta de la rueda paralela i, en el plano YZ."""
    return (0.0, (q['a'] if i == 1 else 0.0) + rho, s)


# ---------------------------------------------------------------- diálogo

def tag(q):
    names = dict(spur=tr('recto'), helical=tr('helicoidal'), herringbone=tr('doble helicoidal'), bevel=tr('cónico'),
                 spiral_bevel=tr('cónico espiral'))
    return 'm%g %d:%d %s' % (q['module'], q['teeth'][0], q['teeth'][1], names[q['gear_type']])


def _bore(q, i):
    k = 'bore%d' % (i + 1)
    return q[k + '_shape'], q[k], q[k + '_flat']


def bores(q):
    return [G.bore_outline(*_bore(q, i)) for i in (0, 1)]


def contact_ratio(q):
    """(de perfil, de hélice)."""
    g1, g2 = q['gears']
    num = (math.sqrt(max(g1['ra'] ** 2 - g1['rb'] ** 2, 0)) + math.sqrt(max(g2['ra'] ** 2 - g2['rb'] ** 2, 0))
           - q['a'] * math.sin(q['alpha_w']))
    ea = num / (math.pi * q['mt'] * math.cos(q['alpha_t']))
    eb = 0.0
    if q['helical']:
        b = min(q['widths']) / (2 if q['herringbone'] else 1)
        eb = b * math.sin(q['beta']) / (math.pi * q['mn'])
    elif q['spiral']:   # avance del diente a lo largo del dentado / paso transversal en la mitad del dentado
        eb = q['face_width'] * math.tan(q['beta']) / (math.pi * q['mt'] * q['s_mean'] / q['R'])
    return ea, eb


def _input_errors(prm):
    """Valores con los que no se puede ni calcular (antes de derive)."""
    q = dict(DEFAULTS)
    q.update(prm)
    errors = []
    if min(int(q['teeth1']), int(q['teeth2'])) < 5:
        errors.append(tr('Hacen falta al menos 5 dientes en cada rueda.'))
    if not 10 <= q['pressure_deg'] <= 35:
        errors.append(tr('El ángulo de presión tiene que estar entre 10° y 35°.'))
    if q['gear_type'] in ('helical', 'herringbone') and not 0 < q['helix_deg'] <= 60:
        errors.append(tr('El ángulo de hélice tiene que estar entre 0° y 60°.'))
    if q['gear_type'] == 'spiral_bevel' and not 0 < q['helix_deg'] <= 45:
        errors.append(tr('El ángulo de espiral tiene que estar entre 0° y 45°.'))
    if q['module'] <= 0 or q['addendum_f'] <= 0 or q['clearance'] < 0 or q['backlash'] < 0:
        errors.append(tr('Módulo y cabeza > 0; holgura y juego ≥ 0.'))
    return errors


def check_params(prm):
    """Devuelve (q, errores, avisos, resumen) para el diálogo. El resumen tiene siempre al menos una línea."""
    errors = _input_errors(prm)
    if errors:
        q = dict(DEFAULTS)
        q.update(prm)
        return q, errors, [], tr('Relación: %g:1') % round(int(q['teeth2']) / max(int(q['teeth1']), 1), 3)
    q = derive(prm)
    warns = []
    z1, z2 = q['teeth']
    g1, g2 = q['gears']
    for i in (0, 1):
        e = G.bore_error(*_bore(q, i))
        if e:
            errors.append('%s: %s.' % (tr('Taladro de la rueda %d') % (i + 1), e))
    for i, g in enumerate(q['gears']):
        if g['w_tip'] <= MIN_TIP_FLAT:
            errors.append(tr('El hueco de la rueda %d se cierra en el fondo: baja la cabeza o la holgura.') % (i + 1))
    if q['bevel']:
        b, R = q['face_width'], q['R']
        if b >= 0.5 * R:
            errors.append(tr('El dentado es demasiado ancho para estos conos (máx. %.1f mm).') % (0.5 * R))
        elif b > R / 3:
            warns.append(tr('Ancho del dentado mayor que un tercio de la generatriz (%.1f mm): los dientes quedan '
                            'muy finos en la punta.') % (R / 3))
    else:
        for i in (0, 1):
            if q['widths'][i] <= 2 * q['tip_chamfer'] + 0.5:
                errors.append(tr('El chaflán no cabe en el ancho de la rueda %d.') % (i + 1))
    for i, g in enumerate(q['gears']):
        if g['w_tip'] <= MIN_TIP_FLAT:
            continue
        if g['land'] is None or g['land'] <= 0:
            errors.append(tr('Los dientes de la rueda %d acaban en punta: baja el desplazamiento o la cabeza.') % (i + 1))
        elif g['land'] < MIN_TIP_LAND - 1e-6:
            warns.append(tr('Cabeza del diente de la rueda %d de %.2f mm (< %.1f).') % (i + 1, g['land'], MIN_TIP_LAND))
        if g['x_min'] > g['x'] + 1e-6:
            warns.append(tr('Socavado en el pie de la rueda %d: hace falta un desplazamiento de al menos %+.2f.')
                         % (i + 1, g['x_min']))
        rb = G.bore_radius(*_bore(q, i))
        if rb > 0:
            if q['bevel']:
                bp = q['bevel_parts'][i]
                hub = bp['s_toe'] * bp['root_cone'] - rb
            else:
                hub = g['rf'] - rb
            if hub <= 0.8:
                errors.append(tr('El taladro de la rueda %d no cabe: quedan %.2f mm hasta el fondo de los dientes.')
                              % (i + 1, hub))
            elif hub < 2:
                warns.append(tr('Queda poco cubo en la rueda %d entre el taladro y el fondo de los dientes (%.1f mm).')
                             % (i + 1, hub))
    ea, eb = contact_ratio(q)
    if ea + eb < 1.0:
        errors.append(tr('Recubrimiento de %.2f: con menos de 1 el engrane no es continuo.') % (ea + eb))
    elif ea + eb < 1.2:
        warns.append(tr('Recubrimiento bajo (%.2f < 1.2).') % (ea + eb))
    if q['helical'] and q['helix_deg'] > 45:
        warns.append(tr('Con la rueda tumbada, los flancos quedan a %.0f° de la vertical (más de 45°: voladizo).')
                     % q['helix_deg'])
    if q['spiral']:
        good, bad = bevel_thrust(q)
        if bad < 0:
            warns.append(tr('Girando en el otro sentido, el empuje mete la rueda 1 en el engrane (%.0f %% de la '
                            'fuerza tangencial): sujeta su eje para que no avance.') % (-100 * bad))
    lines = [tr('Relación: %g:1') % round(z2 / z1, 3)]
    if q['bevel']:
        lines += [tr('Ángulos primitivos: %.2f° / %.2f°') % tuple(math.degrees(d) for d in q['delta']),
                  tr('Generatriz: %.2f mm') % q['R']]
        for i in (0, 1):
            lines.append(tr('Rueda %d en el talón: Ø%.2f primitivo, Ø%.2f exterior') % (
                i + 1, q['module'] * q['teeth'][i], q['bevel_parts'][i]['tip_d']))
    else:
        lines.append(tr('Entre ejes: %.2f mm') % q['a'])
        for i, g in enumerate(q['gears']):
            lines.append(tr('Rueda %d: Ø%.2f primitivo, Ø%.2f exterior, Ø%.2f fondo') % (
                i + 1, 2 * g['r'], 2 * g['ra'], 2 * g['rf']))
    lines.append(tr('Desplazamiento de perfil: %+.3f / %+.3f') % q['shift'])
    if q['spiral']:
        good, bad = bevel_thrust(q)
        lines.append(tr('Espiral: %.1f°, rueda 1 a %s') % (q['helix_deg'], tr('izquierdas') if q['hand'] < 0 else tr('derechas')))
        lines.append(tr('Recubrimiento: %.2f (%.2f de perfil + %.2f de espiral)') % (ea + eb, ea, eb))
        lines.append(tr('Empuje en la rueda 1 motora: hacia fuera del engrane (%.0f %%) girando en sentido %s '
                        'visto desde el vértice') % (100 * good, tr('antihorario') if q['hand'] < 0 else tr('horario')))
    elif q['helical']:
        lines.append(tr('Hélice: %.1f°, rueda 1 a %s') % (q['helix_deg'], tr('izquierdas') if q['hand'] < 0 else tr('derechas')))
        lines.append(tr('Recubrimiento: %.2f (%.2f de perfil + %.2f de hélice)') % (ea + eb, ea, eb))
        if q['herringbone']:
            lines.append(tr('Empuje axial: compensado (doble hélice)'))
        else:
            lines.append(tr('Empuje axial: %.0f %% de la fuerza tangencial') % (100 * math.tan(q['beta'])))
    else:
        lines.append(tr('Recubrimiento: %.2f') % ea)
    if g1['land'] is not None and g2['land'] is not None:
        lines.append(tr('Cabeza del diente: %.2f / %.2f mm') % (g1['land'], g2['land']))
    cut = [str(i + 1) for i, g in enumerate(q['gears']) if g['tip_cut']]
    if cut:
        lines.append(tr('Cabeza recortada (rueda %s): para dejar %.1f mm de cabeza') % (', '.join(cut), MIN_TIP_LAND))
    return q, errors, warns, '\n'.join(lines)


if __name__ == '__main__':
    import sys
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    fails = []

    def expect(cond, text):
        if not cond:
            fails.append(text)

    # grosor en el primitivo de talla: s = m·(π/2 + 2·x·tan α) - j/2 (transversal)
    for prm in ({}, dict(teeth1=8, teeth2=40), dict(teeth1=30, teeth2=31, auto_shift=False, shift1=0.3, shift2=-0.2),
                dict(gear_type='helical', helix_deg=25), dict(gear_type='herringbone', helix_deg=30, teeth1=10),
                dict(pressure_deg=25, backlash=0.3)):
        q = derive(prm)
        for i, g in enumerate(q['gears']):
            _, right, _, _ = gap_profile(g, 200)
            s = tooth_thickness(g, right, g['r'])
            # en la transversal: desplazamiento x·mn, tan αt
            s_ref = math.pi * q['mt'] / 2 + 2 * g['x'] * q['module'] * math.tan(q['alpha_t']) - q['backlash'] / 2
            expect(abs(s - s_ref) < 2e-3, '%r rueda %d: grosor %.4f, debería ser %.4f' % (prm, i + 1, s, s_ref))
            # por encima de la base, el flanco es la evolvente: el ángulo polar sigue inv()
            r1 = (g['rb'] + g['ra']) / 2 if g['ra'] > g['rb'] else None
            if r1 and r1 > g['rb'] * 1.02:
                s1 = tooth_thickness(g, right, r1)
                ar = math.acos(g['rb'] / r1)
                s1_ref = r1 * (s_ref / g['r'] + 2 * (inv(g['alpha']) - inv(ar)))
                expect(abs(s1 - s1_ref) < 3e-3, '%r rueda %d: grosor a r=%.3f %.4f, debería ser %.4f'
                       % (prm, i + 1, r1, s1, s1_ref))
        q_, errs, warns, summ = check_params(prm)
        print('---', prm or 'por defecto')
        print(summ)
        for e in errs:
            print('  ✖', e)
        for w in warns:
            print('  ⚠', w)
    # distancia entre centros con desplazamientos (z 20 + 40, α 20°, x 0.5 + 0.3, m2): inv αw = inv 20° +
    # 2·tan 20°·0.8/60 = 0.024610 -> αw = 23.485°, a = 60·cos 20°/cos αw = 61.474 mm
    q = derive(dict(module=2, teeth1=20, teeth2=40, auto_shift=False, shift1=0.5, shift2=0.3))
    expect(abs(math.degrees(q['alpha_w']) - 23.485) < 0.005, 'αw = %.3f°' % math.degrees(q['alpha_w']))
    expect(abs(q['a'] - 61.474) < 0.005, 'a = %.3f' % q['a'])
    print('desplazamientos 0.5 + 0.3 con m2 20:40: αw %.2f°, a %.3f mm' % (math.degrees(q['alpha_w']), q['a']))
    # z = 8 con desplazamiento automático: sin socavado y el mínimo de la norma (≈ (17 - z)/17 con la holgura de 0.25·m)
    q = derive(dict(teeth1=8, teeth2=30, clearance=0.375))
    expect(q['gears'][0]['x_min'] <= q['shift'][0] + 1e-9, 'z = 8: socavado con x auto')
    print('z = 8: x auto %.3f (la regla (17 - z)/17 da %.3f)' % (q['shift'][0], (17 - 8) / 17))
    # doble helicoidal: simétrico en z
    q = derive(dict(gear_type='herringbone'))
    for i in (0, 1):
        for z in (0.5, 2.0, 5.0):
            expect(abs(twist(q, i, z) - twist(q, i, -z)) < 1e-12, 'doble helicoidal: giro no simétrico')
    # helicoidal: las dos ruedas giran el perfil en sentidos contrarios, con avance de arco igual en el primitivo
    q = derive(dict(gear_type='helical'))
    expect(abs(twist(q, 0, 3) * q['gears'][0]['r'] + twist(q, 1, 3) * q['gears'][1]['r']) < 1e-12,
           'helicoidal: hélices que no casan')
    # cónico: el perfil y las caras
    for prm in (dict(gear_type='bevel'), dict(gear_type='bevel', teeth1=15, teeth2=15, face_width=5),
                dict(gear_type='bevel', teeth1=10, teeth2=40, face_width=8)):
        q_, errs, warns, summ = check_params(prm)
        print('---', prm)
        print(summ)
        for e in errs:
            print('  ✖', e)
        for w in warns:
            print('  ⚠', w)
        for i, bp in enumerate(q_['bevel_parts']):
            print('  rueda %d: silueta %s, escalas talón %.3f punta %.3f' % (
                i + 1, ', '.join('(%.2f, %.2f)' % p for p in bp['poly']), bp['k_heel'], bp['k_toe']))
            expect(bp['k_toe'] > 0.1 and bp['k_heel'] > 1, 'cónico: escalas raras')
    # cónico tallado con el movimiento real: en el recto, casi el de Tredgold y simétrico; en el espiral, el grosor
    # en el primitivo sigue siendo el pedido, pero los dos flancos ya no son simétricos
    for prm in (dict(gear_type='bevel'), dict(gear_type='spiral_bevel', helix_deg=35)):
        q_ = derive(prm)
        for i in (0, 1):
            g = q_['gears'][i]
            left, right, _, _ = bevel_gap_profile(q_, i)
            _, right2, _, _ = gap_profile(g, 200)
            mirrored = [(-x, y) for x, y in left]
            s3 = (g['pitch'] - G._angle_at_radius(right, g['r']) - G._angle_at_radius(mirrored, g['r'])) * g['r']
            s2 = tooth_thickness(g, right2, g['r'])
            expect(abs(s3 - s2) < 0.01, '%r rueda %d: grosor tallado %.4f, Tredgold %.4f' % (prm, i + 1, s3, s2))
            rr = (g['r'] + g['ra']) / 2
            asym = (G._angle_at_radius(right, rr) - G._angle_at_radius(mirrored, rr)) * rr
            if q_['spiral']:
                expect(abs(asym) > 0.005, 'espiral rueda %d: flancos simétricos' % (i + 1))
            else:
                expect(abs(asym) < 1e-3, 'recto rueda %d: flancos asimétricos (%.4f)' % (i + 1, asym))
            print('%s rueda %d: grosor en el primitivo %.4f (Tredgold %.4f), asimetría en la cabeza %+.4f mm'
                  % (prm['gear_type'], i + 1, s3, s2, asym))
    # cónico espiral: el diente sigue la espiral de ángulo β en las dos ruedas, con el mismo θ(s)
    for prm in (dict(gear_type='spiral_bevel', helix_deg=35), dict(gear_type='spiral_bevel', helix_deg=30,
                teeth1=10, teeth2=40, face_width=8, left_handed=True)):
        q_, errs, warns, summ = check_params(prm)
        print('---', prm)
        print(summ)
        for e in errs:
            print('  ✖', e)
        for w in warns:
            print('  ⚠', w)
        expect(not errs, 'espiral: errores %r' % errs)
        R, sm = q_['R'], q_['s_mean']
        for i in (0, 1):
            # la generatriz común girada a s = sm·(1 ± h): el diente forma β con la generatriz
            h = 1e-5
            pts = [_rotate(_mul(s_, q_['element']), q_['axes'][i][1], bevel_twist(q_, i, s_ / R))
                   for s_ in (sm * (1 - h), sm * (1 + h))]
            d = tuple(b - a for a, b in zip(*pts))
            ang = math.degrees(math.atan2(abs(d[0]), _dot(d, q_['element'])))
            expect(abs(ang - prm['helix_deg']) < 1e-3, 'espiral rueda %d: ángulo %.4f°' % (i + 1, ang))
            # sentido: con hand = 1, hacia fuera el diente va hacia +X (horario visto desde el vértice en la 1)
            expect((d[0] > 0) == (q_['hand'] > 0), 'espiral rueda %d: sentido al revés' % (i + 1))
        # el mismo arco en el primitivo de las dos ruedas (las dos ruedan sobre la misma rueda plana)
        for k in (0.75, 0.9, 1.05):
            u = [k * R * math.sin(q_['delta'][i]) * bevel_twist(q_, i, k) for i in (0, 1)]
            expect(abs(u[0] - u[1]) < 1e-9, 'espiral: las ruedas no casan a k=%.2f (%.6f, %.6f)' % (k, u[0], u[1]))
    print('\n'.join('✖ ' + f for f in fails) or 'autopruebas: bien')
    raise SystemExit(1 if fails else 0)
