# Guide

## What it can open

| File | Notes |
|---|---|
| `.sc` | Exported through SolidCraft's command-line tool. SolidCraft does not need to be open. Keeps part names and colours. |
| `.glb`, `.gltf` | Keeps part names and colours. |
| `.stl`, `.obj` | Sizes are read as millimetres. An STL is one part, so `--set` and `--hide` are of little use. |

## Windows, macOS and Linux

The options are the same everywhere. Only the command differs:

| | Command |
|---|---|
| macOS, Linux | `./render MODEL.sc` |
| Windows, Command Prompt | `render.cmd MODEL.sc` |
| Windows, PowerShell | `.\render.cmd MODEL.sc` |

The examples here use `./render`. Those split over several lines with `\` need to go on one line in Windows.

| | Where Blender is looked for | Where SolidCraft is looked for |
|---|---|---|
| Windows | `Program Files\Blender Foundation` (4.5 first, then the newest), then the `PATH` | `Program Files\SolidCraft`, `%LOCALAPPDATA%\Programs\SolidCraft`, then the `PATH` |
| macOS | `/Applications`, `~/Applications`, then the `PATH` | `/Applications`, `~/Applications`, then the `PATH` |
| Linux | The `PATH`, Snap, `~/blender-*` and `/opt/blender*`, then Flatpak | The `PATH`, `~/.local/bin`, Snap, then Flatpak |

If yours is somewhere else, such as a portable copy, give the full path:

```bash
# macOS and Linux
export BLENDER="$HOME/apps/blender/blender"
export SOLIDCRAFT_CLI="$HOME/apps/solidcraft/bin/solidcraft-cli"
```

```bat
rem Windows Command Prompt
set "BLENDER=D:\Apps\Blender\blender.exe"
set "SOLIDCRAFT_CLI=D:\Apps\SolidCraft\solidcraft-cli.exe"
```

**Linux notes**

- SolidCraft's AppImage adds `solidcraft-cli` to `~/.local/bin` the first time you open it.
- With Snap or Flatpak, keep models and this folder in your home folder, not in a hidden folder or `/tmp`.
- With the Flatpak version of Blender, `render` allows that one run to start programs outside Blender's sandbox, because it has to start SolidCraft.

## A good way to work

1. `./render MODEL.sc --list` to see the part names.
2. Use `--quality preview` while you choose the angle and materials.
3. Check it once with `--quality draft`.
4. Finish with `--quality final`.

## Quality

| Name | Size | Use |
|---|---|---|
| `preview` | 640 x 480 | Choosing angles and materials |
| `draft` | 960 x 720 | A quick check (default) |
| `good` | 1600 x 1200 | Web pages and sharing |
| `final` | 2400 x 1800 | Finished pictures and prints |

On a 2018 four-core Intel MacBook Pro, `preview` took 10 to 20 seconds, `draft` about 45 seconds and `good` about 5 minutes. `final` took 29 minutes, with other renders running for part of that time. `good` is enough for most uses.

## Options

| Option | What it does | Default |
|---|---|---|
| `--quality NAME` | See above | `draft` |
| `--material NAME` | One material for every part | The model's own colours |
| `--colour "#1f6fd0"` | Colour for `--material` | The material's own |
| `--set PART=MATERIAL` | Material for parts whose name contains PART. Add a colour with `PART=MATERIAL:#HEX`. Repeat as needed. | |
| `--hide PART` | Leaves out parts whose name contains PART. Repeat as needed. | |
| `--list` | Shows part names and stops | |
| `--background NAME` | `white`, `grey`, `dark`, `warm`, or `none` for a transparent PNG | `grey` |
| `--angle DEGREES` | Moves the camera around the model | 35 |
| `--height DEGREES` | Raises the camera | 22 |
| `--turn X Y Z` | Turns the model itself | `0 0 0` |
| `--lens MM` | Camera lens. Longer looks flatter. | 90 |
| `--fstop N` | Lower gives more background blur | 8 |
| `--edge MM` | Rounded look on sharp edges. 0 turns it off. | 0.3 |
| `--brightness STOPS` | For example `0.5` or `-0.5` | 0 |
| `--hdri FILE` | Your own `.hdr` or `.exr` lighting | Blender's studio |
| `--out FILE.png` | Where to save | `renders/NAME-QUALITY-01.png` |
| `--blend` | Also saves the scene, to edit in Blender | Off |

Part names ignore capitals. If two `--set` rules match a part, the last one wins. Quote colours, because `#` can start a comment in the shell.

## Materials

| Name | Looks like |
|---|---|
| `aluminium` | Brushed aluminium |
| `steel`, `dark-steel` | Smooth bright or dark steel |
| `brass` | Polished brass |
| `anodised-blue`, `anodised-red`, `anodised-black` | Anodised aluminium |
| `black-nylon` | Moulded black plastic |
| `plastic` | Off-white plastic. Pair it with `--colour`. |
| `rubber` | Matt black tyre rubber |
| `paint` | Glossy car paint, red unless you give a colour |
| `carbon` | Lacquered carbon weave |
| `clear` | Clear acrylic or polycarbonate |
| `printed` | 3D-printed plastic with 0.2 mm layer lines, stacked upwards as the model stands |

## Recipes

```bash
# Catalogue picture on white
./render part.sc --material black-nylon --background white --quality final

# Dramatic metal
./render part.sc --material aluminium --background dark --height 15

# Blue paint, transparent background for a web page or sticker
./render body.sc --material paint --colour "#1f6fd0" --background none

# How it will look printed in orange
./render part.sc --material printed --colour "#e8590c"

# Leave out reference parts
./render bumper.sc --hide reference

# Stand a flat model up
./render wheel.sc --turn 90 0 0
```

## Why it looks real

- **Edges.** CAD edges are perfectly sharp and real ones are not. The script rounds how they catch the light, without changing the shape.

  ![A rim with sharp edges, and with the 0.3 mm rounded look](images/edges.jpg)

- **Light.** Three soft lamps and a studio photograph give metals something to reflect.
- **Lens.** A 90 mm lens avoids the stretched look of a close wide-angle.
- **Scale.** Grain, weave and layer lines keep their real size in millimetres.

## How it works

1. `solidcraft-cli` exports the `.sc` file to a temporary GLB, which is deleted afterwards.
2. Blender opens it in the background. Your own Blender settings are not used or changed.
3. The model is stood on the floor and scaled to fit the studio.
4. Materials, lights, backdrop and camera are added.
5. Cycles renders the picture and removes the noise. Two processor threads are left free, so the computer stays usable.

`render` and `render.cmd` are small launchers. Everything else is in `sc_render.py`, and materials are in the `MATERIALS` table at the top, so adding one is a single line.
