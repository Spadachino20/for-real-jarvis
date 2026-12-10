"""Less RAM for the ears. install() before anything imports RealtimeSTT:

- torch (~270 MB across the orb and the mic reader): RealtimeSTT imports it only for torch.multiprocessing and
  torch.cuda.is_available(). With Parakeet (in-process) and the raw ONNX VAD nothing else needs it, so a tiny
  stand-in takes its place. Its Process wraps the target so the spawned mic reader installs it too before it
  imports RealtimeSTT. The default install has no torch at all (install.ps1 puts RealtimeSTT and silero-vad in
  with --no-deps): then the stand-in is always used, and for Whisper on an NVIDIA card it answers the CUDA
  question with ctranslate2, which is what runs Whisper there. With the real torch installed ("-Extras torch")
  Whisper on an NVIDIA card keeps it.
- onnxruntime's memory arena: models keep reserving more with every phrase; off, they stay at their size
  (same speed, measured on Parakeet).
"""
from __future__ import annotations

import importlib
import multiprocessing
import sys
import types


def _run(module: str, name: str, args: tuple, kwargs: dict):
    install()
    return getattr(importlib.import_module(module), name)(*args, **kwargs)


class Process(multiprocessing.Process):
    def __init__(self, group=None, target=None, name=None, args=(), kwargs=None, *, daemon=None):
        mod, qual = getattr(target, "__module__", None), getattr(target, "__qualname__", "")
        if mod == "__main__":  # run with -m: the child knows it by its real name
            mod = getattr(getattr(sys.modules["__main__"], "__spec__", None), "name", None)
        if mod and qual and "." not in qual and "<" not in qual:  # module-level function: importable in the child
            target, args, kwargs = _run, (mod, qual, tuple(args), dict(kwargs or {})), {}
        super().__init__(group, target, name, args, kwargs or {}, daemon=daemon)


def _cuda() -> bool:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:  # noqa: BLE001
        return False


def _has_torch() -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec("torch") is not None
    except (ImportError, ValueError):
        return False


def _no_torch(cuda: bool = False) -> None:
    if "torch" in sys.modules:  # the real one is already loaded: nothing to save, don't fight it
        return
    mp = types.ModuleType("torch.multiprocessing")
    mp.__dict__.update({k: getattr(multiprocessing, k) for k in dir(multiprocessing) if not k.startswith("__")})
    mp.Process = Process
    torch = types.ModuleType("torch")
    torch.__path__ = []
    torch.jarvis_stand_in = True
    torch.multiprocessing = mp
    torch.cuda = types.SimpleNamespace(is_available=lambda: cuda, device_count=lambda: int(cuda))
    torch.Tensor = type("Tensor", (), {})  # scipy/numpy array checks look it up when "torch" is loaded; nothing is one
    sys.modules["torch"], sys.modules["torch.multiprocessing"] = torch, mp


def _no_arena() -> None:
    import onnxruntime as ort
    if getattr(ort.SessionOptions, "jarvis_lean", False):
        return

    class Lean(ort.SessionOptions):
        jarvis_lean = True

        def __init__(self) -> None:
            super().__init__()
            self.enable_cpu_mem_arena = False
            self.enable_mem_pattern = False

    ort.SessionOptions = Lean


def _probe(q) -> None:  # self-test: runs in a spawned child
    import RealtimeSTT.core.runtime  # noqa: F401 — what the mic reader imports
    q.put(getattr(sys.modules.get("torch"), "jarvis_stand_in", False))


def _cpu_ears(s: dict) -> bool:
    """Whisper on the CPU (no NVIDIA card, or "stt_device": "cpu"): RealtimeSTT only asks torch for CUDA, so it isn't needed."""
    if s.get("stt_device") in ("cpu", "cuda"):
        return s["stt_device"] == "cpu"
    return not _cuda()


def install() -> None:
    from . import settings
    _no_arena()
    s = settings.load()
    if s.get("stt") == "parakeet" or _cpu_ears(s):  # ~140 MB here and as much in the mic reader
        _no_torch()
    elif not _has_torch():  # Whisper on an NVIDIA card, default install: ctranslate2 runs it on CUDA, torch isn't there
        _no_torch(cuda=True)


if __name__ == "__main__":
    import onnxruntime as ort
    from . import settings
    assert "torch" not in sys.modules
    install()
    assert ort.SessionOptions().enable_cpu_mem_arena is False
    if not _has_torch():
        assert sys.modules["torch"].jarvis_stand_in, "no torch installed, and no stand-in for it"
    if getattr(sys.modules.get("torch"), "jarvis_stand_in", False):
        import torch.multiprocessing as tmp
        assert tmp.Event and sys.modules["torch"].cuda.is_available() == (not _cpu_ears(settings.load()) and settings.load().get("stt") != "parakeet")
        import RealtimeSTT  # noqa: F401 — imports with the stand-in
        q = tmp.Queue()
        p = tmp.Process(target=_probe, args=(q,))
        p.start(); p.join(60)
        assert q.get(timeout=5) is True, "the spawned child loaded the real torch"
    print("lean ok")
