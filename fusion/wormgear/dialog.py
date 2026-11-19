# Diálogo de parámetros común a los comandos del add-in (Sinfín y rueda, Engranajes).
# Cada comando se describe con un Spec: campos, valores por defecto, comprobación de parámetros y generación.
# Command registra el botón, monta el diálogo, lo valida en vivo (resumen con errores y avisos), guarda los últimos
# valores y genera con una ventana de progreso.
import json
import traceback

import adsk.core
import adsk.fusion

from .i18n import tr


class Spec:
    """Descripción de un comando.
    - cmd_id, name, tooltip (textos en castellano; pasan por tr()), resources (carpeta de iconos);
    - fields: [(id del grupo, título, [(parámetro, etiqueta, tipo, mín, máx, paso)])]; tipos: len = mm,
      ang = grados, int = entero, float = número sin unidades, bool = casilla, o una clave de choices (lista);
    - choices: {tipo: [(clave, etiqueta)]} para las listas desplegables;
    - what: [(clave, etiqueta)] de la lista "Generar";
    - defaults: valores por defecto; settings: archivo donde se guardan los últimos;
    - check_params(prm) -> (q, errores, avisos, resumen con líneas "Nombre: valor");
    - generate(design, prm, what, check, on_step) -> líneas del informe final;
    - visibility(inputs): muestra u oculta campos según los demás (opcional);
    - size: (ancho, alto) mínimo del diálogo."""

    def __init__(self, **kw):
        self.visibility = None
        self.choices = {}
        self.size = (420, 600)
        self.__dict__.update(kw)


class Busy:
    """Ventana de progreso mientras se genera. Un fallo de la ventana no puede estropear la generación: cualquier
    propiedad suya puede lanzar RuntimeError ("failed to find product"). Sin botón de cancelar: una cancelación a
    medias dejaría el modelo incompleto. Con delay = 1 s, Fusion la muestra antes si, por el valor de la barra, calcula
    que lo que queda pasa de ese segundo (medido: sale a los 0,1 s con el primer aviso).
    No usar adsk.doEvents() aquí: dentro de una vista previa de Voladizos FDM colgó y cerró Fusion."""

    def __init__(self, ui, title, message, errors, delay=1):
        self.dlg = None
        self.drawn = False
        self.errors = errors
        try:
            dlg = ui.createProgressDialog()
            dlg.isCancelButtonShown = False
            dlg.show(title, message, 0, 1000, delay)
            self.dlg = dlg
        except Exception as e:
            self._failed(e)

    def _failed(self, error):
        self.errors.append(str(error))
        self.dlg = None

    def step(self, fraction, message=None):
        if self.dlg:
            try:
                if message:
                    self.dlg.message = message
                # tope de 999: si la barra llega al máximo, la ventana se cierra sola aunque quede trabajo.
                # Mínimo de 1: con el valor 0 la ventana no se muestra hasta el siguiente aviso, y el primero va
                # justo antes de las hélices del sinfín, que bloquean Fusion muchos segundos
                value = max(1, min(int(1000 * fraction), 999))
                self.dlg.progressValue = value
                if not self.drawn:
                    # el primer valor la muestra, pero en blanco: se dibuja al recibir otro valor distinto
                    self.drawn = True
                    self.dlg.progressValue = min(value + 1, 999)
            except Exception as e:
                self._failed(e)

    def close(self):
        if self.dlg:
            try:
                self.dlg.hide()
            except Exception as e:
                self._failed(e)


