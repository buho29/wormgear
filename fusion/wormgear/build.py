# Crea el sinfín y la rueda lisa en el diseño activo de Fusion.
# - Sinfín: perfil axial trapezoidal barrido por una hélice (con una segunda hélice de raíl para que no se tuerza),
#   unido al núcleo y recortado con la silueta de geometry.worm_outline (chaflanes de 45° y tramos lisos)
#   (cuerpo de un base feature). A izquierdas, el simétrico (x -> -x).
# - Rueda: disco en bruto con garganta, N perfiles calculados del hueco (geometry.gap_profile), solevación,
#   patrón circular y corte.
# - Taladros: boceto con geometry.bore_outline y extrusión de corte a través de todo (editable).
# Todo queda en un grupo de la línea de tiempo.
# En un diseño de ensamblaje cada pieza va en su componente (con junta de giro); en uno de pieza, como cuerpos.
# Progreso: build(..., on_step=f) avisa con f(fracción, texto) antes de cada etapa; este módulo no sabe quién escucha.
import math
import adsk.core
import adsk.fusion

from . import geometry as G
from .i18n import tr

MM = 0.1   # Fusion trabaja en cm
# peso de cada parte en la barra de progreso: segundos medidos con 40 mm de filete y m1.5, 30:1. Es aproximado:
# lo que más pesa del sinfín son sus dos hélices, y crecen mucho con los puntos (3 s con 335, 14 s con 540)
STEP_WEIGHTS = {'worm': 8.6, 'wheel': 5.5, 'joints': 0.4}


def span(on_step, start, end):
    """Aviso de progreso de un tramo: step(f, texto) con f de 0 a 1 llega a on_step como fracción entre start y end.
    Sin on_step no hace nada."""
    def step(f, text=None):
        if on_step:
            on_step(start + (end - start) * f, text)
    return step


def P(x, y, z):
    return adsk.core.Point3D.create(x * MM, y * MM, z * MM)


def V(x, y, z):
    return adsk.core.Vector3D.create(x, y, z)


def _tbm():
    return adsk.fusion.TemporaryBRepManager.get()


def _cyl(p1, r1, p2, r2):
    return _tbm().createCylinderOrCone(P(*p1), r1 * MM, P(*p2), r2 * MM)


def worm_axis_rotation(q, phi):
    """Giro phi (rad) alrededor del eje del sinfín (paralelo a X por (0, A, 0))."""
    m = adsk.core.Matrix3D.create()
    m.setToRotation(phi, V(1, 0, 0), P(0, q['A'], 0))
    return m


def wheel_rotation(theta):
    m = adsk.core.Matrix3D.create()
    m.setToRotation(theta, V(0, 0, 1), P(0, 0, 0))
    return m


# ---------------------------------------------------------------- sinfín

