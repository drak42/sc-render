"""Lifelike renders of SolidCraft (.sc) models with Blender Cycles.

On Windows, type render.cmd in place of ./render

  ./render MODEL.sc                                quick draft
  ./render MODEL.sc --quality final                full-quality picture
  ./render MODEL.sc --material black-nylon
  ./render MODEL.sc --set wheel=rubber --set bolt=steel
  ./render MODEL.sc --hide reference               leave parts out
  ./render MODEL.sc --list                         show the part names

Also opens .glb, .gltf, .stl and .obj. Your model file is only read, never changed.
"""
import argparse, logging, math, os, shutil, subprocess, sys, tempfile, time, warnings
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

RENDERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'renders')
# name: (colour, metallic, roughness, extra)
MATERIALS = {
    'aluminium': ('#d0d2d4', 1, .28, 'brushed'), 'steel': ('#a5a7aa', 1, .22, ''),
    'dark-steel': ('#3a3b3e', 1, .35, ''), 'brass': ('#d9b25f', 1, .22, ''),
    'anodised-blue': ('#0b4fc4', 1, .3, ''), 'anodised-red': ('#b80f16', 1, .3, ''),
    'anodised-black': ('#17181a', 1, .38, ''), 'black-nylon': ('#141415', 0, .5, 'grain'),
    'plastic': ('#d8d8d5', 0, .35, 'grain'), 'rubber': ('#101010', 0, .75, 'grain'),
    'paint': ('#a80f14', 0, .3, 'coat'), 'carbon': ('#16171a', 0, .35, 'weave'),
    'clear': ('#ffffff', 0, .03, 'glass'), 'printed': ('#33363b', 0, .45, 'layers'),
}
QUALITY = {'preview': (640, 480, 16, .1), 'draft': (960, 720, 48, .05), 'good': (1600, 1200, 128, .02), 'final': (2400, 1800, 320, .01)}
BACKDROP = {'white': '#f2f2f2', 'grey': '#8d9196', 'dark': '#17191c', 'warm': '#cdbfae', 'none': None}


def options():
    p = argparse.ArgumentParser(prog='render', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('model')
    p.add_argument('--quality', choices=QUALITY, default='draft')
    p.add_argument('--material', default='original', choices=['original', *MATERIALS], help='for every part (default: colours from the model)')
    p.add_argument('--colour', '--color', help='hex colour for --material, e.g. "#1f6fd0"')
    p.add_argument('--set', action='append', default=[], metavar='PART=MATERIAL[:#HEX]', help='for parts whose name contains PART; repeat as needed')
    p.add_argument('--hide', action='append', default=[], metavar='PART', help='leave out parts whose name contains PART; repeat as needed')
    p.add_argument('--background', choices=BACKDROP, default='grey', help='none = transparent PNG')
    p.add_argument('--angle', type=float, default=35, help='camera turn around the model, degrees')
    p.add_argument('--height', type=float, default=22, help='camera height, degrees')
    p.add_argument('--turn', type=float, nargs=3, default=(0, 0, 0), metavar=('X', 'Y', 'Z'), help='rotate the model, degrees')
    p.add_argument('--lens', type=float, default=90, help='mm')
    p.add_argument('--fstop', type=float, default=8, help='lower = more background blur')
    p.add_argument('--edge', type=float, default=.3, help='rounded look on sharp edges, mm (0 = off)')
    p.add_argument('--brightness', type=float, default=0, help='in stops, e.g. 0.5 or -0.5')
    p.add_argument('--hdri', help='your own .hdr or .exr lighting')
    p.add_argument('--out', help='PNG to write (default: renders folder beside this script)')
    p.add_argument('--blend', action='store_true', help='also save the Blender scene for editing')
    p.add_argument('--list', action='store_true', help='show part names and stop')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['-h'])


def rgb(h):
    h = h.lstrip('#')
    if len(h) != 6: sys.exit(f'Colour #{h} should look like #1f6fd0')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1]


