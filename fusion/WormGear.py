# Add-in de Fusion 360: "Sinfín y rueda" y "Engranajes" (SÓLIDO > CREAR).
# - Sinfín y rueda: wormgear.build crea el sinfín y la rueda lisa; wormgear.check comprueba el engrane.
# - Engranajes (rectos, helicoidales, doble helicoidales, cónicos): wormgear.gears_ui.
# El diálogo común (campos, resumen en vivo, ventana de progreso) está en wormgear.dialog.
import importlib
import os
import sys
import traceback

import adsk.core

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import wormgear.i18n  # noqa: E402
import wormgear.geometry  # noqa: E402
import wormgear.gears  # noqa: E402
import wormgear.build  # noqa: E402
import wormgear.check  # noqa: E402
import wormgear.gears_build  # noqa: E402
import wormgear.gears_check  # noqa: E402
import wormgear.dialog  # noqa: E402
import wormgear.gears_ui  # noqa: E402
# recargar al reiniciar el add-in (en orden: cada módulo después de los que usa)
for _m in (wormgear.i18n, wormgear.geometry, wormgear.gears, wormgear.build, wormgear.check, wormgear.gears_build,
           wormgear.gears_check, wormgear.dialog, wormgear.gears_ui):
    importlib.reload(_m)
from wormgear import geometry as G, build as B, check as C, dialog as D, gears_ui  # noqa: E402
from wormgear.i18n import tr, set_language  # noqa: E402

# SÓLIDO > CREAR (diseños de pieza e híbridos) y ENSAMBLAJE > CREAR (diseños de ensamblaje)
PANEL_IDS = ('SolidCreatePanel', 'CreatePanel')

_app = adsk.core.Application.get()
_ui = _app.userInterface
_commands = []   # los D.Command registrados (su .state sirve para depurar)

# (id del grupo, título, [(parámetro, etiqueta, tipo, mín, máx, paso)]); los textos pasan por tr() al usarlos
#   tipos: len = mm, ang = grados, int = entero, float = número sin unidades, bool = casilla,
#   bore = forma de taladro (lista de geometry.BORE_SHAPES)
FIELDS = [
    ('g_gear', 'Engrane', [
        ('module', 'Módulo', 'len'),
        ('starts', 'Entradas del sinfín', 'int', 1, 4, 1),
        ('teeth', 'Dientes de la rueda', 'int', 3, 300, 1),
        ('worm_pitch_d', 'Ø primitivo del sinfín', 'len'),
        ('flank_deg', 'Ángulo de flanco', 'ang'),
        ('addendum_f', 'Cabeza (× módulo)', 'float', 0.1, 1.5, 0.05),
        ('dedendum_f', 'Pie (× módulo)', 'float', 0.1, 1.5, 0.05),
        ('clearance', 'Holgura radial', 'len'),
        ('backlash', 'Holgura entre flancos', 'len'),
        ('left_handed', 'A izquierdas', 'bool'),
    ]),
    ('g_worm', 'Sinfín', [
        ('worm_length', 'Longitud', 'len'),
        ('thread_length', 'Longitud con filete (0 = todo)', 'len'),
        ('shoulder_d', 'Ø tramos lisos (0 = auto)', 'len'),
        ('worm_bore_shape', 'Taladro', 'bore'),
        ('worm_bore', 'Ø o entre caras (0 = sin taladro)', 'len'),
        ('worm_bore_flat', 'Plano en D (al lado opuesto)', 'len'),
    ]),
    ('g_wheel', 'Rueda', [
        ('wheel_width', 'Ancho', 'len'),
        ('wheel_bore_shape', 'Taladro', 'bore'),
        ('wheel_bore', 'Ø o entre caras (0 = sin taladro)', 'len'),
        ('wheel_bore_flat', 'Plano en D (al lado opuesto)', 'len'),
        ('rim_over_tip', 'Borde sobre la cabeza', 'len'),
        ('sections', 'Perfiles de la solevación', 'int', 5, 80, 2),
    ]),
]
WHAT = [('both', 'Sinfín y rueda'), ('worm', 'Solo el sinfín'), ('wheel', 'Solo la rueda')]
CHECK_SHARE = 0.28   # parte de la barra de progreso para la comprobación del engrane, si se hace (medida)


def _visibility(inputs):
    """El plano en D solo se ve con ese taladro, y el Ø de los tramos lisos solo si los hay."""
    for part in ('worm', 'wheel'):
        shape = inputs.itemById(part + '_bore_shape')
        flat = inputs.itemById(part + '_bore_flat')
        if shape and flat:
            flat.isVisible = bool(shape.selectedItem) and G.BORE_SHAPES[shape.selectedItem.index][0] == 'd'
    tl, sd = inputs.itemById('thread_length'), inputs.itemById('shoulder_d')
    if tl and sd:
        sd.isVisible = not tl.isValidExpression or tl.value > 0


def _generate(design, prm, what, do_check, on_step):
    run_check = do_check and what == 'both'
    build_end = 1.0 - CHECK_SHARE if run_check else 1.0
    q, worm, wheel, log = B.build(design, prm, what, B.span(on_step, 0.0, build_end))
    msg = list(log)
    if run_check:
        res = C.check(q, worm, wheel, on_step=B.span(on_step, build_end, 1.0))
        msg += ['', C.report(res, q)[1]]
    return msg


WORM = D.Spec(
    cmd_id='cupulaWormGear',
    name='Sinfín y rueda',
    tooltip='Sinfín y su rueda dentada, paramétricos e imprimibles. La rueda se genera con perfiles '
            'de envolvente calculados y una solevación (dientes lisos, sin interferencias).',
    resources=os.path.join(HERE, 'resources'),
    fields=FIELDS,
    choices={'bore': G.BORE_SHAPES},
    what=WHAT,
    defaults=G.DEFAULTS,
    settings=os.path.join(HERE, 'settings.json'),
    check_params=G.check_params,
    generate=_generate,
    visibility=_visibility,
)


def _language():
    """'es' si Fusion está en castellano; si no, 'en'."""
    try:
        spanish = _app.preferences.generalPreferences.userLanguage == adsk.core.UserLanguages.SpanishLanguage
    except Exception:
        spanish = False
    return 'es' if spanish else 'en'


def run(context):
    try:
        set_language(_language())
        _commands.clear()
        for spec in (WORM, gears_ui.spec(HERE)):
            cmd = D.Command(spec, _app, PANEL_IDS)
            cmd.start()
            _commands.append(cmd)
    except Exception:
        _ui.messageBox(tr('Sinfín y rueda: error al arrancar') + '\n' + traceback.format_exc())


def stop(context):
    try:
        for cmd in _commands:
            cmd.stop()
        _commands.clear()
    except Exception:
        _ui.messageBox(tr('Sinfín y rueda: error al parar') + '\n' + traceback.format_exc())
