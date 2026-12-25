#!/usr/bin/env python3
"""Minimal strict X11 protocol server and framebuffer oracle for testing METAFONT's X11 window.

Validates every client request (opcodes, lengths, resource IDs, value masks, drawables, GCs,
colormaps) and responds with standard 32-byte X11 error packets on invalid requests.
"""
import array
import os
import re
import socket
import struct
import threading

# Predefined X11 atoms
PREDEFINED_ATOMS = {
    'PRIMARY': 1, 'SECONDARY': 2, 'ARC': 3, 'ATOM': 4, 'BITMAP': 5, 'CARDINAL': 6,
    'COLORMAP': 7, 'CURSOR': 8, 'CUT_BUFFER0': 9, 'RESOURCE_MANAGER': 23,
    'RGB_COLOR_MAP': 24, 'STRING': 31, 'VISUALID': 32, 'WINDOW': 33,
    'WM_COMMAND': 34, 'WM_HINTS': 35, 'WM_CLIENT_MACHINE': 36, 'WM_ICON_NAME': 37,
    'WM_ICON_SIZE': 38, 'WM_NAME': 39, 'WM_NORMAL_HINTS': 40, 'WM_SIZE_HINTS': 41,
    'WM_ZOOM_HINTS': 42, 'WM_CLASS': 67, 'WM_TRANSIENT_FOR': 68,
}

# Standard X11 named colors (16-bit RGB)
NAMED_COLORS = {
    'black': (0x0000, 0x0000, 0x0000),
    'white': (0xffff, 0xffff, 0xffff),
    'red': (0xffff, 0x0000, 0x0000),
    'green': (0x0000, 0xffff, 0x0000),
    'blue': (0x0000, 0x0000, 0xffff),
    'yellow': (0xffff, 0xffff, 0x0000),
    'cyan': (0x0000, 0xffff, 0xffff),
    'magenta': (0xffff, 0x0000, 0xffff),
    'navy': (0x0000, 0x0000, 0x8080),
    'gray': (0xbebe, 0xbebe, 0xbebe),
    'grey': (0xbebe, 0xbebe, 0xbebe),
    'ivory': (0xffff, 0xffff, 0xf0f0),
    'darkgreen': (0x0000, 0x6464, 0x0000),
    'darkslategray': (0x2f2f, 0x4f4f, 0x4f4f),
}

# X11 error codes
ERR_REQUEST = 1
ERR_VALUE = 2
ERR_WINDOW = 3
ERR_PIXMAP = 4
ERR_ATOM = 5
ERR_MATCH = 7
ERR_DRAWABLE = 9
ERR_COLOR = 12
ERR_GC = 13
ERR_IDCHOICE = 14
ERR_NAME = 15
ERR_LENGTH = 16


def _pad4(n):
    return (4 - (n & 3)) & 3


def _popcount(v):
    return bin(v).count('1')


class Drawable:
    def __init__(self, xid, kind, width, height, depth, bg_pixel=0):
        self.xid = xid
        self.kind = kind  # 'window' or 'pixmap'
        self.width = width
        self.height = height
        self.depth = depth
        self.bg_pixel = bg_pixel
        self.border_pixel = 0
        self.border_width = 0
        self.x = 0
        self.y = 0
        self.event_mask = 0
        self.backing_store = 0
        self.mapped = False
        self.props = {}  # atom_id -> (type_atom, format, bytes)
        self.pixels = array.array('I', [bg_pixel]) * (width * height)

    def fill_rect(self, x, y, w, h, pixel):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        span = x1 - x0
        row_fill = array.array('I', [pixel]) * span
        width = self.width
        pix = self.pixels
        for r in range(y0, y1):
            off = r * width + x0
            pix[off:off + span] = row_fill

    def set_pixel(self, x, y, pixel):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[y * self.width + x] = pixel

    def draw_line(self, x0, y0, x1, y1, pixel):
        if y0 == y1:
            lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
            self.fill_rect(lo, y0, hi - lo + 1, 1, pixel)
            return
        if x0 == x1:
            lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
            self.fill_rect(x0, lo, 1, hi - lo + 1, pixel)
            return
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        cx, cy = x0, y0
        while True:
            self.set_pixel(cx, cy, pixel)
            if cx == x1 and cy == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                cx += sx
            if e2 < dx:
                err += dx
                cy += sy

    def resize(self, new_w, new_h):
        old_w, old_h, old_pix = self.width, self.height, self.pixels
        new_pix = array.array('I', [self.bg_pixel]) * (new_w * new_h)
        cw = min(old_w, new_w)
        ch = min(old_h, new_h)
        for r in range(ch):
            new_pix[r * new_w:r * new_w + cw] = old_pix[r * old_w:r * old_w + cw]
        self.width = new_w
        self.height = new_h
        self.pixels = new_pix

    def snapshot(self):
        return (self.width, self.height, array.array('I', self.pixels))