def _thread_body(comp, q, extra, tip, length, step=span(None, 0, 1)):
    """Barre un filete y devuelve una copia temporal (borra los bocetos y el barrido)."""
    lead = q['lead']
    h = q['hand']   # a izquierdas, x -> -x
    # hélice con el centro del filete en x = lead·(t-π)/2π; empieza en t = 2π·k0 (perfil en el plano z = 0)
    k0 = math.floor(-length / 2 / lead + 0.5)
    t0 = 2 * math.pi * k0
    t1 = 2 * math.pi * (length / 2 / lead + 0.5) + 0.2
    n = int((t1 - t0) / (2 * math.pi) * 32) + 2
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.isComputeDeferred = True

    def helix(r):
        pts = adsk.core.ObjectCollection.create()
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n
            pts.add(P(h * lead * (t - math.pi) / (2 * math.pi), q['A'] + r * math.cos(t), r * math.sin(t)))
        return sk.sketchCurves.sketchFittedSplines.add(pts)

    step(0.0, tr('Sinfín: dibujando la hélice (1 de 2)…'))
    path_curve = helix(q['R1'])
    step(0.4, tr('Sinfín: dibujando la hélice (2 de 2)…'))
    rail_curve = helix(tip)          # guía por el centro de la cresta
    sk.isComputeDeferred = False
    # perfil axial: trapecio de flancos rectos, recto por debajo del fondo para meterse en el núcleo sin cerrarse
    xc = lead * (t0 - math.pi) / (2 * math.pi)
    r_in = q['r_root'] - 0.4
    w_root = G.hw(q, q['r_root'], extra)
    w_tip = G.hw(q, tip, extra)
    corners = [(xc - w_root, r_in), (xc + w_root, r_in), (xc + w_root, q['r_root']), (xc + w_tip, tip),
               (xc - w_tip, tip), (xc - w_root, q['r_root'])]
    sk2 = comp.sketches.add(comp.xYConstructionPlane)
    lines = sk2.sketchCurves.sketchLines
    for i in range(len(corners)):
        x0, r0 = corners[i]
        x1, r1 = corners[(i + 1) % len(corners)]
        lines.addByTwoPoints(P(h * x0, q['A'] + r0, 0), P(h * x1, q['A'] + r1, 0))
    si = comp.features.sweepFeatures.createInput(sk2.profiles.item(0), comp.features.createPath(path_curve, False),
                                                 adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    si.guideRail = comp.features.createPath(rail_curve, False)
    si.profileScaling = adsk.fusion.SweepProfileScalingOptions.SweepProfileNoScalingOption
    step(0.8, tr('Sinfín: barriendo el filete…'))
    sw = comp.features.sweepFeatures.add(si)
    tb = _tbm().copy(sw.bodies.item(0))
    sw.deleteMe()
    sk2.deleteMe()
    sk.deleteMe()
    return tb


def worm_solid(comp, q, step=span(None, 0, 1)):
    """Sinfín como cuerpo temporal, sin taladro."""
    tbm = _tbm()
    L = q['worm_length'] / 2
    A = q['A']
    # solo donde hay filete: en los tramos lisos la silueta queda por debajo del fondo y se recortaría entero
    thread = _thread_body(comp, q, 0.0, q['r_tip'], 2 * q['thread_half'] + 2 * q['lead'], span(step, 0.0, 0.95))
    step(0.95, tr('Sinfín: uniendo el filete al núcleo…'))
    for s in range(1, q['starts']):
        other = tbm.copy(thread)
        tbm.transform(other, worm_axis_rotation(q, 2 * math.pi * s / q['starts']))
        tbm.booleanOperation(thread, other, adsk.fusion.BooleanTypes.UnionBooleanType)
    core = _cyl((-L, A, 0), q['r_root'], (L, A, 0), q['r_root'])
    tbm.booleanOperation(thread, core, adsk.fusion.BooleanTypes.UnionBooleanType)
    # recorte: sólido de revolución de la silueta (un tronco de cono por tramo)
    step(0.97, tr('Sinfín: recortando la silueta…'))
    env = None
    pts = G.worm_outline(q)
    for (x0, r0), (x1, r1) in zip(pts, pts[1:]):
        seg = _cyl((x0, A, 0), r0, (x1, A, 0), r1)
        if env is None:
            env = seg
        else:
            tbm.booleanOperation(env, seg, adsk.fusion.BooleanTypes.UnionBooleanType)
    tbm.booleanOperation(thread, env, adsk.fusion.BooleanTypes.IntersectionBooleanType)
    return thread


def _cut_bore(comp, body, outline, plane, to_model, length, name):
    """Taladra el cuerpo con un boceto del contorno (geometry.bore_outline) en el plano dado y una extrusión de
    corte simétrica. to_model(u, v) da el punto del mundo (mm) de cada punto del contorno. Devuelve el cuerpo."""
    if not outline:
        return body
    sk = comp.sketches.add(plane)
    sk.name = name

    def sp(uv):
        return sk.modelToSketchSpace(P(*to_model(*uv)))
    for item in outline:
        if item[0] == 'circle':
            sk.sketchCurves.sketchCircles.addByCenterRadius(sp((0.0, 0.0)), item[1] * MM)
        elif item[0] == 'line':
            sk.sketchCurves.sketchLines.addByTwoPoints(sp(item[1]), sp(item[2]))
        else:
            sk.sketchCurves.sketchArcs.addByThreePoints(sp(item[1]), sp(item[2]), sp(item[3]))
    sk.isVisible = False
    if sk.profiles.count != 1:
        raise RuntimeError(tr('El contorno de "%s" no ha salido cerrado (%d perfiles).') % (name, sk.profiles.count))
    ei = comp.features.extrudeFeatures.createInput(sk.profiles.item(0), adsk.fusion.FeatureOperations.CutFeatureOperation)
    ei.setSymmetricExtent(adsk.core.ValueInput.createByReal(length * MM), True)
    ei.participantBodies = [body]
    ext = comp.features.extrudeFeatures.add(ei)
    ext.name = name
    return ext.bodies.item(0) if ext.bodies.count else body


def build_worm(comp, q, log, step=span(None, 0, 1)):
    tb = worm_solid(comp, q, span(step, 0.0, 0.97))
    step(0.97, tr('Sinfín: creando el cuerpo…'))
    bf = comp.features.baseFeatures.add()
    bf.name = tr('Sinfín')
    bf.startEdit()
    comp.bRepBodies.add(tb, bf)
    bf.finishEdit()
    body = bf.bodies.item(0)
    # taladro a lo largo del eje (X por y = A): boceto en el plano YZ, con u -> y, v -> z
    step(0.98, tr('Sinfín: haciendo el taladro…'))
    body = _cut_bore(comp, body, G.bores(q)[0], comp.yZConstructionPlane, lambda u, v: (0.0, q['A'] + u, v),
                     q['worm_length'] + 2, tr('Taladro del sinfín'))
    body.name = tr('Sinfín')
    log.append(tr('Sinfín: %d caras, %.0f mm³') % (body.faces.count, body.volume * 1000))
    return body


# ---------------------------------------------------------------- rueda

def build_wheel(comp, q, log, step=span(None, 0, 1)):
    step(0.0, tr('Rueda: preparando el disco…'))
    tbm = _tbm()
    W = q['wheel_width'] / 2
    blank = _cyl((0, 0, -W), q['rim'], (0, 0, W), q['rim'])
    tbm.booleanOperation(blank, tbm.createTorus(P(0, 0, 0), V(0, 0, 1), q['A'] * MM, q['throat'] * MM),
                         adsk.fusion.BooleanTypes.DifferenceBooleanType)
    if q['chamfer_z'] is not None:
        # chaflán de 45° en las caras: entre ±chamfer_z se deja todo; fuera, un cono que baja 45° hacia la cara
        zc, rc = q['chamfer_z'], q['chamfer_r']
        big = q['rim'] + 5
        keep = _cyl((0, 0, -zc), big, (0, 0, zc), big)
        for sgn in (1, -1):
            cone = _cyl((0, 0, sgn * zc), rc, (0, 0, sgn * (W + 1)), rc - (W + 1 - zc))
            tbm.booleanOperation(keep, cone, adsk.fusion.BooleanTypes.UnionBooleanType)
        tbm.booleanOperation(blank, keep, adsk.fusion.BooleanTypes.IntersectionBooleanType)
    bf = comp.features.baseFeatures.add()
    bf.name = tr('Rueda en bruto')
    bf.startEdit()
    comp.bRepBodies.add(blank, bf)
    bf.finishEdit()
    blank_body = bf.bodies.item(0)

    # un boceto por sección con el perfil cerrado del hueco de un diente (centrado en +Y)
    sketches = []
    sections = span(step, 0.07, 0.4)
    for i, c in enumerate(q['section_z']):
        sections(i / len(q['section_z']), tr('Rueda: perfil %d de %d…') % (i + 1, len(q['section_z'])))
        pin = comp.constructionPlanes.createInput()
        pin.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(c * MM))
        pl = comp.constructionPlanes.add(pin)
        pl.isLightBulbOn = False
        sk = comp.sketches.add(pl)
        sk.name = tr('Hueco z=%+.2f') % c
        sk.isComputeDeferred = True
        left, right, rr, ro = G.gap_profile(q, c)

        def sp(pt):
            return sk.modelToSketchSpace(P(pt[0], pt[1], c))

        def spline(pts):
            oc = adsk.core.ObjectCollection.create()
            for pt in pts:
                oc.add(sp(pt))
            return sk.sketchCurves.sketchFittedSplines.add(oc)

        sl = spline(left)                    # fondo -> fuera
        sr = spline(list(reversed(right)))   # fuera -> fondo
        a_out = (G.angle_from_y(left[-1]) + G.angle_from_y(right[-1])) / 2
        a_root = (G.angle_from_y(left[0]) + G.angle_from_y(right[0])) / 2
        arcs = sk.sketchCurves.sketchArcs
        arcs.addByThreePoints(sl.endSketchPoint, sp((ro * math.sin(a_out), ro * math.cos(a_out))), sr.startSketchPoint)
        arcs.addByThreePoints(sr.endSketchPoint, sp((rr * math.sin(a_root), rr * math.cos(a_root))), sl.startSketchPoint)
        sk.isComputeDeferred = False
        sk.isVisible = False
        if sk.profiles.count != 1:
            raise RuntimeError(tr('El perfil del hueco en z=%.2f no ha salido cerrado (%d perfiles).') % (c, sk.profiles.count))
        sketches.append(sk)

    step(0.4, tr('Rueda: solevando dientes…'))
    li = comp.features.loftFeatures.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    for sk in sketches:
        li.loftSections.add(sk.profiles.item(0))
    li.isSolid = True
    loft = comp.features.loftFeatures.add(li)
    loft.name = tr('Hueco del diente')
    cutter = loft.bodies.item(0)

    step(0.65, tr('Rueda: repitiendo los huecos…'))
    oc = adsk.core.ObjectCollection.create()
    oc.add(cutter)
    pin = comp.features.circularPatternFeatures.createInput(oc, comp.zConstructionAxis)
    pin.quantity = adsk.core.ValueInput.createByReal(q['teeth'])
    pin.totalAngle = adsk.core.ValueInput.createByString('360 deg')
    pat = comp.features.circularPatternFeatures.add(pin)
    pat.name = tr('Huecos')
    step(0.67, tr('Rueda: tallando los dientes…'))
    tools = adsk.core.ObjectCollection.create()
    tools.add(cutter)
    for b in pat.bodies:
        if b != cutter:
            tools.add(b)
    ci = comp.features.combineFeatures.createInput(blank_body, tools)
    ci.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
    ci.isKeepToolBodies = False
    cut = comp.features.combineFeatures.add(ci)
    cut.name = tr('Tallar rueda')
    body = cut.bodies.item(0)
    step(0.93, tr('Rueda: haciendo el taladro…'))
    body = _cut_bore(comp, body, G.bores(q)[1], comp.xYConstructionPlane, lambda u, v: (u, v, 0.0),
                     q['wheel_width'] + 2, tr('Taladro de la rueda'))
    body.name = tr('Rueda')
    log.append(tr('Rueda: %d caras (%.1f por diente), %.0f mm³') % (body.faces.count, body.faces.count / q['teeth'], body.volume * 1000))
    return body


