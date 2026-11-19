# Sinfín y rueda (add-in de Fusion 360)

**Español** · [English](README.en.md)

Genera un tornillo sin fin y su rueda dentada, paramétricos y pensados para imprimir sin soportes.

Está en **SÓLIDO > CREAR > Sinfín y rueda** (diseños de pieza e híbridos) y en **ENSAMBLAJE > CREAR** (diseños de ensamblaje).
Al lado está **Engranajes**, para parejas de engranajes rectos, helicoidales y cónicos: ver [Engranajes](#engranajes-rectos-helicoidales-y-cónicos).

Es parte de [WormGear](../README.md), que también tiene una [versión para FreeCAD](../freecad/README.md) con la misma matemática. En la portada están lo común a las dos: los [parámetros](../README.md#-parámetros), la [comprobación](../README.md#-comprobación-del-engrane) y [cómo se calcula la rueda](../README.md#-cómo-se-calcula-la-rueda), con diagramas.

![Sinfín y rueda girando](img/engrane.gif)

La animación es de un juego generado con el add-in: módulo 1.5, 30 dientes y sinfín de 1 entrada (relación 30:1), con tramos lisos y taladro hexagonal en el sinfín. Una vuelta del sinfín hace girar la rueda un diente. Las imágenes de abajo son de otro juego: 60 dientes, sinfín de 3 entradas (relación 20:1) y flanco de 30°.

| Conjunto | Dientes de la rueda (lisos, de la solevación) |
|---|---|
| ![Conjunto](img/conjunto.jpg) | ![Dientes de la rueda](img/dientes.jpg) |

## Instalación

### Sin el repo (zip)

1. Descarga `WormGear-<versión>.zip` de las [Releases](https://github.com/buho29/wormgear/releases) y descomprímelo entero.
2. Haz doble clic en `instalar.bat`. Copia la carpeta `WormGear` en la carpeta de complementos de Fusion y no pide permisos de administrador.
3. En Fusion: **Utilidades > Complementos** (Mayús+S) > *WormGear* > **Ejecutar**, y marca *Al iniciar*.

Para actualizar, ejecuta el `instalar.bat` de la versión nueva: se conservan los últimos valores del diálogo. Para quitarlo, usa `desinstalar.bat`. No los uses en un equipo con la instalación de desarrollo de `install.ps1`: tendrías el complemento dos veces.

En Mac, copia a mano la carpeta `WormGear` del zip a `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/`.

**Para sacar una versión nueva:**
1. Sube `version` en `WormGear.manifest`.
2. Ejecuta `powershell -ExecutionPolicy Bypass -File fusion\installer\make_release.ps1`. Deja el zip en `dist/`, que no va en git.
3. Sube el zip a una Release de GitHub.

### Con el repo (desarrollo)

```powershell
powershell -ExecutionPolicy Bypass -File fusion\install.ps1
```

Cierra Fusion antes. El script apunta la lista de complementos de Fusion a esta carpeta, como el botón **+** del diálogo de complementos, y marca *Al iniciar*. Fusion carga directamente lo que hay en el repo y arranca el complemento al abrirse.

No se usa un enlace (junction) en `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns`: Fusion lo sigue hasta el repo y el complemento sale dos veces. Si queda uno de una instalación anterior, el script lo quita.

Si cambias el código, para el complemento y vuelve a ejecutarlo.

## El diálogo

<img src="img/dialogo.png" alt="Diálogo del add-in" width="360">

Los parámetros y sus valores por defecto están en la [portada](../README.md#-parámetros).

El resumen, debajo de las opciones, se actualiza mientras se teclea. Tiene una línea por dato:
- la relación de transmisión;
- la distancia entre ejes;
- el avance;
- el ángulo de hélice;
- el rendimiento estimado, con grasa y en seco;
- si el sinfín se autobloquea: sí, solo en seco o no;
- los diámetros del sinfín y de la rueda;
- la cresta del sinfín y la cabeza del diente;
- el filete y los tramos lisos, y el chaflán de las caras, si los hay.

Debajo salen los errores y los avisos: cresta del sinfín muy fina, garganta de más de 45°, voladizos, socavado, dientes en punta y poco cubo.

Con un error no deja generar.

El diálogo, el resumen, los mensajes y los nombres de la línea de tiempo salen en castellano si Fusion está en castellano, y en inglés con cualquier otro idioma (**Preferencias > General > Idioma**; Fusion pide reiniciar).

Los últimos valores se guardan en `settings.json`, que no va en git.

## Qué crea

- **En un diseño de ensamblaje o híbrido:** tres componentes:
  - "Sinfín …" y "Rueda …";
  - "Ejes …", fijo, con las líneas de los dos ejes.

  Cada pieza tiene una junta de giro sobre su eje, y las dos van unidas por un *enlace de movimiento* con la relación: arrastras el sinfín y gira la rueda.
- **En un diseño de pieza:** dos cuerpos, sin juntas.

Todo queda en un grupo de la línea de tiempo y se deshace con un solo Ctrl+Z.

**Cómo imprimirlo:** el sinfín de pie y la rueda tumbada.

## Cómo se construye

El cálculo de la rueda es el común, explicado en la [portada](../README.md#-cómo-se-calcula-la-rueda). En Fusion:
- **el sinfín** es un barrido del perfil axial a lo largo de una hélice;
- **la rueda** se hace con un boceto por plano con dos splines y dos arcos, una solevación, un patrón circular, el corte del disco con su garganta toroidal y el chaflán;
- **los taladros** son un boceto y una extrusión de corte al final de cada pieza: se pueden editar en la línea de tiempo;
- **a izquierdas**, el enlace de movimiento va invertido.

![Los bocetos del hueco de un diente y su solevación](img/solevacion.png)

Los bocetos del hueco de un diente, uno por plano, con los puntos de sus splines, y la solevación que los une (en azul). Después se repite con el patrón circular y se resta del disco.

## Comprobar engrane

La casilla **Comprobar engrane** del diálogo hace la [comprobación](../README.md#-comprobación-del-engrane) con cuerpos temporales: interferencia en 8 posiciones y juego medido por cada lado. Con los valores por defecto da 0 mm³ y ±3.8°, que son 0.100 mm axiales: justo la holgura pedida.

Al terminar, el resultado sale en un mensaje. Este es el del juego de las imágenes:

![Resultado de la comprobación](img/resultado.png)

## Engranajes (rectos, helicoidales y cónicos)

Un segundo botón, **SÓLIDO > CREAR > Engranajes** (también en **ENSAMBLAJE > CREAR**), genera una pareja de engranajes con el mismo diálogo y la misma forma de trabajar:

- **Tipos:** recto, helicoidal, doble helicoidal (sin empuje axial), cónico recto y cónico espiral (espiral logarítmica de ángulo constante; ejes a 90°). En el espiral, el resumen dice en qué sentido de giro el empuje saca el piñón del engrane y avisa del sentido en que lo mete.
- **Perfil exacto:** el hueco de cada diente es lo que barre la cremallera de referencia al rodar sobre el primitivo, calculado en `wormgear/gears.py`: evolvente, trocoide del pie con el redondeo de la norma (0,38·m) y socavado si lo hay. Salen unas 6 caras por diente (9 en el doble helicoidal).
- **Desplazamiento de perfil:** automático (lo justo para que el piñón no se socave, con la otra rueda al revés para no mover los ejes) o a mano para cada rueda. Si la suma no es 0, la distancia entre ejes se recalcula.
- **Pensado para imprimir:**
  - juego entre flancos (0,1 mm por defecto, repartido entre las dos ruedas);
  - holgura radial en mm;
  - cabeza recortada sola si quedaría de menos de 0,4 mm;
  - chaflán de 45° en las cabezas de las caras;
  - aviso si la hélice pasa de 45° (voladizo con la rueda tumbada);
  - en los cónicos, espalda plana y cara del talón a 45° como mínimo, para imprimirlos sobre la espalda sin soportes.
- **La pareja colocada:** la rueda 2 a su distancia entre ejes (o a 90° en los cónicos), con un diente en el hueco de la otra. En ensamblajes, juntas de giro y enlace de movimiento con la relación.
- **Comprobación del engrane:** interferencia en 8 fases de un diente y juego medido girando la rueda 1. Con los valores por defecto, 0 mm³ en todos los tipos y entre 0,099 y 0,102 mm de juego.
- **Taladros:** los mismos que en el sinfín (redondo, plano en D, hexagonal, cuadrado, chavetero).

| Recto 12:24 | Doble helicoidal 14:28 | Cónico 12:24 |
|---|---|---|
| ![Recto](img/engranajes_recto.png) | ![Doble helicoidal](img/engranajes_doble.png) | ![Cónico](img/engranajes_conico.png) |

Los helicoidales se hacen con un perfil por plano, girado lo que manda la hélice, y una solevación, como la rueda del sinfín. En los cónicos, el perfil del talón se talla con el movimiento real: la rueda plana de referencia (la cremallera de los cónicos, con el diente recto o en espiral) gira sobre su eje y la rueda sobre el suyo, y el hueco es lo que barre en el plano del talón. Las dos ruedas, talladas por la misma rueda plana, engranan sin el error de la aproximación de Tredgold, que en el espiral se comía casi todo el juego. La punta es el mismo perfil a escala hacia el vértice, girado lo que manda la espiral (13 secciones como mínimo, y más cuanto más avanza la espiral, hasta 41).

## Archivos

- `WormGear.py`: el add-in: registra los dos botones (Sinfín y rueda, Engranajes).
- `wormgear/dialog.py`: el diálogo común: campos, resumen en vivo, ventana de progreso.
- `wormgear/gears.py`: la matemática de los engranajes. Tampoco depende de Fusion: `python -X utf8 wormgear/gears.py` pasa sus autopruebas (grosor del diente, evolvente, distancia entre ejes con desplazamiento).
- `wormgear/gears_ui.py`, `gears_build.py` y `gears_check.py`: el diálogo, la construcción y la comprobación de los engranajes.
- `wormgear/geometry.py`: la matemática. No depende de Fusion: `python -X utf8 wormgear/geometry.py` imprime un resumen de prueba.
- `wormgear/i18n.py`: los textos en inglés. `python -X utf8 wormgear/i18n.py` comprueba que no falta ninguno.
- `wormgear/build.py`: crea la geometría en el diseño activo.
- `wormgear/check.py`: comprueba interferencias y juego.
- `resources/`: los iconos.
- `img/`: las imágenes de este README. Los GIF se hicieron desde el MCP de Fusion: los cuerpos y sus aristas se copian como gráficos personalizados (mallas y líneas), se giran con la relación y se guarda un fotograma por posición. Se giran los vértices, no la transformación del gráfico: así la caja envolvente no crece y el suelo, con su sombra, no se mueve. En `seccion.gif`, el corte es una intersección con una caja en cada fotograma, con cuerpos temporales. Los diagramas del cálculo están en el [`img/`](../img/) de la raíz.
- `install.ps1`: registra esta carpeta en la lista de complementos de Fusion.
- `installer/`: `instalar.bat`, `desinstalar.bat`, `LEEME.txt` y `README.txt` (en inglés), que van en el zip, y `make_release.ps1`, que lo genera.
