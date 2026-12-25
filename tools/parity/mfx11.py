#!/usr/bin/env python3
"""Comprehensive test suite for METAFONT's pure-Blood X11 window against FakeXServer.

Compares the X11 server's window framebuffer pixel-for-pixel against the reference image
reconstructed from METAFONT's own `trap` screen log (`BLANKRECTANGLE` / `PAINTROW`).
"""
import os
import socket
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xserver import (
    FakeXServer,
    make_xauthority,
    render_trap_log,
    ERR_REQUEST,
    ERR_VALUE,
    ERR_WINDOW,
    ERR_DRAWABLE,
    ERR_COLOR,
    ERR_GC,
    ERR_IDCHOICE,
    ERR_NAME,
    ERR_LENGTH,
)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_BIN_DIR = os.path.join(ROOT, 'texlive-release/bin/mfx11')


def build_base(bin_dir, work_dir):
    """Dumps a Blood-format mf.base once for the test run."""
    p = subprocess.run(
        [os.path.join(bin_dir, 'mf'), '-ini', '-interaction=nonstopmode', r'\input mf; dump'],
        cwd=work_dir, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30,
    )
    base_path = os.path.join(work_dir, 'mf.base')
    assert p.returncode == 0 and os.path.exists(base_path), f'failed to build mf.base:\n{p.stdout}\n{p.stderr}'
    return base_path


_BASE_PATH = None


