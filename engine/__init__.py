"""Crossed Pair engine: will this inverter talk to this battery?

Modules:
  docs    - the papers (makers' lists and manuals), their pages as text and pictures
  pages   - finds the communication pages in a long manual
  schema  - the strict answer shape and the rules that turn a doubtful yes into a refusal
  client  - the model client (Nebius Token Factory), a fake client for tests, the cost meter
  ask     - the two questions: is the pair on a maker's list, and how is the cable wired
  score   - scores answers against the makers' lists and the hand-made answer key
"""
