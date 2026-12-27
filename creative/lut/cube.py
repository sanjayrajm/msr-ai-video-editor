"""Strict parser and trilinear sampler for common .cube 3D LUT files."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CubeLUT:
    size: int
    title: str
    domain_min: tuple[float, float, float]
    domain_max: tuple[float, float, float]
    values: tuple[tuple[float, float, float], ...]

    def __post_init__(self) -> None:
        if self.size < 2 or len(self.values) != self.size ** 3:
            raise ValueError("Invalid LUT dimensions")
        if any(a >= b for a, b in zip(self.domain_min, self.domain_max)):
            raise ValueError("LUT domain maximum must exceed minimum")

    def apply(self, rgb: tuple[float, float, float]) -> tuple[float, float, float]:
        p = [max(0.0, min(1.0, (v-lo)/(hi-lo))) * (self.size-1)
             for v, lo, hi in zip(rgb, self.domain_min, self.domain_max)]
        lo = [int(v) for v in p]; hi = [min(self.size-1, v+1) for v in lo]
        f = [p[i]-lo[i] for i in range(3)]
        def sample(r: int, g: int, b: int) -> tuple[float, float, float]:
            return self.values[(b*self.size+g)*self.size+r]
        out = []
        for c in range(3):
            acc = 0.0
            for dz in (0, 1):
                for dy in (0, 1):
                    for dx in (0, 1):
                        w = (f[0] if dx else 1-f[0])*(f[1] if dy else 1-f[1])*(f[2] if dz else 1-f[2])
                        acc += sample(hi[0] if dx else lo[0], hi[1] if dy else lo[1], hi[2] if dz else lo[2])[c]*w
            out.append(acc)
        return tuple(out)  # type: ignore[return-value]


def load_cube(path: str | Path) -> CubeLUT:
    title = ""; size = None; dmin = (0.0, 0.0, 0.0); dmax = (1.0, 1.0, 1.0); values = []
    for line_no, raw in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line: continue
        if line.startswith("TITLE"):
            title = line[5:].strip().strip('"'); continue
        parts = line.split(); key = parts[0].upper()
        try:
            if key == "LUT_3D_SIZE":
                if len(parts) != 2 or size is not None: raise ValueError()
                size = int(parts[1])
                if not 2 <= size <= 256: raise ValueError()
            elif key in ("DOMAIN_MIN", "DOMAIN_MAX"):
                if len(parts) != 4: raise ValueError()
                vals = tuple(float(x) for x in parts[1:])
                if key == "DOMAIN_MIN": dmin = vals
                else: dmax = vals
            elif key in ("LUT_1D_SIZE", "INCLUDE"):
                raise ValueError("1D LUTs and INCLUDE directives are unsupported")
            else:
                if len(parts) != 3: raise ValueError()
                values.append(tuple(float(x) for x in parts))
        except ValueError as exc:
            raise ValueError(f"Invalid .cube directive at line {line_no}: {raw}") from exc
    if size is None: raise ValueError("Missing LUT_3D_SIZE")
    if len(values) != size ** 3: raise ValueError(f"Expected {size**3} LUT entries, found {len(values)}")
    if any(not all(__import__('math').isfinite(x) for x in row) for row in values): raise ValueError("LUT contains non-finite values")
    return CubeLUT(size, title, dmin, dmax, tuple(values))