# ---------------------------------------------------------------- juntas (ensamblaje e híbrido)

def axis_line(comp, name, p0, p1):
    """Línea de construcción de p0 a p1 (mm) en un boceto oculto del plano XY (puede salirse del plano)."""
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = name
    ln = sk.sketchCurves.sketchLines.addByTwoPoints(P(*p0), P(*p1))
    ln.isConstruction = True
    sk.isVisible = False
    return ln


def _axis_line(comp, which, q):
    """Línea de boceto sobre el eje de la rueda ('wheel', +Z) o del sinfín ('worm', +X por y = A)."""
    if which == 'wheel':
        h = q['wheel_width'] / 2
        return axis_line(comp, tr('Eje rueda'), (0, 0, -h), (0, 0, h))
    h = q['worm_length'] / 2
    return axis_line(comp, tr('Eje sinfín'), (-h, q['A'], 0), (h, q['A'], 0))


def revolute_joints(root, axes_name, parts, log):
    """Junta de giro de cada pieza respecto a un componente fijo (axes_name) con las líneas de los ejes.
    parts = {clave: (occ, comp, nombre de la pieza, nombre de la junta, línea(comp))}, donde línea(comp) dibuja
    el eje en ese componente. Devuelve {clave: junta}."""
    occ_axes = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ_axes.component.name = axes_name
    occ_axes.isGrounded = True
    joints = {}
    for key, (occ, comp, name, joint_name, line) in parts.items():
        # en los diseños híbridos/de ensamblaje un componente nuevo puede quedar "fijado al principal":
        # entonces la junta no lo mueve
        for attr, value in (('isGroundToParent', False), ('isGrounded', False)):
            try:
                setattr(occ, attr, value)
            except Exception:
                pass
        try:
            fixed = line(occ_axes.component).createForAssemblyContext(occ_axes)
            moving = line(comp).createForAssemblyContext(occ)
            ji = root.joints.createInput(
                adsk.fusion.JointGeometry.createByCurve(moving, adsk.fusion.JointKeyPointTypes.MiddleKeyPoint),
                adsk.fusion.JointGeometry.createByCurve(fixed, adsk.fusion.JointKeyPointTypes.MiddleKeyPoint))
            # eje de giro explícito = la línea del eje (con X/Y/Z de la junta Fusion gira alrededor de otro eje)
            ji.setAsRevoluteJointMotion(adsk.fusion.JointDirections.CustomJointDirection, fixed)
            j = root.joints.add(ji)
            j.name = joint_name
            joints[key] = j
        except Exception as e:
            log.append(tr('%s: no se pudo crear la junta de giro (%s).') % (name, str(e).splitlines()[0]))
    return joints


