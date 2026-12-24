"""NVIDIA Omniverse PhysX (the `ovphysx` library) as the judge. It needs no graphics card.

Runs in its own Python (3.10 to 3.13, `pip install ovphysx physx-usd-schemas newton-usd-schemas`), because Blender and ovphysx each
bring their own OpenUSD and two of them do not fit in one process."""
from __future__ import annotations
import numpy as np


class World:
    """A USD file inside Omniverse's physics engine."""
    _ready = False

    def __init__(self, usd):
        import ovphysx
        import ovstage
        from ovphysx import PhysX
        from ovphysx.population import physics_population_descs
        from ovphysx.samples.python_samples.schema_support import physx_schema_paths
        from ovphysx.types import SimObjectType
        self.T = SimObjectType; self.names = {}; pop = ovstage.population
        if not World._ready: pop.register_usd_schemas([*[str(p) for p in physx_schema_paths()], str(ovphysx.newton_schema_root())]); World._ready = True
        self.stage = ovstage.Stage("world"); pop.open_usd_with_desc(self.stage, str(usd), ordinal=1, time=pop.DEFAULT_TIME, descs=physics_population_descs(rendering=True)); self.stage.advance_write_floor(ordinal=1).wait()
        self.px = PhysX(); self.px.wait_task(self.px.attach_ovstage(self.stage, read_ordinal=1))

    def get(self, kind, *names):
        """{attribute: ([path, ...], array)} for every object of a kind."""
        out = {}
        with self.px.read_sync(getattr(self.T, kind), list(names)) as r:
            for g in r.groups:
                a = r.dictionary.token_to_string(g.attribute); p = list(r.dictionary.get_path_strings(g.prim_list)); v = np.array(g.tensors[0].numpy(), dtype=float, copy=True)
                if a in out: out[a] = (out[a][0] + p, np.concatenate([out[a][1], v]))
                else: out[a] = (p, v)
        return out

    def all(self, *names):
        """The same for every body, whether it moves on its own or is a link of an articulation."""
        a, b = self.get("RIGID_BODY", *names), self.get("ARTICULATION_LINK", *names); out = {}
        for k in names:
            g = [d[k] for d in (a, b) if k in d]; n = sum((x[0] for x in g), []); v = np.concatenate([x[1] for x in g]); u = {p: i for i, p in enumerate(n)}; out[k] = (list(u), v[list(u.values())])
        return out

    def put(self, kind, name, value):
        """Write one attribute of every object of a kind. `value` maps a path to its number(s)."""
        k = (kind, name)
        if k not in self.names:      # a write session cannot turn ids into paths, a read session can
            with self.px.read_sync(getattr(self.T, kind), [name]) as r, self.px.write_sync(getattr(self.T, kind), name) as s: self.names[k] = [list(r.dictionary.get_path_strings(g.prim_list)) for g in s.groups]
        with self.px.write_sync(getattr(self.T, kind), name) as s:
            for g, paths in zip(s.groups, self.names[k], strict=True): t = g.tensors[0].numpy(); t[...] = np.array([value(p) for p in paths], dtype=t.dtype).reshape(t.shape); s.commit_sync(g)

    def step(self, dt): self.px.step_sync(dt)

    def close(self): self.px.wait_task(self.px.detach_ovstage()); self.px.destroy(); self.stage.destroy()