def run_mf(bin_dir, prog, mf_code, env_extra=None, extra_args=()):
    """Runs `prog` in a fresh temporary directory with `mf_code` in `job.mf`."""
    with tempfile.TemporaryDirectory(prefix='mfx11_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        src = os.path.join(tmp, 'job.mf')
        with open(src, 'w') as f:
            f.write(mf_code)
        env = dict(os.environ)
        for k in ('DISPLAY', 'MFTERM', 'TERM', 'XAUTHORITY', 'XENVIRONMENT', 'XAPPLRESDIR'):
            env.pop(k, None)
        env['HOME'] = tmp
        env['SOURCE_DATE_EPOCH'] = '1700000000'
        env['FORCE_SOURCE_DATE'] = '1'
        env['TZ'] = 'UTC'
        if env_extra:
            env.update(env_extra)
        base_args = [f'-base={_BASE_PATH}'] if _BASE_PATH else []
        cmd = [os.path.join(bin_dir, prog), *base_args, '-interaction=nonstopmode', *extra_args, 'job.mf']
        p = subprocess.run(cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30)
        log = ''
        log_path = os.path.join(tmp, 'job.log')
        if os.path.exists(log_path):
            with open(log_path, 'r', errors='replace') as f:
                log = f.read()
        return p.returncode, p.stdout, p.stderr, log


def compare_pixels(actual_snap, expected_snap, label):
    aw, ah, apix = actual_snap
    ew, eh, epix = expected_snap
    assert (aw, ah) == (ew, eh), f'{label}: size mismatch actual={(aw, ah)} expected={(ew, eh)}'
    if apix != epix:
        diffs = 0
        first = None
        for i in range(len(apix)):
            if apix[i] != epix[i]:
                diffs += 1
                if first is None:
                    first = (i % aw, i // aw, apix[i], epix[i])
        raise AssertionError(f'{label}: {diffs} pixel diffs; first at (x={first[0]},y={first[1]}): got={hex(first[2])} want={hex(first[3])}')


def find_free_tcp_display():
    for d in range(20, 80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(('127.0.0.1', 6000 + d))
            s.close()
            return d
        except OSError:
            s.close()
    raise RuntimeError('no free TCP display port 6020..6079')


def test_server_strictness():
    """Verifies FakeXServer rejects malformed protocol requests with proper X11 error packets."""
    with tempfile.TemporaryDirectory(prefix='xsrv_strict_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        with FakeXServer(unix_path=sock_path, max_request_len=32) as srv:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            c.connect(sock_path)
            c.sendall(struct.pack('<BBHHHHH', ord('l'), 0, 11, 0, 0, 0, 0))
            hdr = c.recv(8)
            status, _, maj, mino, extra = struct.unpack('<BBHHH', hdr)
            assert status == 1 and maj == 11
            body = bytearray()
            while len(body) < extra * 4:
                body.extend(c.recv(extra * 4 - len(body)))
            rid_base, rid_mask = struct.unpack('<II', body[4:12])
            cmap = srv.colormap_id

            def recv_err():
                pkt = bytearray()
                while len(pkt) < 32:
                    pkt.extend(c.recv(32 - len(pkt)))
                assert pkt[0] == 0, f'expected error packet, got type {pkt[0]}'
                return pkt[1]

            # 1. Unknown opcode -> BadRequest
            c.sendall(struct.pack('<BBH', 250, 0, 1))
            assert recv_err() == ERR_REQUEST
            # 2. Wrong length MapWindow -> BadLength
            c.sendall(struct.pack('<BBHII', 8, 0, 3, srv.root_id, 0))
            assert recv_err() == ERR_LENGTH
            # 3. Bad ID choice on CreateWindow -> BadIDChoice
            c.sendall(struct.pack('<BBHIIhhHHHHII', 1, 0, 8, 0x99999999, srv.root_id, 0, 0, 10, 10, 0, 1, 0, 0))
            assert recv_err() == ERR_IDCHOICE
            # 4. Zero width CreateWindow -> BadValue
            wid = rid_base | 1
            c.sendall(struct.pack('<BBHIIhhHHHHII', 1, 0, 8, wid, srv.root_id, 0, 0, 0, 10, 0, 1, 0, 0))
            assert recv_err() == ERR_VALUE
            # 5. MapWindow on unknown wid -> BadWindow
            c.sendall(struct.pack('<BBHI', 8, 0, 2, rid_base | 99))
            assert recv_err() == ERR_WINDOW
            # 6. PolyFillRectangle on bad drawable -> BadDrawable
            c.sendall(struct.pack('<BBHIIhhHH', 70, 0, 5, rid_base | 99, rid_base | 2, 0, 0, 1, 1))
            assert recv_err() == ERR_DRAWABLE
            # 7. Create valid window, then PolyFillRectangle with bad GC -> BadGC
            c.sendall(struct.pack('<BBHIIhhHHHHII', 1, 0, 8, wid, srv.root_id, 0, 0, 20, 20, 0, 1, 0, 0))
            c.sendall(struct.pack('<BBHIIhhHH', 70, 0, 5, wid, rid_base | 77, 0, 0, 1, 1))
            assert recv_err() == ERR_GC
            # 8. AllocNamedColor unknown -> BadName
            bad = b'nosuchcolor'
            pad = (4 - len(bad) % 4) % 4
            c.sendall(struct.pack('<BBHIHH', 85, 0, 3 + (len(bad) + pad) // 4, cmap, len(bad), 0) + bad + b'\x00' * pad)
            assert recv_err() == ERR_NAME
            # 9. AllocColor bad colormap -> BadColor
            c.sendall(struct.pack('<BBHIHHHH', 84, 0, 4, 0xdeadbeef, 0, 0, 0, 0))
            assert recv_err() == ERR_COLOR
            # 10. QueryExtension + GetGeometry work cleanly
            ext = b'BIG-REQUESTS'
            c.sendall(struct.pack('<BBHHH', 98, 0, 2 + len(ext) // 4, len(ext), 0) + ext)
            rep = c.recv(32)
            assert rep[0] == 1 and rep[8] == 0
            c.sendall(struct.pack('<BBHI', 14, 0, 2, wid))
            rep = c.recv(32)
            assert rep[0] == 1
            _, _, gw, gh, _ = struct.unpack('<hhHHH', rep[12:22])
            assert (gw, gh) == (20, 20)
            c.close()
            assert len(srv.errors) == 9
    print('PASS: server_strictness')


MULTI_WIN_MF = r'''
screen_width := 200;
screen_depth := 180;
openwindow 0 from (0,0) to (100,100) at (-10,90);
openwindow 1 from (10,110) to (120,190) at (0,100);
openwindow 2 from (110,0) to (175,180) at (0,60);
% Clipped window extending past screen bounds and negative start
openwindow 3 from (-10,-5) to (40,50) at (0,30);
% Empty window
openwindow 4 from (50,50) to (50,80) at (0,0);

picture p, q, r;
p := nullpicture;
addto p contour (5,5)--(65,5)--(65,65)--(5,65)--cycle;
addto p contour (20,20)--(20,50)--(50,50)--(50,20)--cycle withweight -1;
display p inwindow 0;

% Modify p in place (tests incremental update when `there == true`)
addto p doublepath (0,35)..(35,70)..(70,35) withpen pencircle scaled 5;
display p inwindow 0;

% Second picture in window 1 (clipped on right and bottom)
q := nullpicture;
addto q contour (-5,10)--(95,10)--(95,85)--(-5,85)--cycle;
addto q contour (15,25)--(75,65)--(15,65)--cycle withweight -1;
display q inwindow 1;

% Replace window 0 with different picture (`there == false`, triggers blank + repaint)
display q inwindow 0;

% Third picture in window 2
r := nullpicture;
for i = 0 step 12 until 140:
  addto r contour (i,5)--(i+6,5)--(i+6,50)--(i,50)--cycle;
endfor
display r inwindow 2;

% Display in clipped window 3 and empty window 4
display p inwindow 3;
display p inwindow 4;
end.
'''


def test_multi_window_and_visuals(bin_dir):
    """Tests multiple windows, clipping, incremental changes, and 8/16/24/32-bit visuals + byte orders."""
    rc, out, err, trap_log = run_mf(bin_dir, 'mf', MULTI_WIN_MF, {'MFTERM': 'trap'},
                                    extra_args=('-cnf-line=screen_width=200', '-cnf-line=screen_depth=180'))
    assert rc == 0, f'trap run failed: {out}\n{err}'
    assert 'Calling BLANKRECTANGLE' in trap_log and 'Calling PAINTROW' in trap_log

    configs = [
        ('depth8_le',  8,  '<', 0),
        ('depth16_le', 16, '<', 0),
        ('depth24_le', 24, '<', 0),
        ('depth32_le', 32, '<', 0),
        ('depth24_be', 24, '>', 1),
        ('depth16_be', 16, '>', 1),
    ]
    for label, depth, rep_bo, img_bo in configs:
        with tempfile.TemporaryDirectory(prefix=f'xsrv_{label}_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
            sock_path = os.path.join(tmp, 'org.xquartz:0')
            with FakeXServer(unix_path=sock_path, depth=depth, reply_byte_order=rep_bo, image_byte_order=img_bo) as srv:
                rc, out, err, xlog = run_mf(
                    bin_dir, 'mf', MULTI_WIN_MF,
                    {'MFTERM': 'xterm', 'DISPLAY': sock_path},
                    extra_args=('-cnf-line=screen_width=200', '-cnf-line=screen_depth=180'),
                )
                assert rc == 0, f'{label}: mf failed rc={rc}\n{out}\n{err}'
                assert not srv.errors, f'{label}: X protocol errors: {srv.errors}'
                assert len(srv.windows_created) == 1
                wid = srv.windows_created[0]
                win = srv.drawables[wid]
                # Check standard ICCCM properties
                assert win.props[39][2] == b'Metafont'          # WM_NAME
                assert win.props[37][2] == b'Metafont'          # WM_ICON_NAME
                assert win.props[67][2] == b'mf\x00Metafont\x00'  # WM_CLASS
                assert 40 in win.props and len(win.props[40][2]) == 72  # WM_NORMAL_HINTS
                assert 35 in win.props and len(win.props[35][2]) == 36  # WM_HINTS
                wm_proto = srv.atoms_by_name['WM_PROTOCOLS']
                wm_del = srv.atoms_by_name['WM_DELETE_WINDOW']
                assert wm_proto in win.props
                assert struct.unpack('<I', win.props[wm_proto][2])[0] == wm_del

                expected = render_trap_log(trap_log, 200, 180, srv.black_pixel, srv.white_pixel)
                assert len(srv.snapshots) >= len(expected), f'{label}: snaps {len(srv.snapshots)} < {len(expected)}'
                for i, exp in enumerate(expected):
                    _, aw, ah, apix = srv.snapshots[i]
                    compare_pixels((aw, ah, apix), exp, f'{label} snap#{i}')
                compare_pixels(win.snapshot(), expected[-1], f'{label} final')
    print('PASS: multi_window_and_visuals (8/16/24/32-bit, LE & BE replies)')


def test_expose_redraw(bin_dir):
    """Damages the window framebuffer mid-run and sends Expose; verifies exact restoration."""
    code = r'''
openwindow 0 from (0,0) to (100,100) at (0,90);
openwindow 1 from (0,100) to (100,200) at (0,90);
picture p, q;
p := nullpicture;
addto p contour (10,10)--(80,10)--(80,80)--(10,80)--cycle;
addto p contour (25,25)--(25,65)--(65,65)--(65,25)--cycle withweight -1;
display p inwindow 0;
% Second display of unchanged p triggers zero paint_row calls (`there == true`), only update_screen!
display p inwindow 0;
q := nullpicture;
addto q contour (5,5)--(60,5)--(35,70)--cycle;
display q inwindow 1;
end.
'''
    rc, _, _, trap_log = run_mf(bin_dir, 'mf', code, {'MFTERM': 'trap'},
                                extra_args=('-cnf-line=screen_width=200', '-cnf-line=screen_depth=120'))
    assert rc == 0

    damaged = [False]
    def on_copy(srv, conn, re_end, seq, wid, count):
        # After 3rd CopyArea (openwindow 0, openwindow 1, first display p), wipe window and send Expose!
        if count == 3 and not damaged[0]:
            damaged[0] = True
            win = srv.drawables[wid]
            win.fill_rect(0, 0, win.width, win.height, 0x00abcdef)
            srv.send_expose(conn, re_end, seq, wid, 0, 0, win.width, win.height, 0)

    with tempfile.TemporaryDirectory(prefix='xsrv_expose_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        with FakeXServer(unix_path=sock_path, on_copy_area=on_copy) as srv:
            rc, out, err, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path},
                extra_args=('-cnf-line=screen_width=200', '-cnf-line=screen_depth=120'),
            )
            assert rc == 0, f'expose run failed: {out}\n{err}'
            assert not srv.errors, f'expose errors: {srv.errors}'
            assert damaged[0], 'on_copy_area damage hook did not trigger'
            wid = srv.windows_created[0]
            expected = render_trap_log(trap_log, 200, 120, srv.black_pixel, srv.white_pixel)
            compare_pixels(srv.drawables[wid].snapshot(), expected[-1], 'expose_redraw final')
    print('PASS: expose_redraw')


def test_configure_resize(bin_dir):
    """Starts with a smaller geometry window, then grows it via ConfigureNotify and verifies redraw."""
    code = r'''
openwindow 0 from (0,0) to (180,150) at (0,140);
picture p;
p := nullpicture;
addto p contour (10,10)--(160,10)--(160,130)--(10,130)--cycle;
display p inwindow 0;
display p inwindow 0;
end.
'''
    rc, _, _, trap_log = run_mf(bin_dir, 'mf', code, {'MFTERM': 'trap'},
                                extra_args=('-cnf-line=screen_width=200', '-cnf-line=screen_depth=160'))
    assert rc == 0

    resized = [False]
    def on_copy(srv, conn, re_end, seq, wid, count):
        if count == 2 and not resized[0]:
            resized[0] = True
            win = srv.drawables[wid]
            win.resize(260, 220)
            srv.send_configure_notify(conn, re_end, seq, wid, win.x, win.y, 260, 220, win.border_width)
            srv.send_expose(conn, re_end, seq, wid, 0, 0, 260, 220, 0)

    with tempfile.TemporaryDirectory(prefix='xsrv_cfg_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        with FakeXServer(unix_path=sock_path, resource_manager='Mf*geometry: 100x80+15+25\n', on_copy_area=on_copy) as srv:
            rc, out, err, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path},
                extra_args=('-cnf-line=screen_width=200', '-cnf-line=screen_depth=160'),
            )
            assert rc == 0, f'configure failed: {out}\n{err}'
            assert not srv.errors, f'configure errors: {srv.errors}'
            assert resized[0]
            wid = srv.windows_created[0]
            win = srv.drawables[wid]
            assert (win.width, win.height) == (260, 220)
            expected = render_trap_log(trap_log, 260, 220, srv.black_pixel, srv.white_pixel)
            compare_pixels(win.snapshot(), expected[-1], 'configure_resize final')
    print('PASS: configure_resize')


def test_big_rows(bin_dir):
    """Tests rows with ~250 alternating transitions against a tiny max_request_len server."""
    code = r'''
openwindow 0 from (0,0) to (40,510) at (0,35);
picture p;
p := nullpicture;
for i = 0 step 2 until 500:
  addto p contour (i,0)--(i+1,0)--(i+1,30)--(i,30)--cycle;
endfor
display p inwindow 0;
end.
'''
    rc, _, _, trap_log = run_mf(bin_dir, 'mf', code, {'MFTERM': 'trap'},
                                extra_args=('-cnf-line=screen_width=520', '-cnf-line=screen_depth=50'))
    assert rc == 0

    with tempfile.TemporaryDirectory(prefix='xsrv_bigrow_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        # Tiny max_request_len=24 words (96 bytes -> max 10 rects per PolyFillRectangle)
        with FakeXServer(unix_path=sock_path, max_request_len=24) as srv:
            rc, out, err, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path},
                extra_args=('-cnf-line=screen_width=520', '-cnf-line=screen_depth=50'),
            )
            assert rc == 0, f'big_rows failed: {out}\n{err}'
            assert not srv.errors, f'big_rows errors: {srv.errors}'
            fill_reqs = [r for r in srv.requests if r[1] == 70]
            assert len(fill_reqs) > 300, f'expected chunked PolyFillRectangle requests, got {len(fill_reqs)}'
            assert all(r[2] <= 24 for r in srv.requests), 'request exceeded max_request_len!'
            wid = srv.windows_created[0]
            expected = render_trap_log(trap_log, 520, 50, srv.black_pixel, srv.white_pixel)
            compare_pixels(srv.drawables[wid].snapshot(), expected[-1], 'big_rows final')
    print('PASS: big_rows (max_request_len=24 chunking)')


def test_transports_and_auth(bin_dir):
    """Tests TCP, launchd path, /tmp/.X11-unix/Xn, and MIT-MAGIC-COOKIE-1 auth."""
    code = r'''
openwindow 0 from (0,0) to (60,60) at (0,55);
picture p; p := nullpicture;
addto p contour (5,5)--(50,5)--(50,50)--(5,50)--cycle;
display p inwindow 0;
end.
'''
    rc, _, _, trap_log = run_mf(bin_dir, 'mf', code, {'MFTERM': 'trap'},
                                extra_args=('-cnf-line=screen_width=64', '-cnf-line=screen_depth=64'))
    assert rc == 0
    cookie = bytes(range(1, 17))
    host = socket.gethostname().encode('utf-8')

    with tempfile.TemporaryDirectory(prefix='xsrv_trans_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        # 1. TCP with IPv4 FamilyInternet MIT-MAGIC-COOKIE-1
        disp_num = find_free_tcp_display()
        xauth_tcp = os.path.join(tmp, 'xauth_tcp')
        with open(xauth_tcp, 'wb') as f:
            f.write(make_xauthority([(0, b'\x7f\x00\x00\x01', str(disp_num).encode(), b'MIT-MAGIC-COOKIE-1', cookie)]))
        with FakeXServer(tcp_host='127.0.0.1', tcp_port=6000 + disp_num, expected_cookie=cookie) as srv:
            rc, out, err, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': f'127.0.0.1:{disp_num}', 'XAUTHORITY': xauth_tcp},
                extra_args=('-cnf-line=screen_width=64', '-cnf-line=screen_depth=64'),
            )
            assert rc == 0 and not srv.errors and srv.auth_failures == 0
            wid = srv.windows_created[0]
            compare_pixels(srv.drawables[wid].snapshot(),
                           render_trap_log(trap_log, 64, 64, srv.black_pixel, srv.white_pixel)[-1], 'tcp_auth')

        # 2. Launchd path with FamilyLocal MIT-MAGIC-COOKIE-1
        launchd_sock = os.path.join(tmp, 'org.xquartz:0')
        xauth_loc = os.path.join(tmp, 'xauth_loc')
        with open(xauth_loc, 'wb') as f:
            f.write(make_xauthority([(256, host, b'0', b'MIT-MAGIC-COOKIE-1', cookie)]))
        with FakeXServer(unix_path=launchd_sock, expected_cookie=cookie) as srv:
            rc, out, err, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': launchd_sock, 'XAUTHORITY': xauth_loc},
                extra_args=('-cnf-line=screen_width=64', '-cnf-line=screen_depth=64'),
            )
            assert rc == 0 and not srv.errors and srv.auth_failures == 0
            wid = srv.windows_created[0]
            compare_pixels(srv.drawables[wid].snapshot(),
                           render_trap_log(trap_log, 64, 64, srv.black_pixel, srv.white_pixel)[-1], 'launchd_auth')

        # 3. Standard /tmp/.X11-unix/X<N> with DISPLAY=:<N> and FamilyWild cookie
        unix_dir = '/tmp/.X11-unix'
        if os.path.isdir(unix_dir) and os.access(unix_dir, os.W_OK):
            disp_u = None
            for d in range(91, 120):
                p = os.path.join(unix_dir, f'X{d}')
                if not os.path.exists(p):
                    disp_u = d
                    break
            if disp_u is not None:
                xauth_u = os.path.join(tmp, 'xauth_unix')
                with open(xauth_u, 'wb') as f:
                    f.write(make_xauthority([(65535, b'', str(disp_u).encode(), b'MIT-MAGIC-COOKIE-1', cookie)]))
                with FakeXServer(unix_path=os.path.join(unix_dir, f'X{disp_u}'), expected_cookie=cookie) as srv:
                    rc, _, _, _ = run_mf(
                        bin_dir, 'mf', code,
                        {'MFTERM': 'xterm', 'DISPLAY': f':{disp_u}', 'XAUTHORITY': xauth_u},
                        extra_args=('-cnf-line=screen_width=64', '-cnf-line=screen_depth=64'),
                    )
                    assert rc == 0 and not srv.errors and srv.auth_failures == 0
                    wid = srv.windows_created[0]
                    compare_pixels(srv.drawables[wid].snapshot(),
                                   render_trap_log(trap_log, 64, 64, srv.black_pixel, srv.white_pixel)[-1], 'unix_x11_dir')
    print('PASS: transports_and_auth (TCP, launchd, /tmp/.X11-unix, MIT-MAGIC-COOKIE-1)')


def test_resources_and_colors(bin_dir):
    """Tests RESOURCE_MANAGER, XENVIRONMENT, app-defaults, geometry gravity, and colors."""
    code = r'''
openwindow 0 from (0,0) to (60,60) at (0,55);
picture p; p := nullpicture;
addto p contour (5,5)--(45,5)--(45,45)--(5,45)--cycle;
display p inwindow 0;
end.
'''
    rc, _, _, trap_log = run_mf(bin_dir, 'mf', code, {'MFTERM': 'trap'},
                                extra_args=('-cnf-line=screen_width=100', '-cnf-line=screen_depth=100'))
    assert rc == 0

    with tempfile.TemporaryDirectory(prefix='xsrv_res_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        # 1. RESOURCE_MANAGER with negative geometry + named colors
        rm = 'Metafont*geometry: 150x130-10-20\nmf*foreground: navy\nmf*background: ivory\n'
        with FakeXServer(unix_path=sock_path, root_width=1000, root_height=800, resource_manager=rm) as srv:
            rc, _, _, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path},
                extra_args=('-cnf-line=screen_width=100', '-cnf-line=screen_depth=100'),
            )
            assert rc == 0 and not srv.errors
            wid = srv.windows_created[0]
            win = srv.drawables[wid]
            assert (win.width, win.height) == (150, 130)
            # Negative offsets: x = 1000 - 150 - 2*1 - 10 = 838, y = 800 - 130 - 2*1 - 20 = 648
            assert (win.x, win.y) == (838, 648), f'bad pos {(win.x, win.y)}'
            sh = struct.unpack('<18I', win.props[40][2])
            assert sh[17] == 9, f'expected SouthEastGravity (9), got {sh[17]}'
            fg_navy = srv._alloc_rgb_pixel(0, 0, 0x8080)
            bg_ivory = srv._alloc_rgb_pixel(0xffff, 0xffff, 0xf0f0)
            expected = render_trap_log(trap_log, 150, 130, fg_navy, bg_ivory)
            compare_pixels(win.snapshot(), expected[-1], 'resources_rm')

        # 2. XENVIRONMENT overriding RESOURCE_MANAGER + XAPPLRESDIR + hex RGB colors
        app_dir = os.path.join(tmp, 'app-defaults')
        os.makedirs(app_dir, exist_ok=True)
        with open(os.path.join(app_dir, 'Metafont'), 'w') as f:
            f.write('Metafont*width: 111\nMetafont*height: 112\n')
        xenv_file = os.path.join(tmp, 'xenv')
        with open(xenv_file, 'w') as f:
            f.write('Mf*width: 140\nMf*height: 120\nMf*foreground: #cc2244\nMf*background: #eeffee\n')
        with FakeXServer(unix_path=sock_path, resource_manager='Mf*width: 130\n') as srv:
            rc, _, _, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path, 'XENVIRONMENT': xenv_file, 'XAPPLRESDIR': app_dir},
                extra_args=('-cnf-line=screen_width=100', '-cnf-line=screen_depth=100'),
            )
            assert rc == 0 and not srv.errors
            wid = srv.windows_created[0]
            win = srv.drawables[wid]
            assert (win.width, win.height) == (140, 120)
            expected = render_trap_log(trap_log, 140, 120, 0xcc2244, 0xeeffee)
            compare_pixels(win.snapshot(), expected[-1], 'resources_xenv')

        # 3. ~/.Xdefaults fallback when RESOURCE_MANAGER is absent
        with FakeXServer(unix_path=sock_path, resource_manager=None) as srv:
            # Put .Xdefaults in a dedicated HOME dir
            home_dir = os.path.join(tmp, 'fakehome')
            os.makedirs(home_dir, exist_ok=True)
            with open(os.path.join(home_dir, '.Xdefaults'), 'w') as f:
                f.write('Metafont.geometry: 165x145+5+6\n*foreground: darkgreen\n')
            rc, _, _, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path, 'HOME': home_dir},
                extra_args=('-cnf-line=screen_width=100', '-cnf-line=screen_depth=100'),
            )
            assert rc == 0 and not srv.errors
            wid = srv.windows_created[0]
            win = srv.drawables[wid]
            assert (win.width, win.height) == (165, 145)
            assert (win.x, win.y) == (5, 6)
            fg_dg = srv._alloc_rgb_pixel(0x0000, 0x6464, 0x0000)
            expected = render_trap_log(trap_log, 165, 145, fg_dg, srv.white_pixel)
            compare_pixels(win.snapshot(), expected[-1], 'resources_xdefaults')
    print('PASS: resources_and_colors')


