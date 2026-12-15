# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_bundle - the offline bundle: a folder (and .zip) holding the program, the 3D
model and every file needed to install and run it on a Windows computer without internet:
  offline/Miniforge3-Windows-x86_64.exe   the private Python (Miniforge 25.11.0-0, Python 3.12; SHA-256 checked)
  offline/wheels/                         the Python packages for Windows 64-bit, Python 3.12 (and PyTorch CPU)
  offline/lib/                            three.js r128 and OrbitControls for the 3D page
The installer (_1_INSTALL_...) uses offline/ when it is there, so the other computer needs no internet.
Also usable from the command line:  python ms_bundle.py <bundle folder> [output folder] [--torch]
Builds on: ms_viewer (the library list)."""
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

_THIS = 'ms_bundle'      # this module's block ID


def _sib(name):
    """Another embedded module of this flowgraph, by its block ID (see ms_logs)."""
    import importlib.util
    me = __name__
    pre = me[:-len(_THIS)] if me.endswith('_' + _THIS) else os.environ.get('EZG_MODULE_PREFIX', '')
    for full in ([pre + name] if pre else []) + [name]:
        if full in sys.modules:
            return sys.modules[full]
    for full in ([pre + name] if pre else []) + [name]:
        fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), full + '.py')
        if os.path.exists(fn):
            spec = importlib.util.spec_from_file_location(full, fn)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full] = mod
            spec.loader.exec_module(mod)
            return mod
    raise ImportError('embedded module "%s" not found - copy that block into this flowgraph too' % name)


MINIFORGE_URL = 'https://github.com/conda-forge/miniforge/releases/download/25.11.0-0/Miniforge3-Windows-x86_64.exe'
MINIFORGE_SHA256 = '92df4871de8838c5651aa799aff9cdf2c770e1d0695e4654a5419640802b6b4c'
PACKAGES = ['numpy>=1.24,<3', 'scipy>=1.10,<2', 'PyQt5>=5.15,<5.16', 'pyyaml>=6,<7', 'matplotlib>=3.7,<4']
TORCH = 'torch>=2.1,<3'
TORCH_INDEX = 'https://download.pytorch.org/whl/cpu'
PACKAGE_MARKER = 'METEOR_STUDIO_PACKAGE.txt'


def package_root():
    """The folder of the complete package (it holds METEOR_STUDIO_PACKAGE.txt), or None."""
    starts = [os.environ.get('MS_ROOT', ''), os.getcwd(), os.path.dirname(os.path.abspath(sys.argv[0] or '.')),
              os.path.dirname(os.path.abspath(globals().get('__file__') or os.path.join(os.getcwd(), '_')))]
    for s in starts:
        d = s
        for _ in range(5):
            if d and os.path.exists(os.path.join(d, PACKAGE_MARKER)):
                return d
            d = os.path.dirname(d)
    return None


def _sha256(fn):
    h = hashlib.sha256()
    with open(fn, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _download(url, dst, progress):
    progress('Downloading %s' % url)
    tmp = dst + '.part'
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, 'wb') as fh:
        n = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            fh.write(b)
            n += len(b)
            if n % (20 << 20) < (1 << 20):
                progress('  %d MB' % (n >> 20))
    os.replace(tmp, dst)


def make_offline_bundle(dst, model_out=None, with_torch=False, progress=print, make_zip=True):
    """Builds the bundle in dst. model_out: the output folder of a run (its 3D_model and .msnn are included)."""
    os.makedirs(dst, exist_ok=True)
    root = package_root()
    if root:
        progress('Copying the program from %s' % root)
        for name in os.listdir(root):
            if name in ('offline', 'build', '__pycache__') or os.path.abspath(os.path.join(root, name)) == os.path.abspath(dst):
                continue
            s, d = os.path.join(root, name), os.path.join(dst, name)
            if os.path.isdir(s):
                shutil.copytree(s, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'radioscope_modules'))
            else:
                shutil.copy2(s, d)
    else:
        progress('The program folder was not found (no %s): only the downloads and your model go in.' % PACKAGE_MARKER)
    off = os.path.join(dst, 'offline')
    wheels = os.path.join(off, 'wheels')
    os.makedirs(wheels, exist_ok=True)
    mf = os.path.join(off, 'Miniforge3-Windows-x86_64.exe')
    if not (os.path.exists(mf) and _sha256(mf) == MINIFORGE_SHA256):
        _download(MINIFORGE_URL, mf, progress)
    if _sha256(mf) != MINIFORGE_SHA256:
        os.remove(mf)
        raise IOError('the Miniforge installer downloaded is not the published 25.11.0-0 (SHA-256 differs)')
    progress('Miniforge installer: SHA-256 checked')
    base = [sys.executable, '-m', 'pip', 'download', '--only-binary=:all:', '--platform', 'win_amd64',
            '--python-version', '3.12', '--implementation', 'cp', '-d', wheels]
    progress('Downloading the Python packages (wheels for Windows, Python 3.12)')
    subprocess.check_call(base + PACKAGES)
    if with_torch:
        progress('Downloading PyTorch (CPU), about 200 MB')
        subprocess.check_call(base + ['--index-url', TORCH_INDEX, '--extra-index-url', 'https://pypi.org/simple', TORCH])
    lib = os.path.join(off, 'lib')
    missing = _sib('ms_viewer').fetch_libs(lib, progress)
    if missing:
        raise IOError('could not download %s' % ', '.join(missing))
    if model_out and os.path.isdir(model_out):
        mdst = os.path.join(dst, 'your_meteor_model')
        progress('Copying your model and 3D page from %s' % model_out)
        shutil.copytree(model_out, mdst, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('offline_bundle*', '*.zip'))
        if os.path.isdir(os.path.join(mdst, '3D_model')):
            shutil.copytree(lib, os.path.join(mdst, '3D_model', 'lib'), dirs_exist_ok=True)
    with open(os.path.join(off, 'README_OFFLINE.txt'), 'w', encoding='utf-8') as fh:
        fh.write('143MHz Meteor Scatter Studio - offline bundle\n\n'
                 'Everything here installs without internet. On the other computer:\n'
                 '  1. Unzip the whole bundle to a folder whose path has no spaces if possible.\n'
                 '  2. Standalone version: run _1_INSTALL_..._RUN_AS_ADMINISTRATOR.bat in the Standalone folder;\n'
                 '     it finds this offline folder and installs from it.\n'
                 '  3. Run _2_RUN_....bat. The 3D model alone needs nothing: open your_meteor_model\\3D_model\\index.html\n'
                 '     in any modern web browser.\n'
                 'PyTorch is %s.\n' % ('included (training works)' if with_torch else
                                       'not included: training a new network needs it; a saved .msnn model works'))
    if not make_zip:
        return dst
    zfn = dst.rstrip('\\/') + '.zip'
    progress('Writing %s' % zfn)
    with zipfile.ZipFile(zfn, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for d, _, files in os.walk(dst):
            for f in files:
                p = os.path.join(d, f)
                z.write(p, os.path.join(os.path.basename(dst.rstrip('\\/')), os.path.relpath(p, dst)))
    return zfn


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print(__doc__)
        sys.exit(1)
    print(make_offline_bundle(args[0], args[1] if len(args) > 1 else None, with_torch='--torch' in sys.argv))
