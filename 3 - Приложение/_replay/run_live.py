# -*- coding: utf-8 -*-
"""Прогон только по правилам, которые сейчас на странице (вариант «сейчас»): блокировка да/нет × баллы поведения с/без → sim_live.pkl."""
import os, pickle, sys
import sim
assert sim.ORDER_POINTS and sim.DAY_POINTS and not sim.ASSUME
res = {}
for k, c in enumerate(sim.CL):
    if c['a'][sim.iAug] is None: continue
    res[k] = {(b, p): sim.run(k, p, b, 'A') for b in (True, False) for p in (True, False)}
    if len(res) % 50 == 0: print(len(res), flush=True)
pickle.dump(res, open(os.path.join(sim.HERE, 'sim_live.pkl'), 'wb'))
print('clients', len(res))
