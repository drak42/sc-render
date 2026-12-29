# Troubleshooting

| Problem | Try |
|---|---|
| `Permission denied` | `chmod +x render` |
| `File not found` | Check the path. Put quotes round it if it has spaces. |
| `SolidCraft could not export this model` | Open it in SolidCraft and fix any failed feature, or export a GLB yourself and render that. |
| `No solid parts found` | The model has only sketches. Make a body first. |
| `no part name contains ...` | Run `--list` and use part of a name shown there. |
| `already exists` | Pictures are never overwritten. Choose another `--out` name. |
| A colour is ignored | Put quotes round it: `--colour "#1f6fd0"`. It needs `--material`; with `--set` use `"PART=paint:#1f6fd0"`. |
| Model is lying down or upside down | `--turn 90 0 0` or `--turn 180 0 0` |
| Black part looks like a silhouette | `--background white`, `--brightness 0.7`, or move `--angle` |
| Small details look too soft | `--edge 0.1` |
| Parts of the model are blurred | `--fstop 16` |
| Curves look faceted in an STL | Export the STL again at a finer quality, or render the `.sc` file. |
| It is slow | Use `--quality preview` until you are happy. Clear materials and very detailed models take longest. |
| Blender or SolidCraft is somewhere else | Change the path in `render` (Blender) or `CLI` in `sc_render.py` (SolidCraft). |

## Limits

- Only tested on an Intel Mac, using the processor. Apple silicon should work, but the script does not use its graphics cores.
- Pictures and text wrapped onto a model may not carry over from SolidCraft.
- Very large models (tens of megabytes) have not been tested and need more time and memory.
