"""Generate an opaque touch icon without external dependencies."""
import struct
import zlib


def png():
    def chunk(tag, data):
        return (struct.pack('>I',len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag+data)))

    def pixel(x,y):
        radius = abs(x-96)+abs(y-96)
        return bytes((230,188,117) if 62 <= radius <= 74 or radius < 31 else (23,31,38))

    rows = b''.join(b'\0'+b''.join(pixel(x,y) for x in range(192)) for y in range(192))
    return (b'\x89PNG\r\n\x1a\n'
            +chunk(b'IHDR',struct.pack('>IIBBBBB',192,192,8,2,0,0,0))
            +chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))
