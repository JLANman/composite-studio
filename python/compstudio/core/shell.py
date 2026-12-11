"""Linear static analysis of laminated shells of any shape (flat-facet finite elements).

Elements: 3-node triangles and 4-node quadrilaterals, 6 DOF per node (ux, uy, uz, θx, θy, θz in global axes). Each
element is flat (a "facet"); a curved surface is approximated by many facets.

* membrane + bending with the full laminate [A B; B D] (membrane–bending coupling of unsymmetric laminates included)
* transverse shear (first-order shear deformation, needed for sandwich cores) with MITC assumed shear strains
  (MITC4 for quads, MITC3 for triangles), so thin shells do not lock
* the transverse shear stiffness follows the through-thickness shear distribution of the laminate (energy-equivalent,
  Whitney), so a sandwich gets its core-dominated shear stiffness, not 5/6 of Σ G·t
* a small artificial drilling stiffness (rotation about the normal) keeps flat regions non-singular

Units: mm, N, MPa. Ply 1 (top ply in CLT) is on the side the element normal points to.
Each element's laminate x axis (the 0° direction of the plies) is the reference direction projected onto the element.
"""
from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sps
import scipy.sparse.linalg as spla

from .clt import Laminate, Tsig
from .failure import MODES, strength_ratio

MAX_ELEMENTS = 60000

SURFACES = [("flat", "Flat panel"), ("cyl", "Cylinder / cylindrical panel"), ("cone", "Cone / conical panel"),
            ("dome", "Doubly curved panel")]

SUPPORTS = [("clamped", "Clamped (all 6)"), ("pinned", "Pinned (ux uy uz)"), ("x", "Fix ux only"), ("y", "Fix uy only"),
            ("z", "Fix uz only")]
SUP_DOF = {"clamped": (0, 1, 2, 3, 4, 5), "pinned": (0, 1, 2), "x": (0,), "y": (1,), "z": (2,)}


# ======================================================================================= mesh
@dataclass
class Mesh:
    nodes: np.ndarray  # (n, 3) mm
    elems: np.ndarray  # (m, 4) node indices; last column −1 for triangles
    groups: dict = field(default_factory=dict)  # name → node indices (edges)
    ref: np.ndarray | None = None  # (m, 3) per-element 0° direction of the surface (parametric: along the length)
    cell: np.ndarray | None = None  # (m, 2) cell (i, j) of the parametric grid, for the unfolded view
    grid: tuple | None = None  # (n_i, n_j) cells
    uv: dict | None = None  # unfolded axes: u/v labels, coordinates of the cell centres
    centre: int | None = None  # node in the middle of the surface
    source: str = ""
    flipped: int = 0  # elements re-oriented so all normals agree

    @property
    def tri(self):
        return self.elems[:, 3] < 0

    def elem_nodes(self, idx=None):
        e = self.elems if idx is None else self.elems[idx]
        return [list(r[r >= 0]) for r in e]


def _sag(d, R):
    """Height of a circular arc of radius R at distance d from its apex (0 for R = 0 = straight)."""
    if R == 0:
        return np.zeros_like(d)
    return np.sign(R) * (abs(R) - np.sqrt(R * R - d * d))


def _even(n, step=2):
    """Number of cells: at least `step`, rounded up to a multiple of `step` (even, so there are nodes on the centre
    lines; for a closed tube a multiple of 4, so there are nodes at 0°, 90°, 180° and 270°)."""
    return max(step, int(math.ceil(n / step - 1e-9)) * step)