def solidcraft(folders):
    """The command that starts SolidCraft's command-line tool. SOLIDCRAFT_CLI overrides the search.
    folders: those a sandboxed SolidCraft must be able to use."""
    own = os.environ.get('SOLIDCRAFT_CLI', '').strip('"')
    missing = 'SolidCraft was not found. Install it, or set SOLIDCRAFT_CLI to the full path of solidcraft-cli.\nWithout it you can still render .glb, .gltf, .stl and .obj files.'
    if sys.platform.startswith('linux'):
        host = ['flatpak-spawn', '--host'] if os.path.exists('/.flatpak-info') else []   # Blender itself is a Flatpak
        if own: return host + [own]
        find = ('for c in solidcraft-cli "$HOME/.local/bin/solidcraft-cli" solidcraft.cli /snap/bin/solidcraft.cli; do command -v "$c" && exit; done; '
                'flatpak info io.tangencylabs.solidcraft >/dev/null 2>&1 && echo flatpak')
        try: found = subprocess.run(host + ['sh', '-c', find], capture_output=True, text=True).stdout.strip()
        except OSError: found = ''
        if not found: sys.exit(missing)
        if found != 'flatpak': return host + [found]
        return host + ['flatpak', 'run', *(f'--filesystem={d}' for d in folders), '--command=solidcraft-cli', 'io.tangencylabs.solidcraft']
    if sys.platform == 'win32':
        places = [os.path.join(os.environ.get(v, ''), *p, 'SolidCraft', 'solidcraft-cli.exe') for v, p in
                  (('ProgramFiles', ()), ('LOCALAPPDATA', ('Programs',)), ('ProgramFiles(x86)', ()))]
    else: places = [os.path.expanduser(p + '/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli') for p in ('', '~')]
    cli = own or next((p for p in places if os.path.isfile(p)), None) or shutil.which('solidcraft-cli')
    if not cli: sys.exit(missing)
    return [cli]


def load(path, tmp):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.sc':
        glb = os.path.join(tmp, 'model.glb')
        print('Exporting from SolidCraft...', flush=True)
        cmd = solidcraft([os.path.dirname(path) + ':ro', tmp]) + ['run', '--in', path, '--out', glb, '--quality', 'fine', '--quiet']
        try: r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        except OSError as e: sys.exit(f'Could not start SolidCraft ({cmd[0]}): {e.strerror}')
        if r.returncode or not os.path.exists(glb): sys.exit('SolidCraft could not export this model:\n' + (r.stderr or r.stdout)[-1500:])
        path, ext = glb, '.glb'
    if ext in ('.glb', '.gltf'): bpy.ops.import_scene.gltf(filepath=path); mm = .001
    elif ext == '.stl': bpy.ops.wm.stl_import(filepath=path); mm = 1
    elif ext == '.obj': bpy.ops.wm.obj_import(filepath=path, forward_axis='Y', up_axis='Z'); mm = 1
    else: sys.exit(f'Cannot open {ext} files. Use .sc, .glb, .gltf, .stl or .obj')
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH' and len(o.data.polygons)]
    if not obs: sys.exit('No solid parts found in this model.')
    return obs, mm, ext


def label(o):
    n = [o.name, o.data.name]
    while o.parent: o = o.parent; n.append(o.name)
    return ' / '.join(dict.fromkeys(n))


def normalise(obs, turn):
    """Bake positions, then centre the model on the floor with its longest side = 1."""
    rot = Euler([math.radians(a) for a in turn]).to_matrix().to_4x4()
    bpy.context.view_layer.update()
    for o, m in [(o, o.matrix_world.copy()) for o in obs]:
        o.data = o.data.copy(); o.parent = None; o.data.transform(rot @ m); o.matrix_world.identity()
        if m.determinant() < 0: o.data.flip_normals()
    lo, hi = bounds(obs)
    s = 1 / max(hi - lo)
    move = Matrix.Scale(s, 4) @ Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in obs: o.data.transform(move); o.data.update()
    return s


def points(o):
    """Corner positions read straight from the mesh (Blender's own box can be out of date)."""
    v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v)
    return v.reshape(-1, 3)


def bounds(obs):
    lo = np.min([points(o).min(0) for o in obs], 0); hi = np.max([points(o).max(0) for o in obs], 0)
    return Vector(lo.tolist()), Vector(hi.tolist())


