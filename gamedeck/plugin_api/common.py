"""Shared helpers for Decky RPC mixins."""
import asyncio

def to_thread(fn, *args):
    return asyncio.to_thread(fn, *args)
