"""One-command wiring for the batch module, run inside TD once after reopening.

Paste into the TD textport or run via Envoy execute_python:
    exec(open('X:/Farm_Staging/converged/td/setup_batch_dat.py').read())

Creates /project1/film304_suite/film304_batch (textDAT) with the batch module
content, so run()-chained batch ticking works. Idempotent.
"""

suite = op('/project1/film304_suite')
if suite:
    d = suite.op('film304_batch')
    if not d:
        d = suite.create(textDAT, 'film304_batch')
        anchor = suite.op('film304_control')
        if anchor:
            d.nodeX = anchor.nodeX + 200
            d.nodeY = anchor.nodeY
    d.text = open('X:/Farm_Staging/converged/td/film304_batch.py').read()
    # smoke test: module compiles and effects function answers
    fx = d.module.effects_for_frame('scene65_crypto_motion', 60)
    print('[BATCH] film304_batch DAT ready; smoke effects:', fx)
else:
    print('[BATCH] ERROR: /project1/film304_suite missing')