class GC:
    def __init__(self, xid, depth, fg=0, bg=1, func=3, line_width=0, graphics_exposures=1):
        self.xid = xid
        self.depth = depth
        self.fg = fg
        self.bg = bg
        self.func = func
        self.line_width = line_width
        self.graphics_exposures = graphics_exposures


class FakeXServer:
    """In-process strict X11 protocol server listening on a Unix or TCP socket."""

    def __init__(
        self,
        unix_path=None,
        tcp_host=None,
        tcp_port=0,
        depth=24,
        root_width=1280,
        root_height=1024,
        reply_byte_order='auto',  # 'auto', '<', '>'
        image_byte_order=0,       # 0=LSBFirst, 1=MSBFirst
        max_request_len=65535,
        expected_cookie=None,     # bytes or None
        resource_manager=None,    # str or None
        close_after_requests=None,
        on_copy_area=None,        # callback(server, conn, win_id, copy_count)
    ):
        self.unix_path = unix_path
        self.tcp_host = tcp_host
        self.tcp_port = tcp_port
        self.depth = depth
        self.root_width = root_width
        self.root_height = root_height
        self.reply_byte_order = reply_byte_order
        self.image_byte_order = image_byte_order
        self.max_request_len = max_request_len
        self.expected_cookie = expected_cookie
        self.resource_manager = resource_manager
        self.close_after_requests = close_after_requests
        self.on_copy_area = on_copy_area

        self.rid_base = 0x00400000
        self.rid_mask = 0x001fffff
        self.root_id = 0x00000100
        self.colormap_id = 0x00000020
        self.root_visual = 0x00000021

        if depth == 8:
            self.visual_class = 3  # PseudoColor
            self.red_mask = self.green_mask = self.blue_mask = 0
            self.black_pixel = 0
            self.white_pixel = 1
            self._next_cmap_idx = 2
        elif depth == 16:
            self.visual_class = 4  # TrueColor
            self.red_mask, self.green_mask, self.blue_mask = 0xf800, 0x07e0, 0x001f
            self.black_pixel = 0x0000
            self.white_pixel = 0xffff
        else:
            self.visual_class = 4  # TrueColor
            self.red_mask, self.green_mask, self.blue_mask = 0xff0000, 0x00ff00, 0x0000ff
            self.black_pixel = 0x000000
            self.white_pixel = 0xffffff

        self._lock = threading.Lock()
        self.atoms_by_name = dict(PREDEFINED_ATOMS)
        self.atoms_by_id = {v: k for k, v in PREDEFINED_ATOMS.items()}
        self._next_atom = 200

        self.drawables = {}
        self.gcs = {}
        self.windows_created = []
        self.requests = []       # list of (seq, opcode, length_words)
        self.errors = []         # list of (seq, opcode, err_code, bad_value)
        self.snapshots = []      # list of (wid, width, height, pixels) after each CopyArea to window
        self.connections = 0
        self.auth_failures = 0
        self.copy_area_count = 0

        root = Drawable(self.root_id, 'window', root_width, root_height, depth, self.white_pixel)
        root.mapped = True
        if resource_manager is not None:
            root.props[23] = (31, 8, resource_manager.encode('latin-1'))
        self.drawables[self.root_id] = root

        self._sock = None
        self._stop = threading.Event()
        self._thread = None
        self._client_threads = []
        self._active_conn = None
        self._active_re = '<'

    def start(self):
        if self.unix_path:
            if os.path.exists(self.unix_path):
                os.unlink(self.unix_path)
            self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._sock.bind(self.unix_path)
        else:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._sock.bind((self.tcp_host or '127.0.0.1', self.tcp_port))
            self.tcp_port = self._sock.getsockname()[1]
        self._sock.listen(8)
        self._sock.settimeout(0.05)
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2.0)
        for t in self._client_threads:
            t.join(timeout=2.0)
        if self.unix_path and os.path.exists(self.unix_path):
            try:
                os.unlink(self.unix_path)
            except OSError:
                pass

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            t = threading.Thread(target=self._serve_client, args=(conn,), daemon=True)
            t.start()
            self._client_threads.append(t)

    def _recv_exact(self, conn, n):
        buf = bytearray()
        while len(buf) < n:
            chunk = conn.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)

    def _alloc_rgb_pixel(self, r16, g16, b16):
        if self.depth == 8:
            if r16 == 0 and g16 == 0 and b16 == 0:
                return self.black_pixel
            if r16 == 0xffff and g16 == 0xffff and b16 == 0xffff:
                return self.white_pixel
            idx = self._next_cmap_idx
            self._next_cmap_idx = min(255, idx + 1)
            return idx
        if self.depth == 16:
            return ((r16 >> 11) << 11) | ((g16 >> 10) << 5) | (b16 >> 11)
        return ((r16 >> 8) << 16) | ((g16 >> 8) << 8) | (b16 >> 8)

    def _build_setup_success(self, re_end):
        vendor = b'FakeXServer'
        vpad = _pad4(len(vendor))
        # Formats: 1-bit + root depth
        bpp = {8: 8, 16: 16, 24: 32, 32: 32}[self.depth]
        formats = (
            struct.pack('BBB5x', 1, 1, 32)
            + struct.pack('BBB5x', self.depth, bpp, 32)
        )
        visual = struct.pack(
            re_end + 'IBBHIII4x',
            self.root_visual, self.visual_class, 8,
            256 if self.depth != 16 else 64,
            self.red_mask, self.green_mask, self.blue_mask,
        )
        depth_hdr = struct.pack(re_end + 'BxH4x', self.depth, 1) + visual
        screen = struct.pack(
            re_end + 'IIIIIHHHHHHIBBBB',
            self.root_id, self.colormap_id, self.white_pixel, self.black_pixel, 0,
            self.root_width, self.root_height, 300, 240, 1, 1,
            self.root_visual, 1, 0, self.depth, 1,
        ) + depth_hdr
        body = struct.pack(
            re_end + 'IIIIHHBBBBBBBB4x',
            11000000, self.rid_base, self.rid_mask, 256,
            len(vendor), self.max_request_len,
            1, 2, self.image_byte_order, 0, 32, 32, 8, 255,
        ) + vendor + (b'\x00' * vpad) + formats + screen
        assert len(body) % 4 == 0
        hdr = struct.pack(re_end + 'BBHHH', 1, 0, 11, 0, len(body) // 4)
        return hdr + body

    def _build_setup_failed(self, re_end, reason):
        rb = reason.encode('ascii')
        rpad = _pad4(len(rb))
        words = (len(rb) + rpad) // 4
        return struct.pack(re_end + 'BBHHH', 0, len(rb), 11, 0, words) + rb + (b'\x00' * rpad)

    def _send_error(self, conn, re_end, seq, opcode, code, bad_val=0, minor=0):
        self.errors.append((seq, opcode, code, bad_val))
        pkt = struct.pack(re_end + 'BBHIHB21x', 0, code, seq & 0xffff, bad_val & 0xffffffff, minor, opcode)
        conn.sendall(pkt)

    def send_expose(self, conn, re_end, seq, wid, x, y, w, h, count=0):
        pkt = struct.pack(re_end + 'BBHIHHHHH14x', 12, 0, seq & 0xffff, wid, x, y, w, h, count)
        conn.sendall(pkt)

    def send_map_notify(self, conn, re_end, seq, wid):
        pkt = struct.pack(re_end + 'BBHIIB19x', 19, 0, seq & 0xffff, wid, wid, 0)
        conn.sendall(pkt)

    def send_configure_notify(self, conn, re_end, seq, wid, x, y, w, h, bw=1):
        pkt = struct.pack(re_end + 'BBHIIIhhHHHB5x', 22, 0, seq & 0xffff, wid, wid, 0, x, y, w, h, bw, 0)
        conn.sendall(pkt)

    def send_wm_delete(self, conn, re_end, seq, wid):
        wm_proto = self.atoms_by_name.get('WM_PROTOCOLS', 0)
        wm_del = self.atoms_by_name.get('WM_DELETE_WINDOW', 0)
        pkt = struct.pack(re_end + 'BBHII5I', 33, 32, seq & 0xffff, wid, wm_proto, wm_del, 0, 0, 0, 0)
        conn.sendall(pkt)

    def damage_window(self, wid, fill_pixel=0x123456):
        """Overwrites window framebuffer (simulating obscuration) and queues an Expose event."""
        with self._lock:
            win = self.drawables.get(wid)
            conn = self._active_conn
            re_end = self._active_re
            if win is None or conn is None:
                return
            win.fill_rect(0, 0, win.width, win.height, fill_pixel)
            self.send_expose(conn, re_end, 0, wid, 0, 0, win.width, win.height, 0)

    def resize_window(self, wid, new_w, new_h):
        """Resizes a window and sends ConfigureNotify + Expose."""
        with self._lock:
            win = self.drawables.get(wid)
            conn = self._active_conn
            re_end = self._active_re
            if win is None or conn is None:
                return
            win.resize(new_w, new_h)
            self.send_configure_notify(conn, re_end, 0, wid, win.x, win.y, new_w, new_h, win.border_width)
            self.send_expose(conn, re_end, 0, wid, 0, 0, new_w, new_h, 0)

    def _valid_new_id(self, xid):
        if (xid & ~self.rid_mask) != self.rid_base:
            return False
        return xid not in self.drawables and xid not in self.gcs

    def _serve_client(self, conn):
        self.connections += 1
        try:
            hdr = self._recv_exact(conn, 12)
            if hdr is None:
                return
            order_b = hdr[0:1]
            if order_b == b'l':
                ce = '<'
            elif order_b == b'B':
                ce = '>'
            else:
                return
            re_end = ce if self.reply_byte_order == 'auto' else self.reply_byte_order
            maj, mino, nlen, dlen = struct.unpack(ce + 'HHHH', hdr[2:10])
            auth_name = self._recv_exact(conn, nlen)
            if auth_name is None or self._recv_exact(conn, _pad4(nlen)) is None:
                return
            auth_data = self._recv_exact(conn, dlen)
            if auth_data is None or self._recv_exact(conn, _pad4(dlen)) is None:
                return
            if maj != 11:
                conn.sendall(self._build_setup_failed(re_end, 'unsupported protocol version'))
                return
            if self.expected_cookie is not None:
                if auth_name != b'MIT-MAGIC-COOKIE-1' or auth_data != self.expected_cookie:
                    self.auth_failures += 1
                    conn.sendall(self._build_setup_failed(re_end, 'Invalid MIT-MAGIC-COOKIE-1 key'))
                    return
            conn.sendall(self._build_setup_success(re_end))
            with self._lock:
                self._active_conn = conn
                self._active_re = re_end

            seq = 0
            while not self._stop.is_set():
                rhdr = self._recv_exact(conn, 4)
                if rhdr is None:
                    break
                opcode, data_b, length = struct.unpack(ce + 'BBH', rhdr)
                seq = (seq + 1) & 0xffff
                if length == 0 or length > self.max_request_len:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH, length)
                    break
                body = self._recv_exact(conn, (length - 1) * 4)
                if body is None:
                    break
                self.requests.append((seq, opcode, length))
                if self.close_after_requests is not None and len(self.requests) >= self.close_after_requests:
                    break
                self._dispatch(conn, ce, re_end, seq, opcode, data_b, length, body)
        except OSError:
            pass
        finally:
            with self._lock:
                if self._active_conn is conn:
                    self._active_conn = None
            try:
                conn.close()
            except OSError:
                pass

    def _dispatch(self, conn, ce, re_end, seq, opcode, data_b, length, body):
        with self._lock:
            if opcode == 1:  # CreateWindow
                if length < 8:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, parent, x, y, w, h, bw, wclass, visual, mask = struct.unpack(ce + 'IIhhHHHHII', body[:28])
                nvals = _popcount(mask)
                if length != 8 + nvals:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                if not self._valid_new_id(wid):
                    self._send_error(conn, re_end, seq, opcode, ERR_IDCHOICE, wid)
                    return
                if parent not in self.drawables or self.drawables[parent].kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, parent)
                    return
                if w == 0 or h == 0 or wclass not in (0, 1, 2):
                    self._send_error(conn, re_end, seq, opcode, ERR_VALUE, w if w == 0 else h)
                    return
                vals = struct.unpack(ce + f'{nvals}I', body[28:28 + 4 * nvals])
                vmap = {}
                vi = 0
                for bit in range(15):
                    if mask & (1 << bit):
                        vmap[1 << bit] = vals[vi]
                        vi += 1
                wdepth = self.drawables[parent].depth if data_b == 0 else data_b
                win = Drawable(wid, 'window', w, h, wdepth, vmap.get(0x0002, self.white_pixel))
                win.x, win.y, win.border_width = x, y, bw
                win.border_pixel = vmap.get(0x0008, self.black_pixel)
                win.backing_store = vmap.get(0x0040, 0)
                win.event_mask = vmap.get(0x0800, 0)
                self.drawables[wid] = win
                self.windows_created.append(wid)

            elif opcode == 2:  # ChangeWindowAttributes
                if length < 3:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, mask = struct.unpack(ce + 'II', body[:8])
                nvals = _popcount(mask)
                if length != 3 + nvals:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                win = self.drawables.get(wid)
                if not win or win.kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, wid)
                    return
                vals = struct.unpack(ce + f'{nvals}I', body[8:8 + 4 * nvals])
                vi = 0
                for bit in range(15):
                    if mask & (1 << bit):
                        b = 1 << bit
                        if b == 0x0002:
                            win.bg_pixel = vals[vi]
                        elif b == 0x0040:
                            win.backing_store = vals[vi]
                        elif b == 0x0800:
                            win.event_mask = vals[vi]
                        vi += 1

            elif opcode == 4:  # DestroyWindow
                if length != 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, = struct.unpack(ce + 'I', body[:4])
                if wid not in self.drawables or self.drawables[wid].kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, wid)
                    return
                del self.drawables[wid]

            elif opcode == 8:  # MapWindow
                if length != 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, = struct.unpack(ce + 'I', body[:4])
                win = self.drawables.get(wid)
                if not win or win.kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, wid)
                    return
                win.mapped = True
                if win.event_mask & 0x00020000:  # StructureNotifyMask
                    self.send_map_notify(conn, re_end, seq, wid)
                if win.event_mask & 0x00008000:  # ExposureMask
                    self.send_expose(conn, re_end, seq, wid, 0, 0, win.width, win.height, 0)

            elif opcode == 14:  # GetGeometry
                if length != 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                did, = struct.unpack(ce + 'I', body[:4])
                d = self.drawables.get(did)
                if not d:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, did)
                    return
                rep = struct.pack(
                    re_end + 'BBHIIhhHHH10x',
                    1, d.depth, seq, 0, self.root_id, d.x, d.y, d.width, d.height, d.border_width,
                )
                conn.sendall(rep)

            elif opcode == 16:  # InternAtom
                if length < 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                nlen, = struct.unpack(ce + 'H', body[:2])
                if length != 2 + (nlen + _pad4(nlen)) // 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                name = body[4:4 + nlen].decode('latin-1')
                atom = self.atoms_by_name.get(name, 0)
                if atom == 0 and data_b == 0:
                    atom = self._next_atom
                    self._next_atom += 1
                    self.atoms_by_name[name] = atom
                    self.atoms_by_id[atom] = name
                conn.sendall(struct.pack(re_end + 'BBHII20x', 1, 0, seq, 0, atom))

            elif opcode == 18:  # ChangeProperty
                if length < 6:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, prop, typ, fmt, nitems = struct.unpack(ce + 'IIIB3xI', body[:20])
                if fmt not in (8, 16, 32):
                    self._send_error(conn, re_end, seq, opcode, ERR_VALUE, fmt)
                    return
                dbytes = nitems * (fmt // 8)
                if length != 6 + (dbytes + _pad4(dbytes)) // 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                win = self.drawables.get(wid)
                if not win or win.kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, wid)
                    return
                raw = body[20:20 + dbytes]
                if data_b == 0:  # Replace
                    win.props[prop] = (typ, fmt, raw)
                elif data_b == 2:  # Append
                    old = win.props.get(prop, (typ, fmt, b''))[2]
                    win.props[prop] = (typ, fmt, old + raw)
                elif data_b == 1:  # Prepend
                    old = win.props.get(prop, (typ, fmt, b''))[2]
                    win.props[prop] = (typ, fmt, raw + old)
                else:
                    self._send_error(conn, re_end, seq, opcode, ERR_VALUE, data_b)

            elif opcode == 20:  # GetProperty
                if length != 6:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, prop, typ, loff, llen = struct.unpack(ce + 'IIIII', body[:20])
                win = self.drawables.get(wid)
                if not win or win.kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, wid)
                    return
                entry = win.props.get(prop)
                if not entry or (typ != 0 and entry[0] != typ):
                    conn.sendall(struct.pack(re_end + 'BBHIIII12x', 1, 0, seq, 0, entry[0] if entry else 0, 0, 0))
                    return
                ptyp, pfmt, pdata = entry
                start = loff * 4
                if start > len(pdata):
                    self._send_error(conn, re_end, seq, opcode, ERR_VALUE, loff)
                    return
                chunk = pdata[start:start + llen * 4]
                after = len(pdata) - (start + len(chunk))
                pad = _pad4(len(chunk))
                vlen = len(chunk) // (pfmt // 8)
                extra_words = (len(chunk) + pad) // 4
                rep = struct.pack(re_end + 'BBHIIII12x', 1, pfmt, seq, extra_words, ptyp, after, vlen) + chunk + (b'\x00' * pad)
                conn.sendall(rep)
                if data_b != 0 and after == 0:
                    del win.props[prop]

            elif opcode == 43:  # GetInputFocus
                if length != 1:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                conn.sendall(struct.pack(re_end + 'BBHII20x', 1, 1, seq, 0, self.root_id))

            elif opcode == 53:  # CreatePixmap
                if length != 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                pid, did, w, h = struct.unpack(ce + 'IIHH', body[:12])
                if not self._valid_new_id(pid):
                    self._send_error(conn, re_end, seq, opcode, ERR_IDCHOICE, pid)
                    return
                if did not in self.drawables:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, did)
                    return
                if w == 0 or h == 0 or data_b not in (1, self.depth):
                    self._send_error(conn, re_end, seq, opcode, ERR_VALUE, w if w == 0 else data_b)
                    return
                self.drawables[pid] = Drawable(pid, 'pixmap', w, h, data_b, 0)

            elif opcode == 54:  # FreePixmap
                if length != 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                pid, = struct.unpack(ce + 'I', body[:4])
                if pid not in self.drawables or self.drawables[pid].kind != 'pixmap':
                    self._send_error(conn, re_end, seq, opcode, ERR_PIXMAP, pid)
                    return
                del self.drawables[pid]

            elif opcode == 55:  # CreateGC
                if length < 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                cid, did, mask = struct.unpack(ce + 'III', body[:12])
                nvals = _popcount(mask)
                if length != 4 + nvals:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                if not self._valid_new_id(cid):
                    self._send_error(conn, re_end, seq, opcode, ERR_IDCHOICE, cid)
                    return
                d = self.drawables.get(did)
                if not d:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, did)
                    return
                gc = GC(cid, d.depth)
                self._apply_gc_values(gc, mask, struct.unpack(ce + f'{nvals}I', body[12:12 + 4 * nvals]))
                self.gcs[cid] = gc

            elif opcode == 56:  # ChangeGC
                if length < 3:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                cid, mask = struct.unpack(ce + 'II', body[:8])
                nvals = _popcount(mask)
                if length != 3 + nvals:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                gc = self.gcs.get(cid)
                if not gc:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                self._apply_gc_values(gc, mask, struct.unpack(ce + f'{nvals}I', body[8:8 + 4 * nvals]))

            elif opcode == 60:  # FreeGC
                if length != 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                cid, = struct.unpack(ce + 'I', body[:4])
                if cid not in self.gcs:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                del self.gcs[cid]

            elif opcode == 61:  # ClearArea
                if length != 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                wid, x, y, w, h = struct.unpack(ce + 'IhhHH', body[:12])
                win = self.drawables.get(wid)
                if not win or win.kind != 'window':
                    self._send_error(conn, re_end, seq, opcode, ERR_WINDOW, wid)
                    return
                rw = win.width - x if w == 0 else w
                rh = win.height - y if h == 0 else h
                win.fill_rect(x, y, rw, rh, win.bg_pixel)
                if data_b != 0 and (win.event_mask & 0x00008000):
                    self.send_expose(conn, re_end, seq, wid, x, y, rw, rh, 0)

            elif opcode == 62:  # CopyArea
                if length != 7:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                sid, did, cid, sx, sy, dx, dy, w, h = struct.unpack(ce + 'IIIhhhhHH', body[:24])
                src = self.drawables.get(sid)
                dst = self.drawables.get(did)
                gc = self.gcs.get(cid)
                if not src or not dst:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, sid if not src else did)
                    return
                if not gc:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                if src.depth != dst.depth:
                    self._send_error(conn, re_end, seq, opcode, ERR_MATCH)
                    return
                self._copy_area(src, dst, sx, sy, dx, dy, w, h)
                if dst.kind == 'window':
                    self.copy_area_count += 1
                    self.snapshots.append((did, *dst.snapshot()))
                    if self.on_copy_area:
                        self.on_copy_area(self, conn, re_end, seq, did, self.copy_area_count)

            elif opcode == 63:  # CopyPlane
                if length != 8:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                sid, did, cid, sx, sy, dx, dy, w, h, plane = struct.unpack(ce + 'IIIhhhhHHI', body[:28])
                src = self.drawables.get(sid)
                dst = self.drawables.get(did)
                gc = self.gcs.get(cid)
                if not src or not dst:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, sid if not src else did)
                    return
                if not gc:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                if _popcount(plane) != 1:
                    self._send_error(conn, re_end, seq, opcode, ERR_VALUE, plane)
                    return
                for r in range(h):
                    sr, dr = sy + r, dy + r
                    if 0 <= sr < src.height and 0 <= dr < dst.height:
                        for c in range(w):
                            sc, dc = sx + c, dx + c
                            if 0 <= sc < src.width and 0 <= dc < dst.width:
                                bit = src.pixels[sr * src.width + sc] & plane
                                dst.pixels[dr * dst.width + dc] = gc.fg if bit else gc.bg
                if dst.kind == 'window':
                    self.copy_area_count += 1
                    self.snapshots.append((did, *dst.snapshot()))
                    if self.on_copy_area:
                        self.on_copy_area(self, conn, re_end, seq, did, self.copy_area_count)

            elif opcode == 65:  # PolyLine
                if length < 3:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                did, cid = struct.unpack(ce + 'II', body[:8])
                d = self.drawables.get(did)
                gc = self.gcs.get(cid)
                if not d:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, did)
                    return
                if not gc:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                npts = length - 3
                pts = [struct.unpack(ce + 'hh', body[8 + 4 * i:12 + 4 * i]) for i in range(npts)]
                for i in range(len(pts) - 1):
                    x0, y0 = pts[i]
                    x1, y1 = pts[i + 1]
                    if data_b == 1:  # Previous
                        x1 += x0
                        y1 += y0
                        pts[i + 1] = (x1, y1)
                    d.draw_line(x0, y0, x1, y1, gc.fg)

            elif opcode == 66:  # PolySegment
                if length < 3 or (length - 3) % 2 != 0:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                did, cid = struct.unpack(ce + 'II', body[:8])
                d = self.drawables.get(did)
                gc = self.gcs.get(cid)
                if not d:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, did)
                    return
                if not gc:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                nsegs = (length - 3) // 2
                for i in range(nsegs):
                    x0, y0, x1, y1 = struct.unpack(ce + 'hhhh', body[8 + 8 * i:16 + 8 * i])
                    d.draw_line(x0, y0, x1, y1, gc.fg)

            elif opcode == 70:  # PolyFillRectangle
                if length < 3 or (length - 3) % 2 != 0:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                did, cid = struct.unpack(ce + 'II', body[:8])
                d = self.drawables.get(did)
                gc = self.gcs.get(cid)
                if not d:
                    self._send_error(conn, re_end, seq, opcode, ERR_DRAWABLE, did)
                    return
                if not gc:
                    self._send_error(conn, re_end, seq, opcode, ERR_GC, cid)
                    return
                if d.depth != gc.depth:
                    self._send_error(conn, re_end, seq, opcode, ERR_MATCH)
                    return
                nrects = (length - 3) // 2
                for i in range(nrects):
                    rx, ry, rw, rh = struct.unpack(ce + 'hhHH', body[8 + 8 * i:16 + 8 * i])
                    d.fill_rect(rx, ry, rw, rh, gc.fg)

            elif opcode == 84:  # AllocColor
                if length != 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                cmap, r, g, b = struct.unpack(ce + 'IHHH2x', body[:12])
                if cmap != self.colormap_id:
                    self._send_error(conn, re_end, seq, opcode, ERR_COLOR, cmap)
                    return
                pix = self._alloc_rgb_pixel(r, g, b)
                conn.sendall(struct.pack(re_end + 'BBHIHHH2xI12x', 1, 0, seq, 0, r, g, b, pix))

            elif opcode == 85:  # AllocNamedColor
                if length < 3:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                cmap, nlen = struct.unpack(ce + 'IH2x', body[:8])
                if length != 3 + (nlen + _pad4(nlen)) // 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                if cmap != self.colormap_id:
                    self._send_error(conn, re_end, seq, opcode, ERR_COLOR, cmap)
                    return
                cname = body[8:8 + nlen].decode('latin-1').strip().lower()
                rgb = NAMED_COLORS.get(cname)
                if rgb is None:
                    self._send_error(conn, re_end, seq, opcode, ERR_NAME)
                    return
                r, g, b = rgb
                pix = self._alloc_rgb_pixel(r, g, b)
                conn.sendall(struct.pack(re_end + 'BBHIIHHHHHH8x', 1, 0, seq, 0, pix, r, g, b, r, g, b))

            elif opcode == 98:  # QueryExtension
                if length < 2:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                nlen, = struct.unpack(ce + 'H', body[:2])
                if length != 2 + (nlen + _pad4(nlen)) // 4:
                    self._send_error(conn, re_end, seq, opcode, ERR_LENGTH)
                    return
                conn.sendall(struct.pack(re_end + 'BBHIBBBB20x', 1, 0, seq, 0, 0, 0, 0, 0))

            elif opcode == 127:  # NoOperation
                pass

            else:
                self._send_error(conn, re_end, seq, opcode, ERR_REQUEST)

    def _apply_gc_values(self, gc, mask, vals):
        vi = 0
        for bit in range(23):
            if mask & (1 << bit):
                b = 1 << bit
                if b == 0x0001:
                    gc.func = vals[vi]
                elif b == 0x0004:
                    gc.fg = vals[vi]
                elif b == 0x0008:
                    gc.bg = vals[vi]
                elif b == 0x0010:
                    gc.line_width = vals[vi]
                elif b == 0x10000:
                    gc.graphics_exposures = vals[vi]
                vi += 1

    def _copy_area(self, src, dst, sx, sy, dx, dy, w, h):
        # Compute clipped overlap
        if sx < 0:
            dx -= sx; w += sx; sx = 0
        if sy < 0:
            dy -= sy; h += sy; sy = 0
        if dx < 0:
            sx -= dx; w += dx; dx = 0
        if dy < 0:
            sy -= dy; h += dy; dy = 0
        w = min(w, src.width - sx, dst.width - dx)
        h = min(h, src.height - sy, dst.height - dy)
        if w <= 0 or h <= 0:
            return
        for r in range(h):
            soff = (sy + r) * src.width + sx
            doff = (dy + r) * dst.width + dx
            dst.pixels[doff:doff + w] = src.pixels[soff:soff + w]