class Command:
    """Un botón con su diálogo. state guarda el comando abierto, la última validación y los fallos de la ventana de
    progreso (útil para depurar desde fuera)."""

    def __init__(self, spec, app, panel_ids):
        self.spec = spec
        self.app = app
        self.ui = app.userInterface
        self.panel_ids = panel_ids
        self.handlers = []
        self.state = {}

    # ------------------------------------------------ valores

    def load_settings(self):
        s = dict(self.spec.defaults, what=self.spec.what[0][0], check=True)
        try:
            with open(self.spec.settings, encoding='utf-8') as f:
                s.update(json.load(f))
        except (OSError, ValueError):
            pass
        return s

    def save_settings(self, s):
        try:
            with open(self.spec.settings, 'w', encoding='utf-8') as f:
                json.dump(s, f, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def read(self, inputs):
        """Parámetros del diálogo (mm y grados). Devuelve (dict, etiquetas de los campos que no se entienden)."""
        prm, bad = {}, []
        for _, _, fields in self.spec.fields:
            for f in fields:
                key, label, kind = f[0], f[1], f[2]
                inp = inputs.itemById(key)
                if kind in ('len', 'ang'):
                    if not inp.isValidExpression:
                        bad.append(tr(label))
                        continue
                    prm[key] = inp.value * 10.0 if kind == 'len' else inp.value * 180.0 / 3.141592653589793
                elif kind in self.spec.choices:
                    items = self.spec.choices[kind]
                    prm[key] = items[inp.selectedItem.index][0] if inp.selectedItem else items[0][0]
                elif kind == 'bool':
                    prm[key] = bool(inp.value)
                elif kind == 'int':
                    prm[key] = int(inp.value)
                else:
                    prm[key] = inp.value
        return prm, bad

    def evaluate(self, inputs):
        """(html del resumen, ¿se puede generar?). El resumen explica siempre por qué no se puede."""
        prm, bad = self.read(inputs)
        if bad:
            return (tr('<b><font color="#d33">✖ No entiendo el valor de: %s.</font></b><br>'
                       'Escribe un número con punto decimal y, si quieres, la unidad (p. ej. <i>1.5 mm</i>, <i>45 deg</i>).')
                    % ', '.join(bad)), False
        try:
            q, errors, warns, summary = self.spec.check_params(prm)
        except Exception as e:   # combinación que la matemática no sabe tratar
            return tr('<b><font color="#d33">✖ Con estos valores no sale geometría: %s</font></b>') % e, False
        html = '<br>'.join('<b>%s:</b>%s' % tuple(line.split(':', 1)) if ':' in line else line
                           for line in summary.split('\n'))
        for e in errors:
            html += '<br><b><font color="#d33">✖ %s</font></b>' % e
        for w in warns:
            html += '<br><font color="#c80">⚠ %s</font>' % w
        return html, not errors

    def refresh(self, inputs):
        """Actualiza el resumen y devuelve si se puede generar. Si algo falla, lo dice en el resumen
        (así el botón Generar nunca se queda en gris sin explicación)."""
        try:
            html, valid = self.evaluate(inputs)
        except Exception:
            html, valid = (tr('<b><font color="#d33">✖ Error interno del complemento:</font></b><br>%s')
                           % traceback.format_exc().replace('\n', '<br>')), False
        # se compara con lo último escrito: al leer formattedText, Fusion devuelve otro HTML si lleva negritas
        info = inputs.itemById('info')
        if info and self.state.get('html') != html:
            self.state['html'] = html
            info.formattedText = html
        return valid

    def update_visibility(self, inputs):
        if self.spec.visibility:
            self.spec.visibility(inputs)

    # ------------------------------------------------ eventos

    def on_created(self, args):
        name = tr(self.spec.name)
        try:
            cmd = args.command
            self.state['cmd'] = cmd
            self.state.pop('html', None)
            cmd.okButtonText = tr('Generar')
            # el tamaño inicial, para que Fusion lo tenga en cuenta al colocar el diálogo la primera vez: con
            # solo el mínimo, lo coloca con su ancho por defecto y luego crece fuera de la pantalla
            cmd.setDialogInitialSize(*self.spec.size)
            cmd.setDialogMinimumSize(*self.spec.size)
            inputs = cmd.commandInputs
            s = self.load_settings()
            for gid, title, fields in self.spec.fields:
                grp = inputs.addGroupCommandInput(gid, tr(title))
                grp.isExpanded = True
                gi = grp.children
                for f in fields:
                    key, label, kind = f[0], tr(f[1]), f[2]
                    v = s.get(key, self.spec.defaults[key])
                    if kind == 'len':
                        gi.addValueInput(key, label, 'mm', adsk.core.ValueInput.createByString('%g mm' % v))
                    elif kind == 'ang':
                        gi.addValueInput(key, label, 'deg', adsk.core.ValueInput.createByString('%g deg' % v))
                    elif kind == 'int':
                        gi.addIntegerSpinnerCommandInput(key, label, f[3], f[4], f[5], int(v))
                    elif kind == 'bool':
                        gi.addBoolValueInput(key, label, True, '', bool(v))
                    elif kind in self.spec.choices:
                        dd = gi.addDropDownCommandInput(key, label, adsk.core.DropDownStyles.TextListDropDownStyle)
                        items = self.spec.choices[kind]
                        if v not in [k for k, _ in items]:
                            v = self.spec.defaults[key]
                        for k, text in items:
                            dd.listItems.add(tr(text), k == v)
                    else:
                        gi.addFloatSpinnerCommandInput(key, label, '', f[3], f[4], f[5], float(v))
            opt = inputs.addGroupCommandInput('g_opt', tr('Opciones')).children
            dd = opt.addDropDownCommandInput('what', tr('Generar'), adsk.core.DropDownStyles.TextListDropDownStyle)
            for key, label in self.spec.what:
                dd.listItems.add(tr(label), key == s.get('what', self.spec.what[0][0]))
            opt.addBoolValueInput('check', tr('Comprobar engrane al terminar'), True, '', bool(s.get('check', True)))
            inputs.addTextBoxCommandInput('info', tr('Resumen'), self.evaluate(inputs)[0], 12, True).isFullWidth = True
            self.update_visibility(inputs)

            for ev, h in ((cmd.execute, _ExecuteHandler(self)), (cmd.inputChanged, _ChangedHandler(self)),
                          (cmd.validateInputs, _ValidateHandler(self))):
                ev.add(h)
                self.handlers.append(h)
        except Exception:
            self.ui.messageBox(tr('%s: error al abrir el diálogo') % name + '\n' + traceback.format_exc())

    def on_execute(self, args):
        name = tr(self.spec.name)
        inputs = args.command.commandInputs
        try:
            design = adsk.fusion.Design.cast(self.app.activeProduct)
            if not design:
                args.executeFailed = True
                args.executeFailedMessage = tr('Abre un diseño (espacio de trabajo DISEÑO) antes de usar %s.') % name
                return
            prm, _ = self.read(inputs)
            what = self.spec.what[inputs.itemById('what').selectedItem.index][0]
            do_check = inputs.itemById('check').value
            self.save_settings(dict(prm, what=what, check=do_check))
            # solo la generación dentro del try/finally: la ventana se cierra siempre, también con error, y antes
            # de cualquier messageBox (los del except de abajo se ejecutan después del finally)
            busy = Busy(self.ui, name, tr('Generando…'), self.state.setdefault('busy_errors', []))
            try:
                msg = self.spec.generate(design, prm, what, do_check, busy.step)
            finally:
                busy.close()
            _, _, warns, summary = self.spec.check_params(prm)
            self.ui.messageBox('\n'.join([summary, ''] + list(msg) + ([''] + ['⚠ ' + w for w in warns] if warns else [])),
                               name)
        except ValueError as e:   # parámetros que no dan geometría: mensaje claro, sin traza
            args.executeFailed = True
            args.executeFailedMessage = tr('No se pudo generar: %s') % e
            self.ui.messageBox(tr('No se pudo generar: %s') % ('\n%s' % e), name)
        except Exception as e:
            args.executeFailed = True
            args.executeFailedMessage = tr('No se pudo generar: %s') % e
            self.ui.messageBox(tr('%s: error') % name + '\n' + traceback.format_exc())

    # ------------------------------------------------ alta y baja del botón

    def start(self):
        spec = self.spec
        cmd_def = self.ui.commandDefinitions.itemById(spec.cmd_id)
        if cmd_def:
            cmd_def.deleteMe()
        cmd_def = self.ui.commandDefinitions.addButtonDefinition(spec.cmd_id, tr(spec.name), tr(spec.tooltip),
                                                                 spec.resources)
        h = _CreatedHandler(self)
        cmd_def.commandCreated.add(h)
        self.handlers.append(h)
        for pid in self.panel_ids:
            panel = self.ui.allToolbarPanels.itemById(pid)
            if panel and not panel.controls.itemById(spec.cmd_id):
                panel.controls.addCommand(cmd_def)

    def stop(self):
        for pid in self.panel_ids:
            panel = self.ui.allToolbarPanels.itemById(pid)
            ctrl = panel.controls.itemById(self.spec.cmd_id) if panel else None
            if ctrl:
                ctrl.deleteMe()
        cmd_def = self.ui.commandDefinitions.itemById(self.spec.cmd_id)
        if cmd_def:
            cmd_def.deleteMe()
        self.handlers.clear()


class _CreatedHandler(adsk.core.CommandCreatedEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        self.owner.on_created(args)


class _ChangedHandler(adsk.core.InputChangedEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        if args.input.id == 'info':
            return
        # args.inputs es solo el grupo del campo cambiado: hacen falta todos los del comando
        inputs = args.firingEvent.sender.commandInputs
        self.owner.update_visibility(inputs)
        self.owner.refresh(inputs)


class _ValidateHandler(adsk.core.ValidateInputsEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        args.areInputsValid = self.owner.state['valid'] = self.owner.refresh(args.firingEvent.sender.commandInputs)


class _ExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        self.owner.on_execute(args)
