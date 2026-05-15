"""Compliance agents. Each one consumes a Promotion + a retrieved rule set,
runs structured-output reasoning through an LLM, returns an AgentVerdict.

All three (FTC, retailer, brand) follow the same shape so they can be
swapped or extended without touching the orchestration layer.
"""