def _joints(root, q, tag, parts, log):
    """Junta de giro de cada pieza respecto a un componente fijo "Ejes" (con las líneas de los dos ejes),
    y enlace de movimiento con la relación si están las dos. parts = {'worm': (occ, comp), 'wheel': (...)}."""
    items = {}
    for which, (occ, comp) in parts.items():
        items[which] = (occ, comp, tr('rueda') if which == 'wheel' else tr('sinfín'),
                        tr('Giro rueda') if which == 'wheel' else tr('Giro sinfín'),
                        lambda c, which=which: _axis_line(c, which, q))
    joints = revolute_joints(root, tr('Ejes %s') % tag, items, log)
    if len(joints) == 2:
        try:
            # una vuelta del sinfín (giro + alrededor de +X) = entradas/dientes de vuelta de la rueda (+ alrededor de +Z)
            mi = root.motionLinks.createInput(joints['worm'], joints['wheel'])
            mi.valueOne = adsk.core.ValueInput.createByString('360 deg')
            mi.valueTwo = adsk.core.ValueInput.createByString('%.6f deg' % (360.0 * q['starts'] / q['teeth']))
            mi.isReversed = q['hand'] < 0   # a izquierdas la rueda gira al revés
            ml = root.motionLinks.add(mi)
            ml.name = tr('Sinfín %s') % tag
            log.append(tr('Juntas de giro y enlace de movimiento creados: arrastra el sinfín y gira la rueda.'))
        except Exception as e:
            log.append(tr('No se pudo crear el enlace de movimiento (%s): créalo a mano, 360° del sinfín = %.4f° de la rueda.')
                       % (str(e).splitlines()[0], 360.0 * q['starts'] / q['teeth']))
    return joints