def test_resilience(bin_dir):
    """Tests mid-session close, wrong cookie, missing/bad DISPLAY, non-tty, mf-nowin, WM_DELETE_WINDOW."""
    code = r'''
openwindow 0 from (0,0) to (80,80) at (0,75);
picture p; p := nullpicture;
for i = 0 step 4 until 60:
  addto p contour (i,0)--(i+2,0)--(i+2,60)--(i,60)--cycle;
endfor
display p inwindow 0;
display p inwindow 0;
end.
'''
    with tempfile.TemporaryDirectory(prefix='xsrv_resil_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        # 1. Server closes in the middle of drawing
        with FakeXServer(unix_path=sock_path, close_after_requests=14) as srv:
            rc, out, err, _ = run_mf(bin_dir, 'mf', code, {'MFTERM': 'xterm', 'DISPLAY': sock_path})
            assert rc == 0, f'mid-close crashed: rc={rc}\n{out}\n{err}'
            assert srv.connections == 1

        # 2. Wrong MIT-MAGIC-COOKIE-1
        xauth_bad = os.path.join(tmp, 'xauth_bad')
        with open(xauth_bad, 'wb') as f:
            f.write(make_xauthority([(65535, b'', b'', b'MIT-MAGIC-COOKIE-1', b'\xff' * 16)]))
        with FakeXServer(unix_path=sock_path, expected_cookie=b'\x01' * 16) as srv:
            rc, out, err, _ = run_mf(bin_dir, 'mf', code,
                                     {'MFTERM': 'xterm', 'DISPLAY': sock_path, 'XAUTHORITY': xauth_bad})
            assert rc == 0 and srv.auth_failures == 1 and len(srv.windows_created) == 0

        # 3. No DISPLAY, empty DISPLAY, unreachable DISPLAY
        for env in ({'MFTERM': 'xterm'}, {'MFTERM': 'xterm', 'DISPLAY': ''},
                    {'MFTERM': 'xterm', 'DISPLAY': '/tmp/definitely_no_such_x11_socket_999:0'},
                    {'MFTERM': 'xterm', 'DISPLAY': '127.0.0.1:59990'}):
            rc, out, err, _ = run_mf(bin_dir, 'mf', code, env)
            assert rc == 0, f'bad display {env} failed: rc={rc}\n{out}\n{err}'

        # 4. Non-tty stdout without MFTERM -> must not connect even with valid DISPLAY
        with FakeXServer(unix_path=sock_path) as srv:
            rc, _, _, _ = run_mf(bin_dir, 'mf', code, {'DISPLAY': sock_path})
            assert rc == 0 and srv.connections == 0, f'expected 0 connections on non-tty, got {srv.connections}'

        # 5. mf-nowin must never connect even with MFTERM=xterm + valid DISPLAY
        with FakeXServer(unix_path=sock_path) as srv:
            rc, _, _, _ = run_mf(bin_dir, 'mf-nowin', code, {'MFTERM': 'xterm', 'DISPLAY': sock_path})
            assert rc == 0 and srv.connections == 0, f'mf-nowin connected {srv.connections} times!'

        # 6. WM_DELETE_WINDOW mid-run
        def on_copy_del(srv, conn, re_end, seq, wid, count):
            if count == 1:
                srv.send_wm_delete(conn, re_end, seq, wid)
        with FakeXServer(unix_path=sock_path, on_copy_area=on_copy_del) as srv:
            rc, _, _, _ = run_mf(bin_dir, 'mf', code, {'MFTERM': 'xterm', 'DISPLAY': sock_path})
            assert rc == 0 and not srv.errors
    print('PASS: resilience (mid-close, wrong cookie, no/bad DISPLAY, non-tty, mf-nowin, WM_DELETE_WINDOW)')


def test_showit_plain(bin_dir):
    """Tests plain.mf's `showit` and `screenstrokes` / `openit` macros pixel-for-pixel."""
    code = r'''
mode := localfont;
screen_rows := 400;
screen_cols := 400;
mode_setup;
beginchar("A", 10pt#, 10pt#, 0);
  pickup pencircle scaled 8;
  draw (10,10)--(50,90)--(90,10);
  showit;
  draw (25,40)--(75,40);
  showit;
endchar;
end.
'''
    rc, out, err, trap_log = run_mf(bin_dir, 'mf', code, {'MFTERM': 'trap'},
                                    extra_args=('-cnf-line=screen_width=400', '-cnf-line=screen_depth=400'))
    assert rc == 0, f'showit trap failed: {out}\n{err}'
    assert 'Calling PAINTROW' in trap_log
    with tempfile.TemporaryDirectory(prefix='xsrv_showit_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as tmp:
        sock_path = os.path.join(tmp, 'org.xquartz:0')
        with FakeXServer(unix_path=sock_path) as srv:
            rc, out, err, _ = run_mf(
                bin_dir, 'mf', code,
                {'MFTERM': 'xterm', 'DISPLAY': sock_path},
                extra_args=('-cnf-line=screen_width=400', '-cnf-line=screen_depth=400'),
            )
            assert rc == 0 and not srv.errors
            wid = srv.windows_created[0]
            expected = render_trap_log(trap_log, 400, 400, srv.black_pixel, srv.white_pixel)
            assert len(srv.snapshots) >= len(expected)
            for i, exp in enumerate(expected):
                _, aw, ah, apix = srv.snapshots[i]
                compare_pixels((aw, ah, apix), exp, f'showit snap#{i}')
            compare_pixels(srv.drawables[wid].snapshot(), expected[-1], 'showit final')
    print('PASS: showit_plain (plain.mf openit/showit)')


def main():
    global _BASE_PATH
    bin_dir = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BIN_DIR
    test_server_strictness()
    with tempfile.TemporaryDirectory(prefix='mfx11_base_', dir=os.path.join(ROOT, 'build/agents/mfx11')) as btmp:
        _BASE_PATH = build_base(bin_dir, btmp)
        test_multi_window_and_visuals(bin_dir)
        test_showit_plain(bin_dir)
        test_expose_redraw(bin_dir)
        test_configure_resize(bin_dir)
        test_big_rows(bin_dir)
        test_transports_and_auth(bin_dir)
        test_resources_and_colors(bin_dir)
        test_resilience(bin_dir)
    print('ALL mfx11 X11 TESTS PASSED')


if __name__ == '__main__':
    main()
