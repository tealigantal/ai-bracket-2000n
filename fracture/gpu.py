"""Small CUDA Driver + NVRTC binding for the in-tree kernels. No package builds."""
import ctypes as c
from importlib.util import find_spec
import os
from pathlib import Path
import sys

import numpy as np

P = c.c_void_p
I = c.c_int
Z = c.c_size_t


def check(rc, what):
    if rc:
        raise RuntimeError(f'{what} returned {rc}')


def library():
    # An explicit toolkit path also works without PyTorch.
    if path := os.getenv('FRACTURE_NVRTC'):
        return Path(path).resolve(strict=True)
    dirs = []
    if base := os.getenv('CUDA_PATH'):
        dirs += [Path(base)/'bin', Path(base)/'lib64']
    if spec := find_spec('torch'):
        pkg = Path(spec.origin).parent
        dirs += [pkg/'lib', pkg.parent/'nvidia'/'cuda_nvrtc'/'lib']
    for directory in dirs:
        for dll in sorted(directory.glob('nvrtc64_*.dll' if os.name == 'nt' else 'libnvrtc.so*')):
            if '.alt.' not in dll.name:
                return dll
    raise RuntimeError('Point FRACTURE_NVRTC at an installed NVRTC library')


class Array:
    def __init__(self, device, data):
        self.device = device
        a = np.ascontiguousarray(data)
        if a.dtype.hasobject or not a.size:
            raise ValueError('Nonempty numeric buffers only')
        self.shape, self.dtype, self.size = a.shape, a.dtype, a.nbytes
        self.ptr = P()
        device.call('cuMemAlloc_v2', c.byref(self.ptr), Z(self.size))
        device.buffers.append(self.ptr)
        self.write(a)

    def write(self, a):
        if a.shape != self.shape or a.dtype != self.dtype or not a.flags.c_contiguous:
            raise ValueError('Buffer mismatch')
        self.device.call('cuMemcpyHtoD_v2', self.ptr, P(a.ctypes.data), Z(self.size))

    def read(self):
        a = np.empty(self.shape, self.dtype)
        self.device.call('cuMemcpyDtoH_v2', P(a.ctypes.data), self.ptr, Z(a.nbytes))
        return a


class Device:
    """One primary context, one nonblocking stream. Sync before host reads."""
    def __init__(self, code):
        nv = library()
        if os.name == 'nt':
            self.directory = os.add_dll_directory(str(nv.parent))
            self.driver = c.WinDLL('nvcuda.dll', winmode=0x800)
            self.builtins = [c.WinDLL(str(p)) for p in nv.parent.glob('nvrtc-builtins64_*.dll')]
            self.rtc = c.WinDLL(str(nv))
        else:
            self.driver = c.CDLL('libcuda.so.1')
            self.rtc = c.CDLL(str(nv))
        self.buffers = []
        self.graphs = []
        self.call('cuInit', 0)
        self.dev, self.ctx, self.stream, self.module = I(), P(), P(), P()
        self.call('cuDeviceGet', c.byref(self.dev), 0)
        self.call('cuDevicePrimaryCtxRetain', c.byref(self.ctx), self.dev)
        self.call('cuCtxSetCurrent', self.ctx)
        self.call('cuStreamCreate', c.byref(self.stream), 1)
        major, minor = I(), I()
        self.call('cuDeviceGetAttribute', c.byref(major), 75, self.dev)
        self.call('cuDeviceGetAttribute', c.byref(minor), 76, self.dev)
        self.arch = f'sm_{major.value}{minor.value}'
        binary = self.compile(code)
        self.call('cuModuleLoadData', c.byref(self.module), binary)

    def call(self, name, *args):
        rc = getattr(self.driver, name)(*args)
        if rc:
            msg = c.c_char_p()
            self.driver.cuGetErrorString(rc, c.byref(msg))
            raise RuntimeError(f'{name}: {rc}, {msg.value}')

    def compile(self, code):
        program = P()
        nv = self.rtc
        check(nv.nvrtcCreateProgram(c.byref(program), code.encode('utf8'), b'solid.cu',
                                    0, None, None), 'create')
        try:
            opts = [b'--std=c++17', f'--gpu-architecture={self.arch}'.encode()]
            rc = nv.nvrtcCompileProgram(program, len(opts), (c.c_char_p*len(opts))(*opts))
            n = Z()
            check(nv.nvrtcGetProgramLogSize(program, c.byref(n)), 'log size')
            if n.value > 1:
                log = c.create_string_buffer(n.value)
                check(nv.nvrtcGetProgramLog(program, log), 'log')
                print(log.value.decode(errors='replace'), file=sys.stderr)
            check(rc, 'compile')
            check(nv.nvrtcGetCUBINSize(program, c.byref(n)), 'cubin size')
            buf = c.create_string_buffer(n.value)
            check(nv.nvrtcGetCUBIN(program, buf), 'cubin')
            return buf
        finally:
            nv.nvrtcDestroyProgram(c.byref(program))

    def array(self, a):
        return Array(self, a)

    def kernel(self, name, n, args, threads=128):
        fun = P()
        self.call('cuModuleGetFunction', c.byref(fun), self.module, name.encode())
        params = [x.ptr if isinstance(x, Array) else I(x) if isinstance(x, int)
                  else c.c_float(x) if isinstance(x, float) else x for x in args]
        argv = (P*len(params))(*(c.addressof(p) for p in params))
        blocks = (int(n)+threads-1)//threads

        def launch():
            check(self.driver.cuLaunchKernel(fun, blocks, 1, 1, threads, 1, 1, 0, self.stream,
                                             argv, None), name)
        launch.keep = params
        return launch

    def batch(self, kernels, steps):
        """Replay small kernels. No long-lived window-blocking GPU kernels."""
        g, instance = P(), P()
        self.call('cuStreamBeginCapture_v2', self.stream, 1)
        for _ in range(steps):
            for k in kernels:
                k()
        self.call('cuStreamEndCapture', self.stream, c.byref(g))
        self.call('cuGraphInstantiateWithFlags', c.byref(instance), g, c.c_ulonglong(0))
        self.call('cuGraphDestroy', g)
        self.graphs.append(instance)
        return lambda: self.call('cuGraphLaunch', instance, self.stream)

    def sync(self):
        self.call('cuStreamSynchronize', self.stream)

    def reset(self):
        self.sync()
        for g in self.graphs:
            self.call('cuGraphExecDestroy', g)
        for ptr in self.buffers:
            self.call('cuMemFree_v2', ptr)
        self.buffers.clear()
        self.graphs.clear()

    def close(self):
        self.reset()
        self.call('cuModuleUnload', self.module)
        self.call('cuStreamDestroy_v2', self.stream)
        self.call('cuDevicePrimaryCtxRelease_v2', self.dev)
