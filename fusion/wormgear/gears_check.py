# Comprobación del engrane de la pareja con cuerpos temporales (no toca el diseño), como check.py con el sinfín:
# - interferencia en varias fases de un paso de diente: la rueda 1 gira θ y la 2, θ·z1/z2 (con el signo de
#   gears.turn_sign), cada una alrededor de su eje;
# - juego: cuánto gira la rueda 1, con la 2 quieta, hasta tocar por cada lado.
# Solo se mira la zona donde pueden tocar (gears.check_zone): las dos ruedas se recortan a ella una vez, con margen
# para el giro de un paso.
import math
import adsk.core
import adsk.fusion

from .build import MM, P, V, span
from .check import TOL, _vol
from .i18n import tr


def _rotation(axis, angle):
    p, d = axis
    m = adsk.core.Matrix3D.create()
    m.setToRotation(angle, V(*d), P(*p))
    return m


def check(q, body1, body2, phases=8, on_step=None):
    """on_step(fracción, texto), si se da, avisa antes de cada etapa y de cada medida."""
    step = span(on_step, 0.0, 1.0)
    bisections = 12
    total = 1 + phases + 2 * (1 + bisections)
    step(0.0, tr('Comprobando interferencias: preparando…'))
    tbm = adsk.fusion.TemporaryBRepManager.get()
    I = adsk.fusion.BooleanTypes.IntersectionBooleanType
    c, d1, d2, l1, l2, l3 = q['check_zone']
    zone = tbm.createBox(adsk.core.OrientedBoundingBox3D.create(P(*c), V(*d1), V(*d2), l1 * MM, l2 * MM, l3 * MM))
    parts = []
    for b in (body1, body2):
        z = tbm.copy(zone)
        tbm.booleanOperation(z, tbm.copy(b), I)
        parts.append(z)
    ax1, ax2 = q['axes']
    ratio = q['turn_sign'] * q['teeth'][0] / q['teeth'][1]

    def overlap(theta, extra=0.0):
        # si Fusion no sabe cortar o medir (contacto casi tangente), se repite con un giro mínimo
        for eps in (0.0, 1e-6, -1e-6, 1e-5, -1e-5):
            a = tbm.copy(parts[0])
            tbm.transform(a, _rotation(ax1, theta + eps + extra))
            b = tbm.copy(parts[1])
            tbm.transform(b, _rotation(ax2, (theta + eps) * ratio))
            try:
                tbm.booleanOperation(a, b, I)
            except RuntimeError:
                continue
            v = _vol(a)
            if v is not None:
                return v
        return float('inf')   # no se puede medir: se cuenta como contacto

    pitch = 2 * math.pi / q['teeth'][0]
    vols = []
    for k in range(phases):
        step((1 + k) / total, tr('Comprobando interferencias: fase %d de %d…') % (k + 1, phases))
        vols.append(overlap(pitch * k / phases))

    r1 = q['pitch_radius']

    def first_contact(sign, done):
        step((1 + done) / total, tr('Comprobando el juego…'))
        hi = 2 * q['backlash'] / r1 + math.radians(2)
        if overlap(0, sign * hi) <= TOL:
            return None
        lo = 0.0
        for i in range(bisections):
            step((2 + done + i) / total)
            mid = (lo + hi) / 2
            if overlap(0, sign * mid) > TOL:
                hi = mid
            else:
                lo = mid
        return math.degrees((lo + hi) / 2)

    pos, neg = first_contact(+1, phases), first_contact(-1, phases + 1 + bisections)
    play_mm = None if pos is None or neg is None else math.radians(pos + neg) * r1
    return dict(overlaps=vols, max_overlap=max(vols), play_pos_deg=pos, play_neg_deg=neg, play_mm=play_mm)


def report(res, q):
    ok = res['max_overlap'] <= TOL
    lines = [tr('Interferencia en %d fases de un diente: %s (máx. %.4f mm³)')
             % (len(res['overlaps']), tr('ninguna') if ok else tr('SÍ'), res['max_overlap'])]
    if res['play_mm'] is None:
        lines.append(tr('Juego: no he encontrado contacto girando la rueda 1 (¿demasiada holgura?).'))
    else:
        lines.append(tr('Juego: la rueda 1 gira +%.2f° / -%.2f° hasta tocar = %.3f mm en el primitivo (pedido %.3f mm)')
                     % (res['play_pos_deg'], res['play_neg_deg'], res['play_mm'], q['backlash']))
    return ok, '\n'.join(lines)