def material(name, colour, mm, edge):
    """mm = scene units per millimetre, so grain and layers keep their real size."""
    base, metal, rough, extra = MATERIALS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = rgb(colour or base)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if extra == 'coat': b.inputs['Coat Weight'].default_value = 1; b.inputs['Coat Roughness'].default_value = .03
    if extra == 'glass': b.inputs['Transmission Weight'].default_value = 1; b.inputs['IOR'].default_value = 1.49
    finish(m, extra, mm, edge)
    return m


def finish(m, extra, mm, edge):
    t = m.node_tree; N, L = t.nodes, t.links
    b = next((n for n in N if n.type == 'BSDF_PRINCIPLED'), None)
    if not b or b.inputs['Normal'].is_linked: return
    normal = None
    if edge > 0:
        bev = N.new('ShaderNodeBevel'); bev.samples = 6; bev.inputs['Radius'].default_value = edge * mm; normal = bev.outputs[0]
    if extra in ('grain', 'brushed', 'layers', 'weave'):
        pos = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); L.new(pos.outputs['Object'], mp.inputs['Vector'])
        if extra in ('grain', 'brushed'):
            tex = N.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 1
            f = 2.5 / mm; mp.inputs['Scale'].default_value = (f, f, f) if extra == 'grain' else (f * .02, f, f)
            L.new(mp.outputs[0], tex.inputs['Vector']); h = tex.outputs[0]
        elif extra == 'layers':
            tex = N.new('ShaderNodeTexWave'); tex.bands_direction = 'Z'; tex.inputs['Scale'].default_value = 1
            f = .314 / (.2 * mm); mp.inputs['Scale'].default_value = (f, f, f)
            L.new(mp.outputs[0], tex.inputs['Vector']); h = tex.outputs['Fac']
        else:
            tex = N.new('ShaderNodeTexChecker'); tex.inputs['Scale'].default_value = 1
            f = 1 / (2 * mm); mp.inputs['Scale'].default_value = (f, f, f); mp.inputs['Location'].default_value = (.137, .137, .137)
            c = b.inputs['Base Color'].default_value[:]
            tex.inputs['Color1'].default_value = c; tex.inputs['Color2'].default_value = [x * 2.6 for x in c[:3]] + [1]
            L.new(mp.outputs[0], tex.inputs['Vector']); L.new(tex.outputs['Color'], b.inputs['Base Color']); h = None
            b.inputs['Coat Weight'].default_value = 1; b.inputs['Coat Roughness'].default_value = .04
        if h:
            bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = {'grain': .08, 'brushed': .06, 'layers': .3}[extra]
            bump.inputs['Distance'].default_value = .1 * mm; L.new(h, bump.inputs['Height'])
            if normal: L.new(normal, bump.inputs['Normal'])
            normal = bump.outputs[0]
    if normal: L.new(normal, b.inputs['Normal'])


def apply_materials(obs, a, mm):
    rules = []
    for r in a.set:
        part, _, mat = r.partition('='); mat, _, col = mat.partition(':')
        if mat not in MATERIALS: sys.exit(f'Unknown material "{mat}". Choose from: ' + ', '.join(MATERIALS))
        rules.append((part.lower(), material(mat, col or None, mm, a.edge), []))
    whole = material(a.material, a.colour, mm, a.edge) if a.material != 'original' else None
    plain, seen = None, set()
    for o in obs:
        pick = whole
        for part, mat, hits in rules:
            if part in label(o).lower(): pick = mat; hits.append(o)
        if pick:
            o.data.materials.clear(); o.data.materials.append(pick)
            o.data.polygons.foreach_set('material_index', [0] * len(o.data.polygons)); continue
        if not any(o.data.materials):
            plain = plain or material('plastic', a.colour, mm, a.edge)
            o.data.materials.clear(); o.data.materials.append(plain); continue
        for m in o.data.materials:
            if m and m.name not in seen:
                seen.add(m.name); m.use_nodes = True; finish(m, 'grain', mm, a.edge)
    for part, _, hits in rules:
        print(f'  {part}: {len(hits)} part(s)' if hits else f'  WARNING: no part name contains "{part}" (use --list)')


