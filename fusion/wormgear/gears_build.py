# Crea la pareja de engranajes en el diseño activo de Fusion.
# - Disco en bruto: revolución de la silueta de gears.py (con el chaflán de las cabezas, o los conos de los
#   cónicos) alrededor del eje de la rueda.
# - Hueco de un diente: un boceto por sección con el perfil calculado (gears.gap_profile) y una extrusión
#   (rectos) o una solevación (helicoidales: el perfil girado en cada plano; doble helicoidal: dos solevaciones;
#   cónicos: talón y punta, en planos perpendiculares a la generatriz; espirales: n secciones giradas, en planos
#   por tres puntos; en los dos, el perfil tallado con el movimiento real, gears.bevel_gap_profile). Patrón
#   circular y corte.
# - Taladro: el mismo de la rueda del sinfín (build._cut_bore con geometry.bore_outline).
# Todo queda en un grupo de la línea de tiempo. En un diseño de ensamblaje cada rueda va en su componente, con su
# junta de giro y un enlace de movimiento; en uno de pieza, como cuerpos.
# Progreso: build(..., on_step=f) avisa con f(fracción, texto) antes de cada etapa.
import math
import adsk.core
import adsk.fusion

from . import gears as GR
from .build import MM, P, span, _cut_bore, axis_line, revolute_joints
from .i18n import tr

STEP_WEIGHTS = {'gear': 5.0, 'joints': 0.4}


def _value(x_mm):
    return adsk.core.ValueInput.createByReal(x_mm * MM)