def make_xauthority(entries):
    """Encodes a list of (family:int, addr:bytes, num:bytes, name:bytes, data:bytes) to .Xauthority bytes."""
    out = bytearray()
    for fam, addr, num, name, data in entries:
        out += struct.pack('>H', fam)
        for field in (addr, num, name, data):
            out += struct.pack('>H', len(field)) + field
    return bytes(out)


def render_trap_log(log_text, width, height, fg_pixel, bg_pixel):
    """Computes the expected framebuffer snapshots after each UPDATESCREEN from a trap screen log."""
    fb = Drawable(0, 'oracle', width, height, 24, bg_pixel)
    snapshots = []
    re_blank = re.compile(r'Calling BLANKRECTANGLE\((\d+),(\d+),(\d+),(\d+)\)')
    re_paint = re.compile(r'Calling PAINTROW\((\d+),([01]);([0-9,]+)\)')
    for line in log_text.splitlines():
        m = re_blank.search(line)
        if m:
            l, r, t, b = map(int, m.groups())
            fb.fill_rect(l, t, r - l, b - t, bg_pixel)
            continue
        m = re_paint.search(line)
        if m:
            row = int(m.group(1))
            color = int(m.group(2))
            cols = [int(x) for x in m.group(3).split(',')]
            for i in range(len(cols) - 1):
                a, b = cols[i], cols[i + 1]
                fb.fill_rect(a, row, b - a, 1, fg_pixel if color else bg_pixel)
                color = 1 - color
            continue
        if 'Calling UPDATESCREEN' in line:
            snapshots.append(fb.snapshot())
    return snapshots
