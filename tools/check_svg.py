"""Exercise the Windows native SVG API with well-formed, synthetic graphics."""
import ctypes as c
from pathlib import Path
import sys


def check(dll):
    skiko = c.CDLL(str(dll.resolve()))
    ptr = c.c_void_p

    def bind(name, result, *args):
        func = getattr(skiko, "org_jetbrains_skia_" + name)
        func.restype = result
        func.argtypes = args
        return func

    data = bind("Data__1nMakeFromBytes", ptr, c.c_char_p, c.c_int, c.c_int)
    parse = bind("svg_SVGDOM__1nMakeFromData", ptr, ptr)
    size = bind("svg_SVGDOM__1nGetContainerSize", None, ptr, ptr)
    unref = c.CFUNCTYPE(None, ptr)(bind("impl_RefCnt__getFinalizer", ptr)())
    for encoding in ("utf-8", "utf-16"):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="23" height="17">'
               '<title>PrintCare \u2713</title><rect width="12" height="8"/></svg>').encode(encoding)
        buf = data(svg, 0, len(svg))
        if not buf:
            raise ValueError("Data allocation failed")
        try:
            dom = parse(buf)
            if not dom:
                raise ValueError("SVG parsing failed")
            try:
                dims = (c.c_float * 2)()
                size(dom, dims)
                if tuple(dims) != (23, 17):
                    raise ValueError("Wrong SVG dimensions")
            finally:
                unref(dom)
        finally:
            unref(buf)
        print(encoding, "23 x 17 OK")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