def _blank(comp, name, outline, to_world):
    """Revoluciona la silueta [(s, ρ)] (empieza y acaba en el eje) alrededor del eje. to_world(s, ρ) da el
    punto del plano YZ (mm). Devuelve el cuerpo."""
    sk = comp.sketches.add(comp.yZConstructionPlane)
    sk.name = name
    lines = sk.sketchCurves.sketchLines
    pts = [sk.modelToSketchSpace(P(*to_world(s, r))) for s, r in outline]
    first = prev = None
    axis = None
    for i in range(len(pts)):
        a = prev.endSketchPoint if prev else pts[i]
        b = first.startSketchPoint if i == len(pts) - 1 else pts[i + 1]
        ln = lines.addByTwoPoints(a, b)
        if outline[i][1] == 0.0 and outline[(i + 1) % len(outline)][1] == 0.0:
            axis = ln
        first = first or ln
        prev = ln
    sk.isVisible = False
    if sk.profiles.count != 1 or axis is None:
        raise RuntimeError(tr('El contorno de "%s" no ha salido cerrado (%d perfiles).') % (name, sk.profiles.count))
    ri = comp.features.revolveFeatures.createInput(sk.profiles.item(0), axis,
                                                   adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ri.setAngleExtent(False, adsk.core.ValueInput.createByString('360 deg'))
    rev = comp.features.revolveFeatures.add(ri)
    rev.name = name
    return rev.bodies.item(0)


def _section(comp, plane, name, gap, to_world):
    """Boceto cerrado del hueco (gears.gap_profile) en el plano; to_world((x, y)) da el punto del mundo (mm)."""
    left, right, rr, ro = gap
    sk = comp.sketches.add(plane)
    sk.name = name
    sk.isComputeDeferred = True

    def sp(pt):
        # los puntos están en el plano, pero Fusion los devuelve con z de hasta 0.01 mm (planos lejos del origen
        # en los cónicos) y entonces el boceto no da perfil: se aplastan sobre el plano
        p = sk.modelToSketchSpace(P(*to_world(pt)))
        p.z = 0.0
        return p

    def spline(pts):
        oc = adsk.core.ObjectCollection.create()
        for pt in pts:
            oc.add(sp(pt))
        return sk.sketchCurves.sketchFittedSplines.add(oc)

    sl = spline(left)                    # fondo -> fuera
    sr = spline(list(reversed(right)))   # fuera -> fondo
    arcs = sk.sketchCurves.sketchArcs

    def close(a, mid, b):
        # en las ruedas grandes de los cónicos el fondo es casi recto (0.1 mm de ancho con radio de 700 mm) y
        # Fusion no acepta el arco por tres puntos casi alineados: ahí, una recta (la flecha es < 0.001 mm)
        pa, pb, pm = a.geometry, b.geometry, sp(mid)
        cx, cy = pb.x - pa.x, pb.y - pa.y
        chord = math.hypot(cx, cy)
        sag = abs(cx * (pm.y - pa.y) - cy * (pm.x - pa.x)) / chord if chord > 0 else 0.0
        if sag / MM < 1e-3:
            sk.sketchCurves.sketchLines.addByTwoPoints(a, b)
        else:
            arcs.addByThreePoints(a, pm, b)
    close(sl.endSketchPoint, (0.0, ro), sr.startSketchPoint)   # el hueco es simétrico
    close(sr.endSketchPoint, (0.0, rr), sl.startSketchPoint)
    sk.isComputeDeferred = False
    sk.isVisible = False
    if sk.profiles.count != 1:
        raise RuntimeError(tr('El contorno de "%s" no ha salido cerrado (%d perfiles).') % (name, sk.profiles.count))
    return sk


def _offset_plane(comp, base, offset_mm):
    pin = comp.constructionPlanes.createInput()
    pin.setByOffset(base, _value(offset_mm))
    pl = comp.constructionPlanes.add(pin)
    pl.isLightBulbOn = False
    return pl


def _loft(comp, sketches, name):
    li = comp.features.loftFeatures.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    for sk in sketches:
        li.loftSections.add(sk.profiles.item(0))
    li.isSolid = True
    loft = comp.features.loftFeatures.add(li)
    loft.name = name
    return loft.bodies.item(0)


def _parallel_cutters(comp, q, i, gap, step):
    """Cuerpos del hueco de un diente de una rueda paralela."""
    if not q['helical']:
        step(0.0, tr('Rueda %d: perfil del hueco…') % (i + 1))
        sk = _section(comp, comp.xYConstructionPlane, tr('Hueco'), gap, lambda pt: GR.place(q, i, pt, 0.0))
        ei = comp.features.extrudeFeatures.createInput(sk.profiles.item(0),
                                                       adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        ei.setSymmetricExtent(_value(q['widths'][i] + 2), True)
        ext = comp.features.extrudeFeatures.add(ei)
        ext.name = tr('Hueco del diente')
        return [ext.bodies.item(0)]
    groups = GR.section_groups(q, i)
    total = sum(len(g) for g in groups)
    done = 0
    bodies = []
    for zs in groups:
        sketches = []
        for z in zs:
            step(0.8 * done / total, tr('Rueda %d: perfil %d de %d…') % (i + 1, done + 1, total))
            done += 1
            pl = comp.xYConstructionPlane if abs(z) < 1e-9 else _offset_plane(comp, comp.xYConstructionPlane, z)
            sketches.append(_section(comp, pl, tr('Hueco z=%+.2f') % z, gap,
                                     lambda pt, z=z: GR.place(q, i, pt, z)))
        step(0.8, tr('Rueda %d: solevando el hueco…') % (i + 1))
        bodies.append(_loft(comp, sketches, tr('Hueco del diente')))
    return bodies


def _bevel_base_plane(comp, q):
    """Plano por el eje X (por el origen) perpendicular a la generatriz común. Devuelve (plano, signo): el signo
    dice si su normal va como la generatriz (+1) o al revés (-1)."""
    e = q['element']
    d1 = q['delta'][0]
    for angle in (d1, -d1, math.pi - d1, d1 - math.pi):
        pin = comp.constructionPlanes.createInput()
        pin.setByAngle(comp.xConstructionAxis, adsk.core.ValueInput.createByReal(angle), comp.xYConstructionPlane)
        pl = comp.constructionPlanes.add(pin)
        n = pl.geometry.normal
        dot = n.x * e[0] + n.y * e[1] + n.z * e[2]
        if abs(abs(dot) - 1) < 1e-6:
            pl.isLightBulbOn = False
            return pl, (1 if dot > 0 else -1)
        pl.deleteMe()
    raise RuntimeError('no se pudo crear el plano perpendicular a la generatriz')


def _bevel_plane(comp, base, sign, q, dist):
    """Plano perpendicular a la generatriz a la distancia dist (mm) del vértice."""
    e, apex = q['element'], q['apex']
    target = dist + sum(a * b for a, b in zip(e, apex))   # e·P = dist + e·vértice
    pl = _offset_plane(comp, base, sign * target)
    o = pl.geometry.origin
    got = (o.x * e[0] + o.y * e[1] + o.z * e[2]) / MM
    if abs(got - target) > 1e-4:   # Fusion ha desplazado al otro lado
        pl.deleteMe()
        pl = _offset_plane(comp, base, -sign * target)
    return pl


def _three_point_planes(comp, q, i, ks):
    """Planos de las secciones giradas del cónico espiral, cada uno por tres puntos de su sección (puntos de un
    boceto auxiliar oculto)."""
    g = q['gears'][i]
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = tr('Puntos de las secciones')
    planes = []
    for k in ks:
        pts = [sk.sketchPoints.add(sk.modelToSketchSpace(P(*GR.bevel_point(q, i, pt, k))))
               for pt in ((0.0, g['r']), (3.0, g['r']), (0.0, g['r'] + 3.0))]
        pin = comp.constructionPlanes.createInput()
        pin.setByThreePoints(*pts)
        pl = comp.constructionPlanes.add(pin)
        pl.isLightBulbOn = False
        planes.append(pl)
    sk.isVisible = False
    return planes


def _bevel_cutters(comp, q, i, gap, step):
    """Hueco de un diente del cónico i: solevación entre secciones perpendiculares a la generatriz (el perfil del
    talón a escala hacia el vértice). En el recto, punta y talón; en el espiral, n secciones giradas lo que manda
    la espiral. Los de la rueda 2 se giran medio paso después."""
    ks = GR.bevel_section_ks(q, i)
    if q['spiral']:
        planes = _three_point_planes(comp, q, i, ks)
    else:
        base, sign = _bevel_base_plane(comp, q)
        planes = [_bevel_plane(comp, base, sign, q, k * q['R']) for k in ks]
    sketches = []
    for n, (k, pl) in enumerate(zip(ks, planes)):
        step(0.8 * n / len(ks), tr('Rueda %d: perfil %d de %d…') % (i + 1, n + 1, len(ks)))
        sketches.append(_section(comp, pl, tr('Hueco k=%.3f') % k, gap,
                                 lambda pt, k=k: GR.bevel_point(q, i, pt, k)))
    step(0.8, tr('Rueda %d: solevando el hueco…') % (i + 1))
    body = _loft(comp, sketches, tr('Hueco del diente'))
    if i == 1:
        oc = adsk.core.ObjectCollection.create()
        oc.add(body)
        m = adsk.core.Matrix3D.create()
        p, d = q['axes'][1]
        m.setToRotation(q['gear2_turn'], adsk.core.Vector3D.create(*d), P(*p))
        mi = comp.features.moveFeatures.createInput2(oc)
        mi.defineAsFreeMove(m)
        mv = comp.features.moveFeatures.add(mi)
        mv.name = tr('Medio paso')
        body = mv.bodies.item(0) if mv.bodies.count else body
    return [body]


def _cut_gaps(comp, blank, cutters, axis, count, step):
    step(0.0, tr('Rueda: repitiendo los huecos…'))
    oc = adsk.core.ObjectCollection.create()
    for c in cutters:
        oc.add(c)
    pin = comp.features.circularPatternFeatures.createInput(oc, axis)
    pin.quantity = adsk.core.ValueInput.createByReal(count)
    pin.totalAngle = adsk.core.ValueInput.createByString('360 deg')
    pat = comp.features.circularPatternFeatures.add(pin)
    pat.name = tr('Huecos')
    step(0.1, tr('Rueda: tallando los dientes…'))
    tools = adsk.core.ObjectCollection.create()
    for c in cutters:
        tools.add(c)
    for b in pat.bodies:
        if all(b != c for c in cutters):
            tools.add(b)
    ci = comp.features.combineFeatures.createInput(blank, tools)
    ci.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
    ci.isKeepToolBodies = False
    cut = comp.features.combineFeatures.add(ci)
    cut.name = tr('Tallar rueda')
    return cut.bodies.item(0)


def gear_axis(q, i):
    """Extremos (mm) del eje de la rueda i, en el sentido de q['axes'][i]."""
    p, d = q['axes'][i]
    if q['bevel']:
        bp = q['bevel_parts'][i]
        s0, s1 = bp['s_toe'], bp['s_back']
        if i == 0:   # la rueda 1 está hacia -Z desde el vértice; el eje va hacia +Z
            return (p[0], p[1], p[2] - s1), (p[0], p[1], p[2] - s0)
        return (p[0], p[1] + s0, p[2]), (p[0], p[1] + s1, p[2])
    h = q['widths'][i] / 2
    return (p[0], p[1], -h), (p[0], p[1], h)


def build_gear(comp, q, i, log, step=span(None, 0, 1)):
    name = tr('Rueda %d') % (i + 1)
    g = q['gears'][i]
    step(0.0, tr('Rueda %d: preparando el disco…') % (i + 1))
    p0, p1 = gear_axis(q, i)
    axis = axis_line(comp, tr('Eje rueda %d') % (i + 1), p0, p1)
    if q['bevel']:
        outline = q['bevel_parts'][i]['poly']
        blank = _blank(comp, tr('Rueda %d en bruto') % (i + 1), outline,
                       lambda s, r: GR.meridian_world(q, i, s, r))
    else:
        blank = _blank(comp, tr('Rueda %d en bruto') % (i + 1), GR.parallel_outline(q, i),
                       lambda s, r: GR.parallel_meridian_world(q, i, s, r))
    gap = GR.bevel_gap_profile(q, i) if q['bevel'] else GR.gap_profile(g)
    cutters_step = span(step, 0.05, 0.6)
    if q['bevel']:
        cutters = _bevel_cutters(comp, q, i, gap, cutters_step)
    else:
        cutters = _parallel_cutters(comp, q, i, gap, cutters_step)
    body = _cut_gaps(comp, blank, cutters, axis, g['teeth'], span(step, 0.6, 0.93))
    step(0.93, tr('Rueda %d: haciendo el taladro…') % (i + 1))
    outline = GR.bores(q)[i]
    if q['bevel'] and i == 1:
        apex = q['apex']
        body = _cut_bore(comp, body, outline, comp.xZConstructionPlane, lambda u, v: (u, 0.0, apex[2] + v),
                         2 * q['bevel_parts'][1]['s_back'] + 2, tr('Taladro de la rueda %d') % (i + 1))
    else:
        c = q['axes'][i][0]
        length = 2 * (p1[2] - p0[2]) + 2 if q['bevel'] else q['widths'][i] + 2
        body = _cut_bore(comp, body, outline, comp.xYConstructionPlane, lambda u, v: (c[0] + u, c[1] + v, 0.0),
                         length, tr('Taladro de la rueda %d') % (i + 1))
    body.name = name
    log.append(tr('Rueda %d: %d caras (%.1f por diente), %.0f mm³') % (
        i + 1, body.faces.count, body.faces.count / g['teeth'], body.volume * 1000))
    return body


def build(design, prm, what='both', on_step=None):
    """Genera lo pedido (both / gear1 / gear2). Devuelve (q, [cuerpo 1, cuerpo 2], log).
    on_step(fracción, texto), si se da, avisa antes de cada etapa; la fracción va de 0 a 1 con cualquier what."""
    q, errors, warns, summary = GR.check_params(prm)
    if errors:
        raise ValueError('\n'.join(errors))
    log = []
    root = design.rootComponent
    tl = design.timeline
    start = tl.count
    tag = GR.tag(q)
    wanted = [what in ('both', 'gear1'), what in ('both', 'gear2')]

    # los diseños "de pieza" no admiten componentes: ahí van como cuerpos del raíz.
    # Se mira antes de intentarlo, porque un addNewComponent fallido deja el error pendiente en la API.
    occs = [None, None]
    comps = [root, root]
    intent = getattr(design, 'designIntent', None)
    if intent == getattr(adsk.fusion.DesignIntentTypes, 'PartDesignIntentType', -1):
        log.append(tr('Diseño de pieza: las ruedas van como cuerpos (sin componentes ni juntas).'))
    else:
        for i in (0, 1):
            if wanted[i]:
                occs[i] = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
                comps[i] = occs[i].component
                comps[i].name = tr('Rueda %d %s') % (i + 1, tag)

    costs = [STEP_WEIGHTS['gear'] if w else 0.0 for w in wanted]
    cost_joints = STEP_WEIGHTS['joints'] if any(o is not None for o in occs) else 0.0
    total = sum(costs) + cost_joints
    bodies = [None, None]
    done = 0.0
    for i in (0, 1):
        if wanted[i]:
            bodies[i] = build_gear(comps[i], q, i, log, span(on_step, done / total, (done + costs[i]) / total))
            done += costs[i]

    span(on_step, 0.0, 1.0)(done / total, tr('Creando las juntas…') if cost_joints else tr('Terminando…'))
    parts = {}
    for i in (0, 1):
        if occs[i] is not None:
            parts[i] = (occs[i], comps[i], tr('rueda %d') % (i + 1), tr('Giro rueda %d') % (i + 1),
                        lambda c, i=i: axis_line(c, tr('Eje rueda %d') % (i + 1), *gear_axis(q, i)))
    joints = revolute_joints(root, tr('Ejes %s') % tag, parts, log) if parts else {}
    if len(joints) == 2:
        ratio = 360.0 * q['teeth'][0] / q['teeth'][1]
        try:
            mi = root.motionLinks.createInput(joints[0], joints[1])
            mi.valueOne = adsk.core.ValueInput.createByString('360 deg')
            mi.valueTwo = adsk.core.ValueInput.createByString('%.6f deg' % ratio)
            mi.isReversed = q['turn_sign'] < 0
            ml = root.motionLinks.add(mi)
            ml.name = tr('Engranajes %s') % tag
            log.append(tr('Juntas de giro y enlace de movimiento creados: arrastra una rueda y gira la otra.'))
        except Exception as e:
            log.append(tr('No se pudo crear el enlace de movimiento (%s): créalo a mano, 360° de la rueda 1 = '
                          '%.4f° de la rueda 2.') % (str(e).splitlines()[0], ratio))
    try:
        if tl.count - 1 > start:
            grp = tl.timelineGroups.add(start, tl.count - 1)
            grp.name = tr('Engranajes %s') % tag
    except Exception as e:
        log.append(tr('No se pudo agrupar la línea de tiempo (%s).') % str(e).splitlines()[0])
    build.last_joints = joints
    return q, bodies, log
