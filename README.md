# sc-render

Lifelike pictures of SolidCraft `.sc` models, made with Blender's Cycles renderer from one command.

![Demo wheel with a rubber tyre, black rim, red ring, steel bolts and a brass nut](docs/images/hero.jpg)

```bash
./render examples/demo-wheel.sc \
  --set tyre=rubber --set rim=anodised-black --set ring=anodised-red \
  --set bolt=steel --set nut=brass \
  --turn 90 0 0 --angle 32 --height 12 --quality good
```

The script exports the model, adds materials, sets up a photo studio, frames the camera and saves a PNG. **Your model file is only read, never changed**, and existing pictures are never overwritten.

## What you need

- Windows, macOS or Linux
- [Blender](https://www.blender.org/download/) 4.5 LTS or newer (4.5 is the most tested)
- SolidCraft, for `.sc` files (tested with 0.77.0)

There is nothing else to install. Both programs are found in their usual places; [the guide](docs/guide.md#windows-macos-and-linux) says where, and how to point to them somewhere else.

## Quick start

```bash
git clone https://github.com/drak42/sc-render.git
cd sc-render
./render examples/demo-wheel.sc                     # quick draft
./render examples/demo-wheel.sc --list              # part names
./render examples/demo-wheel.sc --quality final     # full quality, can take half an hour
```

**On Windows**, type `render.cmd` instead of `./render` (`.\render.cmd` in PowerShell):

```bat
render.cmd examples\demo-wheel.sc --quality final
```

No Git? Use **Code > Download ZIP** on GitHub and unzip it. Pictures are saved in the `renders` folder.

## Materials

Use `--material NAME` for the whole model, or `--set PART=NAME` for some parts.

![The same rim in all 14 materials](docs/images/materials.jpg)

## Backgrounds

![White, grey, dark, warm and transparent backgrounds](docs/images/backgrounds.jpg)

## More help

- [Guide](docs/guide.md): every option, recipes and tips
- [Troubleshooting](docs/troubleshooting.md)
- `./render --help`

Not affiliated with SolidCraft or Blender.

## Licence

[MIT](LICENSE)
