# Comando "Engranajes" (rectos, helicoidales, doble helicoidales y cónicos rectos o espirales): campos del diálogo,
# visibilidad y generación. La matemática está en gears.py, la construcción en gears_build.py y la comprobación
# en gears_check.py.
import os

from . import dialog as D
from . import gears as GR
from . import geometry as G
from . import gears_build as GB
from . import gears_check as GC

# (id del grupo, título, [(parámetro, etiqueta, tipo, mín, máx, paso)]); los textos pasan por tr() al usarlos
GEAR_FIELDS = [
    ('gg_gear', 'Engrane', [
        ('gear_type', 'Tipo', 'gear_type'),
        ('module', 'Módulo', 'len'),
        ('teeth1', 'Dientes de la rueda 1', 'int', 5, 300, 1),
        ('teeth2', 'Dientes de la rueda 2', 'int', 5, 300, 1),
        ('pressure_deg', 'Ángulo de presión', 'ang'),
        ('helix_deg', 'Ángulo de hélice o espiral', 'ang'),
        ('left_handed', 'Rueda 1 a izquierdas', 'bool'),
        ('auto_shift', 'Desplazamiento de perfil automático', 'bool'),
        ('shift1', 'Desplazamiento rueda 1 (× módulo)', 'float', -1.0, 1.5, 0.05),
        ('shift2', 'Desplazamiento rueda 2 (× módulo)', 'float', -1.0, 1.5, 0.05),
        ('addendum_f', 'Cabeza (× módulo)', 'float', 0.3, 1.5, 0.05),
        ('clearance', 'Holgura radial', 'len'),
        ('backlash', 'Holgura entre flancos', 'len'),
        ('face_width', 'Ancho del dentado', 'len'),
        ('tip_chamfer', 'Chaflán en las cabezas (0 = sin)', 'len'),
        ('back_thickness', 'Espesor detrás de los dientes', 'len'),
        ('sections', 'Perfiles de la solevación', 'int', 3, 41, 2),
    ]),
    ('gg_gear1', 'Rueda 1', [
        ('width1', 'Ancho', 'len'),
        ('bore1_shape', 'Taladro', 'bore'),
        ('bore1', 'Ø o entre caras (0 = sin taladro)', 'len'),
        ('bore1_flat', 'Plano en D (al lado opuesto)', 'len'),
    ]),
    ('gg_gear2', 'Rueda 2', [
        ('width2', 'Ancho', 'len'),
        ('bore2_shape', 'Taladro', 'bore'),
        ('bore2', 'Ø o entre caras (0 = sin taladro)', 'len'),
        ('bore2_flat', 'Plano en D (al lado opuesto)', 'len'),
    ]),
]
GEAR_WHAT = [('both', 'Las dos ruedas'), ('gear1', 'Solo la rueda 1'), ('gear2', 'Solo la rueda 2')]
CHECK_SHARE = 0.3   # parte de la barra de progreso para la comprobación del engrane, si se hace


def _choice(inputs, key, items):
    dd = inputs.itemById(key)
    return items[dd.selectedItem.index][0] if dd and dd.selectedItem else None


def _visibility(inputs):
    """Cada tipo muestra solo sus campos; el plano en D, solo con ese taladro; los desplazamientos, solo a mano."""
    kind = _choice(inputs, 'gear_type', GR.GEAR_TYPES)
    helical = kind in ('helical', 'herringbone', 'spiral_bevel')
    bevel = kind in ('bevel', 'spiral_bevel')
    auto = inputs.itemById('auto_shift')
    manual = bool(auto) and not auto.value
    show = dict(helix_deg=helical, left_handed=helical, sections=helical, shift1=manual, shift2=manual and not bevel,
                face_width=bevel, back_thickness=bevel, tip_chamfer=not bevel, width1=not bevel, width2=not bevel)
    for key, visible in show.items():
        inp = inputs.itemById(key)
        if inp:
            inp.isVisible = visible
    for i in (1, 2):
        flat = inputs.itemById('bore%d_flat' % i)
        if flat:
            flat.isVisible = _choice(inputs, 'bore%d_shape' % i, G.BORE_SHAPES) == 'd'


def _generate(design, prm, what, do_check, on_step):
    run_check = do_check and what == 'both'
    build_end = 1.0 - CHECK_SHARE if run_check else 1.0
    q, bodies, log = GB.build(design, prm, what, GB.span(on_step, 0.0, build_end))
    msg = list(log)
    if run_check:
        res = GC.check(q, bodies[0], bodies[1], on_step=GB.span(on_step, build_end, 1.0))
        msg += ['', GC.report(res, q)[1]]
    return msg


def spec(addin_dir):
    return D.Spec(
        cmd_id='cupulaGears',
        name='Engranajes',
        tooltip='Pareja de engranajes rectos, helicoidales, doble helicoidales o cónicos (rectos o espirales), '
                'paramétricos e imprimibles: perfil de evolvente exacto, desplazamiento de perfil, juego, taladros, '
                'juntas y comprobación del engrane.',
        resources=os.path.join(addin_dir, 'resources', 'gears'),
        fields=GEAR_FIELDS,
        choices={'bore': G.BORE_SHAPES, 'gear_type': GR.GEAR_TYPES},
        what=GEAR_WHAT,
        defaults=GR.DEFAULTS,
        settings=os.path.join(addin_dir, 'settings_gears.json'),
        check_params=GR.check_params,
        generate=_generate,
        visibility=_visibility,
        size=(420, 640),
    )