def surface_mesh(kind="flat", length=500.0, width=400.0, R=300.0, R2=200.0, arc=60.0, Ry=0.0, size=20.0, tri=False) -> Mesh:
    """Structured mesh of a parametric surface. x is always along the length (u), v runs across.

    flat: length × width in the x-y plane. cyl: radius R, arc angle (360 = closed tube), axis along x, top at +z.
    cone: radius R at x = 0 and R2 at x = length. dome: length × width plan, curved with radius R along x and Ry
    along y (0 = straight, opposite signs = saddle), apex at the centre. Normals point outward / up."""
    size = float(size)
    if size <= 0 or length <= 0:
        raise ValueError("Length and element size must be > 0")
    nu = _even(length / size)
    u = np.linspace(0.0, length, nu + 1)
    closed = False
    if kind in ("flat", "dome"):
        if width <= 0:
            raise ValueError("Width must be > 0")
        if kind == "dome" and ((R and length / 2 >= abs(R)) or (Ry and width / 2 >= abs(Ry))):
            raise ValueError("The radius of curvature must be larger than half the panel length / width")
        nv = _even(width / size)
        v = np.linspace(0.0, width, nv + 1)
        U, V = np.meshgrid(u, v, indexing="ij")
        Z = np.zeros_like(U) if kind == "flat" else -(_sag(U - length / 2, R) + _sag(V - width / 2, Ry))
        P = np.stack([U, V, Z], axis=-1)
        names = {"i0": "Edge x = 0", "i1": "Edge x = L", "j0": "Edge y = 0", "j1": "Edge y = W"}
        uv = dict(u="x (mm)", v="y (mm)", vval=(v[:-1] + v[1:]) / 2)
    elif kind in ("cyl", "cone"):
        R1 = float(R)
        R2_ = R1 if kind == "cyl" else float(R2)
        if R1 <= 0 or R2_ < 0 or (R1 == 0 and R2_ == 0):
            raise ValueError("Radius must be > 0")
        arc = min(float(arc), 360.0)
        if arc <= 0:
            raise ValueError("Arc angle must be > 0")
        closed = arc >= 359.999
        circ = max(R1, R2_) * math.radians(arc)
        nv = _even(circ / size, 4) if closed else _even(circ / size)
        th = np.linspace(-arc / 2, arc / 2, nv + 1)
        U, TH = np.meshgrid(u, np.radians(th), indexing="ij")
        r = R1 + (R2_ - R1) * U / length
        P = np.stack([U, r * np.sin(TH), r * np.cos(TH)], axis=-1)
        names = {"i0": "End x = 0", "i1": "End x = L"}
        if not closed:
            names.update(j0="Side θ = −arc/2", j1="Side θ = +arc/2")
        uv = dict(u="x (mm)", v="θ around the axis (°, 0 = top)", vval=(th[:-1] + th[1:]) / 2)
    else:
        raise ValueError(f"Unknown surface {kind}")
    nvn = nv if closed else nv + 1
    nodes = P[:, :nvn].reshape(-1, 3)

    def nid(i, j):
        return i * nvn + (j % nv if closed else j)

    I, J = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    I, J = I.ravel(), J.ravel()
    a, b, c, d = nid(I, J), nid(I + 1, J), nid(I + 1, J + 1), nid(I, J + 1)
    if tri:
        alt = (I + J) % 2 == 0  # alternate the diagonal so the mesh has no directional bias
        t1 = np.where(alt[:, None], np.stack([a, b, c], 1), np.stack([a, b, d], 1))
        t2 = np.where(alt[:, None], np.stack([a, c, d], 1), np.stack([b, c, d], 1))
        elems = np.full((2 * len(I), 4), -1)
        elems[0::2, :3], elems[1::2, :3] = t1, t2
        cell = np.repeat(np.stack([I, J], 1), 2, axis=0)
    else:
        elems = np.stack([a, b, c, d], 1)
        cell = np.stack([I, J], 1)
    # 0° reference along the length: the u-tangent of each cell
    du = (P[I + 1, J] - P[I, J] + P[I + 1, J + 1] - P[I, J + 1])
    ref = du / np.linalg.norm(du, axis=1)[:, None]
    if tri:
        ref = np.repeat(ref, 2, axis=0)
    gi = np.arange(nvn)
    groups = {names["i0"]: nid(0, gi), names["i1"]: nid(nu, gi)}
    if "j0" in names:
        ii = np.arange(nu + 1)
        groups[names["j0"]] = nid(ii, 0)
        groups[names["j1"]] = nid(ii, nv)
    uv.update(uval=(u[:-1] + u[1:]) / 2)
    groups["Free edges (all)"] = np.unique(np.concatenate(list(groups.values())))
    m = Mesh(nodes.astype(float), elems.astype(int), groups, ref, cell, (nu, nv), uv, int(nid(nu // 2, nv // 2)),
             source=dict(SURFACES)[kind])
    _check_size(m)
    return m


def _check_size(m: Mesh):
    if len(m.elems) > MAX_ELEMENTS:
        raise ValueError(f"{len(m.elems)} elements: more than {MAX_ELEMENTS}. Use a larger element size or a coarser mesh.")


# ---------------------------------------------------------------------------------- mesh import
MESH_FILTER = "Surface meshes (*.stl *.obj *.inp *.msh);;STL (*.stl);;Wavefront OBJ (*.obj);;Abaqus / CalculiX input (*.inp);;Gmsh (*.msh);;All files (*)"


def read_mesh(path, scale=1.0, subdivide=0) -> Mesh:
    """Read a surface mesh: STL (ASCII or binary), OBJ, Abaqus/CalculiX .inp (S3/S4/STRI3/M3D… elements; 2nd-order
    elements use their corner nodes) or Gmsh .msh (ASCII 2.2 and 4.x). Coordinates are multiplied by `scale` (e.g.
    1000 for a file in metres). All element normals are made to agree with the first element of each connected part."""
    import os
    ext = os.path.splitext(str(path))[1].lower()
    data = open(path, "rb").read()
    if ext == ".stl":
        nodes, faces = _read_stl(data)
    elif ext == ".obj":
        nodes, faces = _read_obj(data.decode("utf-8", "replace"))
    elif ext == ".inp":
        nodes, faces = _read_inp(data.decode("utf-8", "replace"))
    elif ext == ".msh":
        nodes, faces = _read_msh(data.decode("utf-8", "replace"))
    else:
        raise ValueError(f"Unknown mesh format {ext}: use .stl, .obj, .inp or .msh")
    m = build_mesh(np.asarray(nodes, float) * float(scale), faces, os.path.basename(str(path)))
    for _ in range(int(subdivide)):
        m = subdivide_mesh(m)
    return m


def build_mesh(nodes, faces, source="") -> Mesh:
    """Mesh from nodes and polygon faces: merges coincident nodes, splits polygons with > 4 corners into triangles,
    drops degenerate faces and unused nodes, makes the normals agree and finds the free edges."""
    nodes = np.asarray(nodes, float)
    if len(nodes) == 0 or len(faces) == 0:
        raise ValueError("The file contains no surface elements")
    span = float(np.ptp(nodes, axis=0).max()) or 1.0
    key = np.round(nodes / (span * 1e-7)).astype(np.int64)
    _u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    nodes = nodes[first]
    el = []
    for f in faces:
        f = [int(inv[i]) for i in f]
        f = [a for k, a in enumerate(f) if a != f[k - 1]]  # drop repeated corners (merged nodes)
        if len(set(f)) < 3:
            continue
        if len(f) <= 4 and len(set(f)) == len(f):
            el.append(f + [-1] * (4 - len(f)))
        else:
            f = list(dict.fromkeys(f))
            el += [[f[0], f[k], f[k + 1], -1] for k in range(1, len(f) - 1)]
    if not el:
        raise ValueError("The file contains no usable surface elements")
    elems = np.array(el, int)
    used = np.unique(elems[elems >= 0])
    remap = -np.ones(len(nodes), int)
    remap[used] = np.arange(len(used))
    elems = np.where(elems >= 0, remap[np.maximum(elems, 0)], -1)
    m = Mesh(nodes[used], elems, source=source)
    _check_size(m)
    m.flipped = _orient(m.elems)
    m.groups = {"Free edges (all)": free_edge_nodes(m.elems)}
    m.centre = int(np.argmin(np.linalg.norm(m.nodes - (m.nodes.min(0) + m.nodes.max(0)) / 2, axis=1)))
    return m


def _edges(e):
    n = [a for a in e if a >= 0]
    return [(n[k], n[(k + 1) % len(n)]) for k in range(len(n))]


def free_edge_nodes(elems) -> np.ndarray:
    cnt = {}
    for e in elems:
        for a, b in _edges(e):
            k = (a, b) if a < b else (b, a)
            cnt[k] = cnt.get(k, 0) + 1
    return np.array(sorted({a for k, c in cnt.items() if c == 1 for a in k}), int)


def _orient(elems) -> int:
    """Flip elements (in place) so neighbours run their shared edge in opposite directions (consistent normals).
    Returns how many were flipped. Non-manifold edges (> 2 elements) are not used to propagate."""
    owners = {}
    for i, e in enumerate(elems):
        for a, b in _edges(e):
            owners.setdefault((min(a, b), max(a, b)), []).append(i)
    seen = np.zeros(len(elems), bool)
    flipped = 0
    for start in range(len(elems)):
        if seen[start]:
            continue
        seen[start] = True
        stack = [start]
        while stack:
            i = stack.pop()
            for a, b in _edges(elems[i]):
                own = owners[(min(a, b), max(a, b))]
                if len(own) != 2:
                    continue
                j = own[0] if own[1] == i else own[1]
                if seen[j]:
                    continue
                if (a, b) in _edges(elems[j]):  # same direction → opposite normal: flip j
                    n = [x for x in elems[j] if x >= 0]
                    n = [n[0]] + n[1:][::-1]
                    elems[j, :len(n)] = n
                    flipped += 1
                seen[j] = True
                stack.append(j)
    return flipped


def flip_normals(m: Mesh) -> Mesh:
    e = m.elems.copy()
    for k in range(len(e)):
        n = [x for x in e[k] if x >= 0]
        e[k, :len(n)] = [n[0]] + n[1:][::-1]
    return Mesh(m.nodes, e, m.groups, m.ref, m.cell, m.grid, m.uv, m.centre, m.source, m.flipped)


def subdivide_mesh(m: Mesh) -> Mesh:
    """Split every triangle and quad into 4 (new nodes at edge mid-points and quad centres). The facets stay in the
    planes of the original ones: subdividing refines the stress field but does not smooth a coarse curved surface."""
    nodes = list(map(tuple, m.nodes))
    mid = {}

    def midpoint(a, b):
        k = (min(a, b), max(a, b))
        if k not in mid:
            mid[k] = len(nodes)
            nodes.append(tuple((m.nodes[a] + m.nodes[b]) / 2))
        return mid[k]

    el, ref = [], []
    for i, e in enumerate(m.elems):
        if e[3] < 0:
            a, b, c = e[:3]
            ab, bc, ca = midpoint(a, b), midpoint(b, c), midpoint(c, a)
            new = [[a, ab, ca, -1], [ab, b, bc, -1], [ca, bc, c, -1], [ab, bc, ca, -1]]
        else:
            a, b, c, d = e
            ab, bc, cd, da = midpoint(a, b), midpoint(b, c), midpoint(c, d), midpoint(d, a)
            ce = len(nodes)
            nodes.append(tuple(m.nodes[[a, b, c, d]].mean(0)))
            new = [[a, ab, ce, da], [ab, b, bc, ce], [ce, bc, c, cd], [da, ce, cd, d]]
        el += new
        if m.ref is not None:
            ref += [m.ref[i]] * 4
    out = Mesh(np.array(nodes), np.array(el, int), source=m.source, flipped=m.flipped, centre=m.centre)
    out.ref = np.array(ref) if ref else None
    _check_size(out)
    out.groups = {"Free edges (all)": free_edge_nodes(out.elems)}
    return out


def _read_stl(data: bytes):
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if 84 + 50 * n == len(data):  # binary
            a = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)
            v = a["v"].reshape(-1, 3).astype(float)
            return v, [[3 * k, 3 * k + 1, 3 * k + 2] for k in range(n)]
    txt = data.decode("latin-1")
    v = [list(map(float, m.groups())) for m in re.finditer(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", txt)]
    if len(v) < 3:
        raise ValueError("No triangles found in the STL file")
    return np.array(v), [[3 * k, 3 * k + 1, 3 * k + 2] for k in range(len(v) // 3)]


def _read_obj(txt: str):
    v, f = [], []
    for line in txt.splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            v.append([float(x) for x in p[1:4]])
        elif p[0] == "f":
            idx = [int(x.split("/")[0]) for x in p[1:]]
            f.append([i - 1 if i > 0 else len(v) + i for i in idx])
    return np.array(v, float).reshape(-1, 3), f


def _read_inp(txt: str):
    nodes, faces, ids = [], [], {}
    mode = None
    for raw in txt.splitlines():
        line = raw.strip()
        if not line or line.startswith("**"):
            continue
        if line.startswith("*"):
            kw = line.upper().replace(" ", "")
            if kw.startswith("*NODE") and not kw.startswith("*NODEOUTPUT") and not kw.startswith("*NODEPRINT") and not kw.startswith("*NODEFILE"):
                mode = "node"
            elif kw.startswith("*ELEMENT") and not kw.startswith("*ELEMENTOUTPUT"):
                t = re.search(r"TYPE=([A-Z0-9]+)", kw)
                t = t.group(1) if t else ""
                # shells and membranes: S3, S3R, STRI3, STRI65, S4, S4R, S4R5, S8R, S6, M3D3, M3D4, CPS… skip beams/solids
                if re.match(r"^(S|STRI|M3D|SC)\d", t) or t.startswith("STRI"):
                    n = int(re.findall(r"\d+", t)[0]) if t[:4] != "STRI" else int(t[4])
                    mode = ("elem", 4 if n in (4, 8, 9) else 3)
                else:
                    mode = None
            else:
                mode = None
            continue
        p = [x for x in line.replace(",", " ").split()]
        if mode == "node":
            ids[int(p[0])] = len(nodes)
            nodes.append([float(x) for x in p[1:4]] + [0.0] * (3 - len(p[1:4])))
        elif isinstance(mode, tuple):
            corners = [int(x) for x in p[1:1 + mode[1]]]
            faces.append(corners)
    if not faces:
        raise ValueError("No shell elements (S3, S4, STRI3, M3D…) found in the .inp file")
    return np.array(nodes), [[ids[i] for i in f] for f in faces]


def _read_msh(txt: str):
    lines = txt.splitlines()
    sec = {}
    k = 0
    while k < len(lines):
        if lines[k].startswith("$") and not lines[k].startswith("$End"):
            name = lines[k][1:].strip()
            j = k + 1
            while not lines[j].startswith("$End"):
                j += 1
            sec[name] = lines[k + 1:j]
            k = j
        k += 1
    ver = float(sec.get("MeshFormat", ["2.2"])[0].split()[0])
    corners = {2: 3, 3: 4, 9: 3, 10: 4, 16: 4, 20: 3, 21: 3}  # tri3, quad4, tri6, quad9, quad8, …
    nodes, ids, faces = [], {}, []
    if ver < 3:
        n = int(sec["Nodes"][0])
        for line in sec["Nodes"][1:1 + n]:
            p = line.split()
            ids[int(p[0])] = len(nodes)
            nodes.append([float(x) for x in p[1:4]])
        for line in sec["Elements"][1:]:
            p = list(map(int, line.split()))
            t, ntag = p[1], p[2]
            if t in corners:
                faces.append(p[3 + ntag:3 + ntag + corners[t]])
    else:
        it = iter(sec["Nodes"])
        nb = int(next(it).split()[0])
        for _ in range(nb):
            _dim, _tag, param, cnt = map(int, next(it).split())
            tags = [int(next(it)) for _ in range(cnt)]
            for tg in tags:
                p = next(it).split()
                ids[tg] = len(nodes)
                nodes.append([float(x) for x in p[:3]])
        it = iter(sec["Elements"])
        nb = int(next(it).split()[0])
        for _ in range(nb):
            dim, _tag, t, cnt = map(int, next(it).split())
            for _ in range(cnt):
                p = list(map(int, next(it).split()))
                if dim == 2 and t in corners:
                    faces.append(p[1:1 + corners[t]])
    if not faces:
        raise ValueError("No triangles or quads found in the .msh file")
    return np.array(nodes), [[ids[i] for i in f] for f in faces]


# =========================================================================== laminate shear
def shear_section(L: Laminate, n_sub=24):
    """Transverse shear of the laminate in cylindrical bending (Whitney / energy-equivalent).

    Per direction (x: Q̄11, G_xz; y: Q̄22, G_yz) the shear flow is g(z) = ∫₋h/2^z Q̄(ζ)(ζ − z_n) dζ, the bending stiffness
    about the neutral axis D = ∫ Q̄ (z − z_n)² dz, and the shear stiffness H = D² / ∫ g²/G dz (5/6·G·h for a solid
    homogeneous section; ≈ G_c·d²/c for a sandwich). τ(z) = Q·g(z)/D. Returns Hs [[H_xz, 0], [0, H_yz]] and per ply
    the largest |g|/D in each direction (so τ_max,ply = |Q|·that)."""
    zs, Qx, Qy, Gx, Gy, ply = [], [], [], [], [], []
    for p in L.plies:
        z = np.linspace(p.zb, p.zt, n_sub + 1)
        th = math.radians(p.angle)
        c, s = math.cos(th), math.sin(th)
        zs.append(z)
        Qx.append(np.full_like(z, p.Qb[0, 0])); Qy.append(np.full_like(z, p.Qb[1, 1]))
        Gx.append(np.full_like(z, p.lam.G13 * c * c + p.lam.G23 * s * s))
        Gy.append(np.full_like(z, p.lam.G23 * c * c + p.lam.G13 * s * s))
        ply.append(np.full(len(z), p.index))
    order = np.argsort([p.zb for p in L.plies])  # integrate from the bottom up
    z = np.concatenate([zs[i] for i in order]); pid = np.concatenate([ply[i] for i in order])
    H, gmax = [], []
    for Qd, Gd in ((Qx, Gx), (Qy, Gy)):
        q = np.concatenate([Qd[i] for i in order]); G = np.concatenate([Gd[i] for i in order])
        dz = np.diff(z)
        zm = 0.5 * (z[1:] + z[:-1]); qm = 0.5 * (q[1:] + q[:-1])  # segments inside one ply (zero length at interfaces)
        zn = np.sum(qm * zm * dz) / np.sum(qm * dz)
        D = np.sum(qm * ((z[1:] - zn) ** 3 - (z[:-1] - zn) ** 3) / 3)
        g = np.concatenate([[0.0], np.cumsum(qm * ((z[1:] - zn) ** 2 - (z[:-1] - zn) ** 2) / 2)])
        gm = g[:-1] + qm * ((zm - zn) ** 2 - (z[:-1] - zn) ** 2) / 2  # exact g at the segment mid-points
        Gm = 0.5 * (G[1:] + G[:-1])
        with np.errstate(divide="ignore", invalid="ignore"):
            seg = np.where(dz > 0, (g[:-1] ** 2 + 4 * gm ** 2 + g[1:] ** 2) / 6 / Gm * dz, 0.0)  # Simpson
        H.append(D * D / np.sum(seg))
        gp = np.zeros(len(L.plies))
        np.maximum.at(gp, pid, np.abs(g) / D)
        gmax.append(gp)
    return np.diag(H), np.array(gmax).T  # (2, 2), (n_ply, 2)


# ============================================================================= element kernel
_GT = (np.array([[1 / 6, 1 / 6], [2 / 3, 1 / 6], [1 / 6, 2 / 3]]), np.full(3, 1 / 6))
_g = 1 / math.sqrt(3)
_GQ = (np.array([[-_g, -_g], [_g, -_g], [_g, _g], [-_g, _g]]), np.ones(4))
_QR, _QS = np.array([-1.0, 1, 1, -1]), np.array([-1.0, -1, 1, 1])


def _shape(k, r, s):
    if k == 3:
        return np.array([1 - r - s, r, s]), np.array([-1.0, 1, 0]), np.array([-1.0, 0, 1])
    return (0.25 * (1 + r * _QR) * (1 + s * _QS), 0.25 * _QR * (1 + s * _QS), 0.25 * _QS * (1 + r * _QR))


def _frames(X, ref):
    """Local frames of flat elements. X (m, k, 3). Returns R (m, 3, 3) with rows e1 (laminate x), e2, n; the local
    2D coordinates xl (m, k, 2); the area; and the warp (out-of-plane distance / √area)."""
    k = X.shape[1]
    n = np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]) if k == 3 else np.cross(X[:, 2] - X[:, 0], X[:, 3] - X[:, 1])
    nn = np.linalg.norm(n, axis=1)
    if np.any(nn <= 0):
        raise ValueError("The mesh has elements with zero area")
    n /= nn[:, None]
    e1 = ref - np.sum(ref * n, 1)[:, None] * n
    bad = np.linalg.norm(e1, axis=1) < 0.1  # reference (nearly) normal to the element: use its first edge
    if bad.any():
        ed = X[bad, 1] - X[bad, 0]
        e1[bad] = ed - np.sum(ed * n[bad], 1)[:, None] * n[bad]
    e1 /= np.linalg.norm(e1, axis=1)[:, None]
    e2 = np.cross(n, e1)
    R = np.stack([e1, e2, n], axis=1)
    c = X.mean(1)
    loc = np.einsum("mkj,mij->mki", X - c[:, None], R)
    area = nn / 2
    warp = np.abs(loc[:, :, 2]).max(1) / np.sqrt(area)
    return R, loc[:, :, :2], area, warp, bad


def _jac(xl, dr, ds):
    J = np.stack([np.einsum("k,mkd->md", dr, xl), np.einsum("k,mkd->md", ds, xl)], axis=1)  # rows (x_r, y_r), (x_s, y_s)
    det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
    if np.any(det <= 0):
        raise ValueError("The mesh has distorted (inverted or concave) elements")
    Ji = np.stack([np.stack([J[:, 1, 1], -J[:, 0, 1]], 1), np.stack([-J[:, 1, 0], J[:, 0, 0]], 1)], 1) / det[:, None, None]
    return J, det, Ji


def _B(xl, k, r, s):
    """Generalised strain matrix [ε0; κ] (m, 6, 6k) at (r, s) in local DOFs (u, v, w, θx, θy, θz per node) and det J.
    Kinematics: βx = θy, βy = −θx; κx = βx,x; κy = βy,y; κxy = βx,y + βy,x (z up, CLT sign convention)."""
    _N, dr, ds = _shape(k, r, s)
    _J, det, Ji = _jac(xl, dr, ds)
    dN = np.einsum("mij,jk->mik", Ji, np.stack([dr, ds]))  # (m, 2, k): ∂N/∂x, ∂N/∂y
    Nx, Ny = dN[:, 0], dN[:, 1]
    m = xl.shape[0]
    B = np.zeros((m, 6, 6 * k))
    B[:, 0, 0::6] = Nx; B[:, 1, 1::6] = Ny; B[:, 2, 0::6] = Ny; B[:, 2, 1::6] = Nx
    B[:, 3, 4::6] = Nx; B[:, 4, 3::6] = -Ny; B[:, 5, 4::6] = Ny; B[:, 5, 3::6] = -Nx
    return B, det


def _cov(xl, k, r, s):
    """Covariant transverse shear strains [γ_r; γ_s] (m, 2, 6k) evaluated at (r, s) from the displacement field."""
    N, dr, ds = _shape(k, r, s)
    J, _d, _i = _jac(xl, dr, ds)
    m = xl.shape[0]
    G = np.zeros((m, 2, 6 * k))
    for row, dd in ((0, dr), (1, ds)):
        G[:, row, 2::6] = dd
        G[:, row, 4::6] = J[:, row, 0, None] * N
        G[:, row, 3::6] = -J[:, row, 1, None] * N
    return G


def _Bs(xl, k, r, s):
    """MITC assumed transverse shear strain matrix [γxz; γyz] (m, 2, 6k) at (r, s)."""
    if k == 4:
        A, C = _cov(xl, 4, 0, 1), _cov(xl, 4, 0, -1)
        Bp, D = _cov(xl, 4, -1, 0), _cov(xl, 4, 1, 0)
        gr = 0.5 * (1 + s) * A[:, 0] + 0.5 * (1 - s) * C[:, 0]
        gs = 0.5 * (1 + r) * D[:, 1] + 0.5 * (1 - r) * Bp[:, 1]
    else:  # MITC3 (Lee & Bathe): constant tangential shear along each edge
        G1, G2, G3 = _cov(xl, 3, 0.5, 0), _cov(xl, 3, 0, 0.5), _cov(xl, 3, 0.5, 0.5)
        c = G2[:, 1] - G1[:, 0] - G3[:, 1] + G3[:, 0]
        gr = G1[:, 0] + c * s
        gs = G2[:, 1] - c * r
    _N, dr, ds = _shape(k, r, s)
    _J, _d, Ji = _jac(xl, dr, ds)
    return np.einsum("mij,mjk->mik", Ji, np.stack([gr, gs], 1))


def _element_matrices(xl, k, ABD, Hs, th_load, p):
    """Local stiffness (m, 6k, 6k) and the thermal and pressure load vectors (m, 6k)."""
    pts, wts = _GT if k == 3 else _GQ
    m, nd = xl.shape[0], 6 * k
    K = np.zeros((m, nd, nd)); fth = np.zeros((m, nd)); fp = np.zeros((m, nd))
    for (r, s), w in zip(pts, wts):
        B, det = _B(xl, k, r, s)
        Bs = _Bs(xl, k, r, s)
        dv = det * w
        Bt = B.transpose(0, 2, 1) * dv[:, None, None]
        K += (Bt @ ABD) @ B
        K += (Bs.transpose(0, 2, 1) * dv[:, None, None] @ Hs) @ Bs
        fth += Bt @ th_load
        N, _dr, _ds = _shape(k, r, s)
        fp[:, 2::6] += N[None, :] * (p * dv)[:, None]
    # drilling rotation: small artificial spring so θz is not singular where neighbouring facets are coplanar
    rot = np.concatenate([np.arange(3, nd, 6), np.arange(4, nd, 6)])
    kd = 1e-4 * K[:, rot, rot].mean(1)
    dz = np.arange(5, nd, 6)
    Kd = np.full((k, k), -1.0 / (k - 1)); np.fill_diagonal(Kd, 1.0)  # zero for a common rotation of the element
    K[:, dz[:, None], dz[None, :]] += kd[:, None, None] * Kd[None]
    return K, fth, fp


def _T(R, k):
    m = R.shape[0]
    T = np.zeros((m, 6 * k, 6 * k))
    for a in range(2 * k):
        T[:, 3 * a:3 * a + 3, 3 * a:3 * a + 3] = R
    return T


# ================================================================================ solve
@dataclass
class ShellLoads:
    p: float = 0.0  # MPa, positive along the element normal (outward for the parametric surfaces)
    F: tuple = (0.0, 0.0, 0.0)  # N, point / pad load
    at: int | None = None  # node of the point load (None: no point load)
    pad: float = 0.0  # mm, radius of the load pad around `at` (0: the single node)
    dT: float = 0.0  # K, uniform temperature change (stress-free at ΔT = 0)


def node_areas(m: Mesh) -> np.ndarray:
    a = np.zeros(len(m.nodes))
    for k in (3, 4):
        sel = (m.elems[:, 3] < 0) if k == 3 else (m.elems[:, 3] >= 0)
        if not sel.any():
            continue
        e = m.elems[sel, :k]
        X = m.nodes[e]
        n = np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]) if k == 3 else np.cross(X[:, 2] - X[:, 0], X[:, 3] - X[:, 1])
        ar = np.linalg.norm(n, axis=1) / 2
        np.add.at(a, e.ravel(), np.repeat(ar / k, k))
    return a


def pad_nodes(m: Mesh, at: int, pad: float):
    """Nodes of a load pad (within `pad` mm of node `at`) and their load shares (by tributary area)."""
    if pad <= 0:
        return np.array([at]), np.array([1.0])
    d = np.linalg.norm(m.nodes - m.nodes[at], axis=1)
    idx = np.where(d <= pad)[0]
    w = node_areas(m)[idx]
    return idx, w / w.sum()


def solve_shell(m: Mesh, L: Laminate, supports, loads: ShellLoads, ref=None, crit="tsaiWu") -> dict:
    """Linear static solution. supports: [(node indices, kind)] with kind from SUP_DOF. ref: global 0° direction
    (3-vector), or None to use the mesh's own per-element reference (parametric surfaces: along the length)."""
    nn, ne = len(m.nodes), len(m.elems)
    if ref is None and m.ref is None:
        ref = (1.0, 0.0, 0.0)
    refs = np.tile(np.asarray(ref, float) / np.linalg.norm(ref), (ne, 1)) if ref is not None else m.ref
    ABD = L.ABD
    Hs, gmax = shear_section(L)
    th_load = np.concatenate([L.NT, L.MT]) * loads.dT
    rows, cols, vals = [], [], []
    Fm = np.zeros(6 * nn); Fth = np.zeros(6 * nn)
    info = dict(R=np.zeros((ne, 3, 3)), area=np.zeros(ne), warp=np.zeros(ne), aspect=np.zeros(ne), fallback=0)
    groups = []
    for k in (3, 4):
        idx = np.where((m.elems[:, 3] < 0) if k == 3 else (m.elems[:, 3] >= 0))[0]
        for c0 in range(0, len(idx), 3000):
            sel = idx[c0:c0 + 3000]
            e = m.elems[sel, :k]
            X = m.nodes[e]
            R, xl, area, warp, bad = _frames(X, refs[sel])
            Ke, fth, fp = _element_matrices(xl, k, ABD, Hs, th_load, loads.p)
            T = _T(R, k)
            Kg = T.transpose(0, 2, 1) @ Ke @ T
            dofs = (6 * e[:, :, None] + np.arange(6)[None, None, :]).reshape(len(sel), -1)
            rows.append(np.repeat(dofs, 6 * k, axis=1).ravel()); cols.append(np.tile(dofs, (1, 6 * k)).ravel()); vals.append(Kg.ravel())
            np.add.at(Fm, dofs.ravel(), np.einsum("mji,mj->mi", T, fp).ravel())
            np.add.at(Fth, dofs.ravel(), np.einsum("mji,mj->mi", T, fth).ravel())
            ed = np.linalg.norm(X - np.roll(X, -1, axis=1), axis=2)
            info["R"][sel] = R; info["area"][sel] = area; info["warp"][sel] = warp
            info["aspect"][sel] = ed.max(1) / ed.min(1)
            info["fallback"] += int(bad.sum())
            groups.append((k, sel, e, R, xl))
    K = sps.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(6 * nn, 6 * nn))
    # point / pad load
    pad_idx, pad_w = (np.array([], int), np.array([]))
    Fv = np.asarray(loads.F, float)
    if loads.at is not None and np.any(Fv):
        pad_idx, pad_w = pad_nodes(m, loads.at, loads.pad)
        for i, w in zip(pad_idx, pad_w):
            Fm[6 * i:6 * i + 3] += w * Fv
    fixed = np.zeros(6 * nn, bool)
    for nodes, kind in supports:
        nodes = np.asarray(nodes, int)
        for d in SUP_DOF[kind]:
            fixed[6 * nodes + d] = True
    free = np.where(~fixed)[0]
    if not fixed.any():
        raise ValueError("No supports: the structure can move freely. Add supports.")
    Kff = K[free][:, free].tocsc()
    try:
        # symmetric positive definite: minimum-degree ordering on A + Aᵀ, no pivoting (much less fill-in than COLAMD)
        lu = spla.splu(Kff, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options=dict(SymmetricMode=True))
        sol = lu.solve(np.stack([Fm[free], Fth[free]], 1))
    except RuntimeError:
        raise ValueError("The structure is not held: it can move or rotate freely. Add or change supports.") from None
    U = np.zeros((6 * nn, 2))
    U[free] = sol
    span = float(np.ptp(m.nodes, axis=0).max()) or 1.0
    if not np.all(np.isfinite(U)) or np.abs(U[:, 0].reshape(-1, 6)[:, :3]).max() > 1e4 * span \
            or np.abs(U[:, 1].reshape(-1, 6)[:, :3]).max() > 1e4 * span:
        raise ValueError("The structure is not held: it can move or rotate freely (a mechanism). Add or change supports.")
    reac = K @ U[:, 0] - Fm
    # ------------------------------------------------------------- element results at the element centres
    npl = len(L.plies)
    eps = np.zeros((ne, 6)); eps_th = np.zeros((ne, 6)); Q = np.zeros((ne, 2))
    for k, sel, e, R, xl in groups:
        T = _T(R, k)
        dofs = (6 * e[:, :, None] + np.arange(6)[None, None, :]).reshape(len(sel), -1)
        r0 = (1 / 3, 1 / 3) if k == 3 else (0.0, 0.0)
        B, _d = _B(xl, k, *r0)
        Bs = _Bs(xl, k, *r0)
        ul = np.einsum("mij,mj->mi", T, U[dofs, 0]); ut = np.einsum("mij,mj->mi", T, U[dofs, 1])
        eps[sel] = np.einsum("mai,mi->ma", B, ul); eps_th[sel] = np.einsum("mai,mi->ma", B, ut)
        Q[sel] = np.einsum("ab,mbi,mi->ma", Hs, Bs, ul + ut)
    SF_ply = np.full((npl, ne), np.nan); mode_ply = np.zeros((npl, ne), int)
    s12 = np.full((npl, ne, 3), np.nan); e_ply = np.zeros((npl, ne, 3)); tau = np.zeros((npl, ne))
    SF_core = np.full(ne, np.inf); core_gov = np.full(ne, -1)
    Qmag = np.hypot(Q[:, 0], Q[:, 1])
    for p in L.plies:
        zs = np.array([p.zt, (p.zt + p.zb) / 2, p.zb])
        em = eps[:, None, :3] + zs[None, :, None] * eps[:, None, 3:]
        et = eps_th[:, None, :3] + zs[None, :, None] * eps_th[:, None, 3:]
        Ts = Tsig(p.angle)
        mech12 = em @ p.Qb.T @ Ts.T
        res12 = (et - (p.alpha * loads.dT)[None, None, :]) @ p.Qb.T @ Ts.T
        e_ply[p.index] = (em + et)[:, 1]
        s12[p.index] = (mech12 + res12)[:, 1]
        txz, tyz = Q[:, 0] * gmax[p.index, 0], Q[:, 1] * gmax[p.index, 1]
        tau[p.index] = np.hypot(txz, tyz)
        src = p.lam.src or {}
        if p.lam.is_core and src.get("FsL") and src.get("FsW"):
            # core shear: components along the ribbon (L) and across it (W), elliptic interaction with FsL, FsW
            c, s_ = math.cos(math.radians(p.angle)), math.sin(math.radians(p.angle))
            tL, tW = txz * c + tyz * s_, -txz * s_ + tyz * c
            r_ = np.hypot(tL / float(src["FsL"]), tW / float(src["FsW"]))
            with np.errstate(divide="ignore"):
                sfc = np.where(r_ > 0, 1 / np.where(r_ > 0, r_, 1), np.inf)
            SF_ply[p.index] = sfc
            better = sfc < SF_core
            SF_core = np.where(better, sfc, SF_core); core_gov = np.where(better, p.index, core_gov)
        if not p.lam.is_core:
            SF, mode = strength_ratio(crit, mech12, res12 if loads.dT else None, p.lam)
            j = np.argmin(SF, axis=1)
            SF_ply[p.index] = SF[np.arange(ne), j]
            mode_ply[p.index] = mode[np.arange(ne), j]
    faces = [pl.index for pl in L.plies if not pl.lam.is_core]
    if faces:
        sub = SF_ply[faces]
        g = np.argmin(np.where(np.isnan(sub), np.inf, sub), axis=0)
        SF = sub[g, np.arange(ne)]
        gov = np.array(faces)[g]
        mode = mode_ply[gov, np.arange(ne)]
    else:
        SF = np.full(ne, np.inf); gov = np.full(ne, -1); mode = np.zeros(ne, int)
    u = U[:, 0].reshape(-1, 6) + U[:, 1].reshape(-1, 6)
    umag = np.linalg.norm(u[:, :3], axis=1)
    normal = info["R"][:, 2]
    nn_ = np.zeros((nn, 3))
    np.add.at(nn_, m.elems[m.elems[:, 3] >= 0].ravel(), np.repeat(normal[m.elems[:, 3] >= 0], 4, axis=0))
    np.add.at(nn_, m.elems[m.elems[:, 3] < 0, :3].ravel(), np.repeat(normal[m.elems[:, 3] < 0], 3, axis=0))
    nn_ /= np.maximum(np.linalg.norm(nn_, axis=1), 1e-300)[:, None]
    un = np.sum(u[:, :3] * nn_, axis=1)
    # stiffness at the load
    stiff = None
    if len(pad_idx):
        dirn = Fv / np.linalg.norm(Fv)
        d = float(pad_w @ (u[pad_idx, :3] @ dirn))
        dm = float(pad_w @ (U[:, 0].reshape(-1, 6)[pad_idx, :3] @ dirn))  # mechanical part only
        stiff = dict(defl=d, defl_mech=dm, k=float(np.linalg.norm(Fv) / dm) if dm > 0 else math.inf, nodes=pad_idx)
    warn = []
    if np.mean(info["aspect"] > 10) > 0.05:
        warn.append(f"{np.mean(info['aspect'] > 10) * 100:.0f} % of the elements are long and thin (aspect > 10): results are "
                    "inaccurate there. Remesh more evenly (e.g. in Gmsh or FreeCAD) or subdivide.")
    if info["warp"].max() > 0.05:
        warn.append(f"Warped quads (up to {info['warp'].max():.2f}·√A out of plane): use a finer mesh or triangles.")
    if info["fallback"]:
        warn.append(f"{info['fallback']} elements are (nearly) normal to the 0° reference direction; their first edge is used.")
    if np.isfinite(SF).any() and np.nanmin(SF) < 1:
        warn.append("First-ply failure (SF < 1)")
    if np.isfinite(SF_core).any() and SF_core.min() < 1:
        warn.append("Core shear failure (core SF < 1)")
    i_max = int(np.argmax(umag))
    total_F = Fm.reshape(-1, 6)[:, :3].sum(0)
    reac_sum = reac.reshape(-1, 6)[:, :3].sum(0)
    return dict(u=u, umag=umag, un=un, normal=normal, axis0=info["R"][:, 0], node_normal=nn_, eps=eps + eps_th, Q=Q, Qmag=Qmag,
                SF=SF, gov=gov, mode=np.array([MODES[i] for i in mode]), SF_ply=SF_ply, s1=s12[:, :, 0], s2=s12[:, :, 1],
                t12=s12[:, :, 2], SF_core=SF_core, core_gov=core_gov, ex_ply=e_ply[:, :, 0], ey_ply=e_ply[:, :, 1], gxy_ply=e_ply[:, :, 2], tau=tau,
                stiff=stiff, umax=float(umag[i_max]), umax_node=i_max, area=float(info["area"].sum()),
                mass=float(info["area"].sum() * 1e-6 * L.areal_mass), aspect=info["aspect"], warp=info["warp"],
                reaction=reac_sum, applied=total_F, Hs=Hs, warnings=warn, n_nodes=nn, n_elems=ne, fixed_nodes=np.where(fixed.reshape(-1, 6).any(1))[0])