def studio(a, obs):
    sc = bpy.context.scene; lo, hi = bounds(obs); mid = (lo + hi) / 2
    spin = Euler((0, 0, math.radians(a.angle)))
    def place(v): v = Vector(v); v.rotate(spin); return v
    # curved studio backdrop, always behind the model as the camera sees it
    if BACKDROP[a.background]:
        prof = [(-14, 0)] + [(3 + 2 * math.sin(t * math.pi / 32), 2 - 2 * math.cos(t * math.pi / 32)) for t in range(17)] + [(5, 14)]
        vs = [place((x, y, z - .0005)) for x in (-16, 16) for y, z in prof]; n = len(prof)
        me = bpy.data.meshes.new('Backdrop'); me.from_pydata(vs, [], [(i, i + n, i + n + 1, i + 1) for i in range(n - 1)])
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); ob = bpy.data.objects.new('Backdrop', me); sc.collection.objects.link(ob)
        m = bpy.data.materials.new('Backdrop'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = rgb(BACKDROP[a.background]); b.inputs['Roughness'].default_value = .6; me.materials.append(m)
    else: sc.render.film_transparent = True
    for name, pos, size, watts in (('Key', (-1.9, -1.5, 2.3), 1.5, 95), ('Fill', (2.4, -1.6, 1.2), 2, 24), ('Rim', (1.3, 2, 2), 1, 80)):
        l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = watts
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = place(pos)
        o.rotation_euler = (mid - o.location).to_track_quat('-Z', 'Y').to_euler()
    w = bpy.data.worlds.new('Studio'); sc.world = w; w.use_nodes = True; t = w.node_tree
    env = t.nodes.new('ShaderNodeTexEnvironment')
    if a.hdri: hdri = os.path.abspath(os.path.expanduser(a.hdri))
    else:   # Linux packages keep Blender's own files in the SYSTEM folder
        places = [os.path.join(bpy.utils.resource_path(k), 'datafiles', 'studiolights', 'world', 'studio.exr') for k in ('LOCAL', 'SYSTEM')]
        hdri = next((p for p in places if os.path.isfile(p)), None)
        if not hdri: sys.exit("Blender's studio lighting is missing from this copy. Use --hdri with your own .hdr or .exr file.")
    env.image = bpy.data.images.load(hdri); bg = t.nodes['Background']; bg.inputs['Strength'].default_value = .45
    if a.hdri: t.links.new(env.outputs[0], bg.inputs['Color'])
    else:   # neutral studio light, so metals and whites are not tinted
        hs = t.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = .15
        t.links.new(env.outputs[0], hs.inputs['Color']); t.links.new(hs.outputs[0], bg.inputs['Color'])
    cam = bpy.data.cameras.new('Camera'); cam.lens = a.lens; o = bpy.data.objects.new('Camera', cam); sc.collection.objects.link(o); sc.camera = o
    e = math.radians(a.height); view = place((0, -math.cos(e), math.sin(e)))
    q = (-view).to_track_quat('-Z', 'Y'); o.rotation_euler = q.to_euler()
    # frame the model: work out how far back every corner needs the camera, with a margin
    axes = np.array(q.to_matrix()); p = np.concatenate([points(ob) for ob in obs]) - np.array(mid)
    x, y, z = (p @ axes).T
    r = sc.render; tx = 18 / a.lens / 1.18; ty = tx * r.resolution_y / r.resolution_x   # 36 mm wide sensor
    cx, cy = 0., 0.
    for _ in range(12):
        dx, dy = z + abs(x - cx) / tx, z + abs(y - cy) / ty; d = max(dx.max(), dy.max())
        u, v = (x - cx) / (d - z), (y - cy) / (d - z); cx += (u.max() + u.min()) / 2 * d; cy += (v.max() + v.min()) / 2 * d
    d = max((z + abs(x - cx) / tx).max(), (z + abs(y - cy) / ty).max())
    o.location = mid + q @ Vector((cx, cy, d))
    cam.clip_start = .01; cam.clip_end = 200
    cam.dof.use_dof = True; cam.dof.aperture_fstop = a.fstop
    cam.dof.focus_distance = max(.05, d - float(np.percentile(z, 80)))


def workspace():
    """A temporary folder. On Linux it is in the renders folder, because Flatpak and Snap apps each have their own /tmp."""
    if sys.platform.startswith('linux'):
        try: os.makedirs(RENDERS, exist_ok=True); return tempfile.TemporaryDirectory(prefix='tmp-', dir=RENDERS, ignore_cleanup_errors=True)
        except OSError: pass
    return tempfile.TemporaryDirectory(ignore_cleanup_errors=True)


def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(errors='replace')   # part names a Windows console cannot show
    if bpy.app.version < (4, 5, 0): sys.exit(f'This needs Blender 4.5 or newer; found {bpy.app.version_string}. Get it from https://www.blender.org/download/ or set BLENDER.')
    warnings.simplefilter('ignore', DeprecationWarning)   # settings Blender 4.5 still needs and 5 does not
    logging.disable(logging.INFO)   # the importer's own progress messages
    folder = os.environ.get('SC_RENDER_FOLDER')   # set by the launcher for the Flatpak version of Blender
    if folder and os.path.isdir(folder): os.chdir(folder)
    a = options(); path = os.path.abspath(os.path.expanduser(a.model)); start = time.time()
    if not os.path.isfile(path): sys.exit(f'File not found: {path}')
    if a.hdri and not os.path.isfile(os.path.expanduser(a.hdri)): sys.exit(f'HDRI not found: {a.hdri}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import addon_utils
    addon_utils.enable('cycles'); addon_utils.enable('io_scene_gltf2')
    with workspace() as tmp:
        obs, mm, ext = load(path, tmp)
        if a.list:
            print(f'{len(obs)} part(s):'); [print('  ', label(o)) for o in obs]; return
        for h in a.hide:
            gone = [o for o in obs if h.lower() in label(o).lower()]; obs = [o for o in obs if o not in gone]
            print(f'  hidden: {len(gone)} part(s) matching "{h}"')
            for o in gone: o.hide_render = True
        if not obs: sys.exit('--hide removed every part.')
        scale = normalise(obs, a.turn); mm *= scale
        for o in obs:
            if ext in ('.stl', '.obj'):
                o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); o.data.set_sharp_from_angle(angle=math.radians(30))
        sc = bpy.context.scene; r = sc.render; w, h, samples, noise = QUALITY[a.quality]
        r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
        apply_materials(obs, a, mm); studio(a, obs)
        c = sc.cycles; c.device = 'CPU'; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = noise
        c.max_bounces = 10; c.transmission_bounces = 10; c.sample_clamp_indirect = 8
        try: c.denoiser = 'OPENIMAGEDENOISE'; c.use_denoising = True
        except TypeError: c.use_denoising = False; print('  This Blender cannot remove noise, so the picture will be grainier.')
        r.threads_mode = 'FIXED'; r.threads = max(1, (os.cpu_count() or 4) - 2)   # leaves the computer usable
        sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = a.brightness
        r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA' if a.background == 'none' else 'RGB'
        if a.out: out = os.path.abspath(os.path.expanduser(a.out)); out += '' if out.lower().endswith('.png') else '.png'
        else:
            d = RENDERS; stem = f'{os.path.splitext(os.path.basename(path))[0]}-{a.quality}'
            n = 1
            while os.path.exists(os.path.join(d, f'{stem}-{n:02d}.png')): n += 1
            out = os.path.join(d, f'{stem}-{n:02d}.png')
        if os.path.exists(out): sys.exit(f'{out} already exists. Choose another --out name.')
        os.makedirs(os.path.dirname(out), exist_ok=True); r.filepath = out
        if a.blend: bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=out[:-4] + '.blend')
        print(f'Rendering {len(obs)} part(s) at {w}x{h}...', flush=True); bpy.ops.render.render(write_still=True)
        if not os.path.exists(out): sys.exit('Blender did not write the picture.')
        print(f'Saved {out} ({time.time() - start:.0f} s)')


try: main()
except SystemExit as e:
    if e.code not in (0, None): print(e.code if isinstance(e.code, str) else '', file=sys.stderr); sys.stderr.flush(); sys.stdout.flush(); os._exit(1)
    raise