# ---------------------------------------------------------------- todo

def build(design, prm, what='both', on_step=None):
    """Genera lo pedido (both / worm / wheel). Devuelve (q, cuerpo sinfín, cuerpo rueda, log).
    on_step(fracción, texto), si se da, avisa antes de cada etapa; la fracción va de 0 a 1 con cualquier what."""
    q, errors, warns, summary = G.check_params(prm)
    if errors:
        raise ValueError('\n'.join(errors))
    log = []
    root = design.rootComponent
    tl = design.timeline
    start = tl.count
    tag = 'm%g %d:%d%s' % (q['module'], q['teeth'], q['starts'], tr(' izq') if q['hand'] < 0 else '')

    # los diseños "de pieza" no admiten componentes: ahí van como cuerpos del raíz.
    # Se mira antes de intentarlo, porque un addNewComponent fallido deja el error pendiente en la API.
    occ_worm = occ_wheel = None
    comp_worm = comp_wheel = root
    intent = getattr(design, 'designIntent', None)
    if intent == getattr(adsk.fusion.DesignIntentTypes, 'PartDesignIntentType', -1):
        log.append(tr('Diseño de pieza: sinfín y rueda van como cuerpos (sin componentes ni juntas).'))
    else:
        if what in ('both', 'worm'):
            occ_worm = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            comp_worm = occ_worm.component
            comp_worm.name = tr('Sinfín %s') % tag
        if what in ('both', 'wheel'):
            occ_wheel = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            comp_wheel = occ_wheel.component
            comp_wheel.name = tr('Rueda %s') % tag

    # lo que no se genera no pesa: la barra va de principio a fin con cualquier what
    cost_worm = STEP_WEIGHTS['worm'] if what in ('both', 'worm') else 0.0
    cost_wheel = STEP_WEIGHTS['wheel'] if what in ('both', 'wheel') else 0.0
    cost_joints = STEP_WEIGHTS['joints'] if occ_worm is not None or occ_wheel is not None else 0.0
    total = cost_worm + cost_wheel + cost_joints
    end_worm = cost_worm / total
    end_wheel = (cost_worm + cost_wheel) / total

    worm = build_worm(comp_worm, q, log, span(on_step, 0.0, end_worm)) if cost_worm else None
    wheel = build_wheel(comp_wheel, q, log, span(on_step, end_worm, end_wheel)) if cost_wheel else None

    span(on_step, 0.0, 1.0)(end_wheel, tr('Creando las juntas…') if cost_joints else tr('Terminando…'))
    parts = {}
    if occ_worm is not None:
        parts['worm'] = (occ_worm, comp_worm)
    if occ_wheel is not None:
        parts['wheel'] = (occ_wheel, comp_wheel)
    joints = _joints(root, q, tag, parts, log) if parts else {}
    try:
        if tl.count - 1 > start:
            grp = tl.timelineGroups.add(start, tl.count - 1)
            grp.name = tr('Sinfín y rueda %s') % tag
    except Exception as e:
        log.append(tr('No se pudo agrupar la línea de tiempo (%s).') % str(e).splitlines()[0])
    build.last_joints = joints
    return q, worm, wheel, log
