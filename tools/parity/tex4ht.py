import base64, gzip, struct

_TESTA_DVI = gzip.decompress(base64.b64decode("H4sIAMojLWsC/71a32/kRh3fu9JKhEKL4AkQzC0Eetm113Y2udxusr2Su/ZOtLRqU7WnUwHvehJb8dquPZts2NvjgRckuEgliAdeWgR/CM8nIfWZF155s6APwAOC7/ywd2bsTSJQWSlZe/b7+c73+53vrxn771ev/PSXf/havwGfp/7yVbSH30XxhCQTghzL2TRtx3S6Pcd2nJ8DxZXGJT7/hs/j/Cs+dj2c7oTrQ3d0iCPP8I6CJDOTND798PlG46OrQaPx+KN//Y5evsgu/9Ro5M+Qrk9uPRDf7+Wfpd+mT8ZhvkYvW7d2s6yHktnYTQ+CyCBx0rP64mYYExKPe9Y8/6ZMawaRhyMyI3hKDH4NmHl+TSZCLZWpjcdAYmgkXnDU5rQpRueTAymlazNSuKghDyRyF81QfITT/TA+No5TN+mhYYrdQ+M4Tr0+ov+XDbMBddw/SXwcUbYTEvfRPN+Rpro1xl7gglxBRNAM5DRHaZxlYRAdZmh2FGTBMAgDctLzAw+M1Z/P81ckOHGHITbh/yR009kQ5sOpMYrD0E0y3EPFVR+Jn7LEHQXRQQ9Rm99WVA7GB6C2oKN2AZriNsT7RL5PgwOfD8zzLuXSf2hZVmsb2EdoZRS6WbbTbK1mLQP+psbUWPVareagtd2hFIOWlW8XKLu1TWdeydIRQJrIDQn7Vph4nMkUxjuDlp3fL9Dr56NXM6PCICMnId5pMgd0w+Ag6o3BtCFmrNfz9YJ1V1eHfrKxG4bGCGwqadPN2wVos7U9URET8PEUlhMzwGTQ2syvF9RbMMUkKYT1yT7QsA9wniSD1lZuC1K7MO6C1hiNh1MJwESxrfxmAXE0BRgGxA8OwHX9kwrUKZfS7tZAAwLWGlVQ3dwpUJs1qGEcehXMZj4oMFvnC1mP38o3Bd6xavD7YZAYfpzqOMfieYviqHEmwyWmHwLtwhrO5T3B6XLHbt16OY7IDyGyXmh2m9d7yFyQz/bhJ+PITQMXch9a/ECD6RUdbVsMXqw34uhjzAOQWqeP2BBz614Up8APYrsihu0sGC3sK/jtu+MgPOmNJmkWHOF5fqOC7pZo7gcCyGdFfKwvkoEC3CyBVNg6+ef5O5cTVuagSoyEEVS7zPMtKcONoNTgFFKclvqRWrDY0Dzvy0nWqwVbVTAbmv8NivNDim+uqY6z60ZHLvjL2rt8XKSiJM4CEsRRL8WhS0CdPlo5Djzi91ZNZx9P+82BcDDxtVbw1Rm4wywOJwQYsIwt4IhKW7DShDGmkAjqpDRGvgsRtKbNrGQhQXn3zeZlRZEkUTVEg20/Lbn4fB119dcs06If56a12d2kd7UjGzzDitUzuZSwdjV2nuctiRRKiTl2iT+D2k8C8DylQICj3lF7CjNxU4MCDC/IktA9abNReWQm1RnuRH11zjAomyIQUW6LEHgTCGhqxL39IM0ILE8QelV/nOcv6/SwVoK8TQdAQmlo4dKFC5sbnE/nMvMWIAq4pwEeTUJ97uRRLI8tnXtTYjUJzYDgcfBjbLfj0MTRZIxTl2B7lrieB81M2Z2UWU/gYMYCCkh6V4KL/o9D7ZS1gLbsNYt50CwMMpHqDHKS4J6HRwFPsxu1EKcKgU4S+iY3THx3KWx9GSyNx260FNatwiZJIs32kua1ET4mPo5B6crqI0dKaqwJdJhp1pezMOnmojaty6thxkN8QtugzPDb0s0Rmh37sEisM4VKEsW0saY+8KI2pYxJtEzcr/NHZTlpO0/RIsRgBWOwHU0GxS96vSghNC2ojbGdTBFkt8BDwxA2VBS5q9QLU0Q/kxfV5AAkKy10VvOCySmZALVJRMlxrCGv0LJRIL0v75xSbIJiQ1B+rNZSNI6jmEnULq/6SGJHg6UPuR+7aQ8M7VO9D2Qp9ocxdChKWK6bVgKgYoxvHMSgsgekA9zGPcm0yDK79Bd1F0ndgc8l7Nxj+6B5/iuNSJTtBX3NSsj6fDqif0uTahxEQeIe4BkvgbZlrcIi4VrZ27oeRSciaYIKVeSkJrc2XPTabbHEWuXJFnuev6abPZxkPuPX1u71W4Vb4Yn2UnZLJWjXQehvtdRyojLLvVc16suf6AK9XgtS4r7Ij5XQ17pHvuI/U6IidccYvM8YtaWbUL6hneWn43utekkukVIWkirEws5rtaRpbfqR14T2cSbx3egQGqf0cIa0VgvBxhfccZ6PddB+HJMohqRJcZTMpFMx8myUBgk4ZA2dW0c5E1smaAx6WxB8mgu4WeDhBR8K1g+5KvVGbdz6agszij2edJV8W5du53moubs426nkATF+biJgsvKeakmjZS47S6KbHlVnlj1eWkqvdlT8qEtJP3xMm9K7uJ+1dPpz+keOuKmb0LOsmZIcWdgo0lk8XGqg9kXQjWVQW5t14/Kz2vZFUDHrfX1BHqSTEGfvoZl8dFeTGpSTvNrU0VNbGm5FJUvV5ChrGda+GLuxBGvr825cfl7bvhj76ZtS6YR9Vlx8CGlzJC5niO94EeSOZFqsdI9dqxEj0MQr0cQrNRQnsncvmk0UjCiG8if1tXptU2NPcJqd1whrWxSOaCHziDe6UuQWjRuTQe1KaEoZlqtTW1HuVXqC2C0akuBgIj0PuDAdGXWs+GF4XYk0dXI+3VL6j2TFuAAJZHMzxVAPMlyOINEMOrQcMRmEstUGXNZMUUxK91J921jtn9P9zPO3aiVESY2MakEwu3WFpcvqhLo50fjMuH6ik/hOpaTg9ydMTKQ2yG1l91vQgPvXNPVzfsK8yAQLnpc6/0PKQxoJb4TuEENHhLhopXH16Xs6PHLT1D3pKkht58uObgG7Wo91FKyaVArDcUojI7RjUAc1a7Y0Ry7ILmwMKbFgeNHZFjsiG7skDab1xN+uqFCSK8JWOsiCjLboyw7r/j+SDN3UGGXFJr/uXEH1XHrGOPJiki2Vm8h+DuFC9uIRctvlNVyFwSGWf5HvZ3RSQ5ygIsdiCUU6nZGfGdAEYdtMMaXIEIBDioDeHxOwjxIzqLqPNDlxNhnS4za1c0HOyNcrSUlej+gyBNE3qm7CA1hutQ35vIrvnGr3vXVBKusEaZOfAd5dMitb66DunAstOb+Sd0i+zRbvLj0pq/br89xTHpEPA2YV/Ti4qmvltM4yN+ty8ibvi3HdLEZSc+z8P00jF2eTL3KGR9SKVH/hrZVxJG/KkHgK85YWCi57ECSxUcbU3O6UdVA7ltTlq+OrDxfSaazkTZ7Jitys5mBPMSaIVW06xu4hJgEJ8cU5FVyJUeq+VBJ3lvGuP+stn9ktkvuE+LHYcHouWSLTA33PQvf02ezcbsUuc9GiNZEeI4qniKiaurlItSfFah1kxMOMpO6ISK958M5/Vd9C0by3ugyt5n35NLqk4WatWqfaUczzW3pUcNdf5HNlTJWcc3h5aVypTJbz4Wf5g9qgUgpLOaTi1xn+9rL4UcRYzoV1iB+uNBqP8y9QVgOCoV8xoYjmX6b3O2ils4bg1gS3QGsdTrW9oEoZ1fa126/v7t1/4w6ibyShN97+7qv3dlHT6HTeWd/tdG7v3UZ39157FXVNy0Z7qRvxh39u2Onc+X4ToRWEmj4hSa/TOT4+No/XzTg96Oy92aHsup0wjjNsesRrDoCWy7CzzaYawD17J6q/lX9OjEM0DhR1yDh5/Mk3vvfXH500QFX29/RonNrWk6kAG9PTD1ZOtxX1AJU/y1ky5xrkz/G7Dr+FmV/nA2NMXETlN6A1DY52mrsQSOB+xt5JgptoxO/4ey5MpT6iT3QzTHaCLDa2tjZuGnaTMrwnMYzcMd5pHuCIPlmKU4nPHn4XyNALdMoMbEYmB8xgwB/GO9cZq/sVVjGEWhD9F7y2rxkGX1nDoKzbFdZZOlL0ZPbDUybIi5yavkaFUhwCMc0wmY8xaSL6iEwYBtypCTtivF8woAOUgViEDl9YvmA388/z0WHsnaCVwenvn6VOvCrc0TBCE22AtNvlKz1RzItqEw1e+vVTb7+dwbY2xGefrF5rtn9T+sUzo3F2YlsfPzp74kbemXu2PwnDs2wSkN6Z8sgZescH7E0nJqs1NZPooPme3kga9oZ5Y92ybzg3HMu5Ydlbq/PH4iU+I3+eS7t4a0qMSCyF8uJtqtLV2fcPjPxp+n2Nfz3Mv8jka0nwjx/OH/3kjP/e0qg5j1Zp0C+JmYS96JNzMeHO4PSD5vt/fGKe/vbxB881GiICwTE61PyDIiKZb8OKnZ5++PVG4/QX/wCDrsnvUV49aTSu3IfLzzSu1Bu+Nkz/2Whcv3P1z/TzH4cil9CYKQAA"))
_RICH_DVI = gzip.decompress(base64.b64decode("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"))
_MML_DVI = gzip.decompress(base64.b64decode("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"))


def _xxx(s):
    if isinstance(s, str):
        s = s.encode("latin-1")
    n = len(s)
    if n < 256:
        return bytes([239, n]) + s
    if n < 65536:
        return bytes([240]) + struct.pack(">H", n) + s
    return bytes([242]) + struct.pack(">I", n) + s


def _fnt_def1(k, name, scale=655360, dsize=655360, csum=0):
    nb = name.encode("ascii")
    return bytes([243, k]) + struct.pack(">IIIBB", csum, scale, dsize, 0, len(nb)) + nb


def _fnt_num(k):
    if 0 <= k <= 63:
        return bytes([171 + k])
    if k < 256:
        return bytes([235, k])
    return bytes([236]) + struct.pack(">H", k)


def _right4(d):
    return bytes([146]) + struct.pack(">i", d)


def _down4(d):
    return bytes([160]) + struct.pack(">i", d)


def _w4(d):
    return bytes([151]) + struct.pack(">i", d)


def _x4(d):
    return bytes([156]) + struct.pack(">i", d)


def _y4(d):
    return bytes([165]) + struct.pack(">i", d)


def _z4(d):
    return bytes([170]) + struct.pack(">i", d)


def _set_rule(a, b):
    return bytes([132]) + struct.pack(">ii", a, b)


def _put_rule(a, b):
    return bytes([137]) + struct.pack(">ii", a, b)


def _put1(c):
    return bytes([133, c])


def _text(s):
    out = bytearray()
    for b in s.encode("latin-1"):
        if b < 128:
            out.append(b)
        else:
            out.extend([128, b])
    return bytes(out)


def build_dvi(pages, fonts=None, version=2, max_stack=10, comment=b"parity"):
    if fonts is None:
        fonts = [(0, "cmr10", 655360, 655360)]
    buf = bytearray()
    buf.extend(bytes([247, version]))
    buf.extend(struct.pack(">IIIB", 25400000, 473628672, 1000, len(comment)))
    buf.extend(comment)
    fdefs = bytearray()
    for f in fonts:
        if len(f) == 4:
            k, nm, sc, ds = f
            fdefs.extend(_fnt_def1(k, nm, sc, ds))
        else:
            fdefs.extend(f[0])
    last_bop = -1
    for pno, pbody in enumerate(pages, 1):
        bop_pos = len(buf)
        buf.append(139)
        c = [pno] + [0] * 9
        buf.extend(struct.pack(">10i", *c))
        buf.extend(struct.pack(">i", last_bop))
        last_bop = bop_pos
        if pno == 1:
            buf.extend(fdefs)
        buf.extend(pbody)
        buf.append(140)
    post_pos = len(buf)
    buf.append(248)
    buf.extend(struct.pack(">iIIIIIHH", last_bop, 25400000, 473628672, 1000,
                           40000000, 30000000, max_stack, len(pages)))
    buf.extend(fdefs)
    buf.append(249)
    buf.extend(struct.pack(">IB", post_pos, version))
    buf.extend(b"\xdf" * 4)
    while len(buf) % 4 != 0:
        buf.append(223)
    return bytes(buf)


def cases():
    # --- 1. CLI errors & basic validation ---
    yield ("no_args", {}, [], {})
    yield ("bad_opt", {}, ["-Z", "doc.dvi"], {})
    yield ("bad_u_opt", {}, ["-u99", "doc.dvi"], {})
    yield ("bad_x_opt", {}, ["-xz", "doc.dvi"], {})
    yield ("bad_hF_upstream_bug", {"a.dvi": _TESTA_DVI}, ["-hF", "a.dvi"], {})
    yield ("missing_dvi", {}, ["nonexistent.dvi"], {})
    yield ("bad_dvi_len", {"bad.dvi": b"123"}, ["bad.dvi"], {})
    yield ("bad_dvi_trailer", {"bad.dvi": b"\x00" * 16}, ["bad.dvi"], {})
    yield ("bad_v_opt", {"testa.dvi": _TESTA_DVI}, ["-vabc", "testa.dvi"], {})

    # --- 2. Real LaTeX + TeX4ht DVI documents ---
    yield ("real_testa_default", {"testa.dvi": _TESTA_DVI}, ["testa.dvi"], {})
    yield ("real_testa_noext", {"testa.dvi": _TESTA_DVI}, ["testa"], {})
    yield ("real_testa_unihtf", {"testa.dvi": _TESTA_DVI}, ["-cunihtf", "testa.dvi"], {})
    yield ("real_testa_utf8", {"testa.dvi": _TESTA_DVI}, ["-cunihtf", "-utf8", "testa.dvi"], {})
    yield ("real_testa_u10", {"testa.dvi": _TESTA_DVI}, ["-cunihtf", "-u10", "testa.dvi"], {})
    yield ("real_testa_mozhtf", {"testa.dvi": _TESTA_DVI}, ["-cmozhtf", "testa.dvi"], {})
    yield ("real_testa_win1251", {"testa.dvi": _TESTA_DVI}, ["-cwin1251htf", "testa.dvi"], {})
    yield ("real_testa_dos_xs", {"testa.dvi": _TESTA_DVI}, ["-xs", "testa.dvi"], {})
    yield ("real_testa_g_svg", {"testa.dvi": _TESTA_DVI}, ["-g.svg", "testa.dvi"], {})
    yield ("real_testa_v3", {"testa.dvi": _TESTA_DVI}, ["-v3", "testa.dvi"], {})
    yield ("real_testa_f_strip", {"testa.dvi": _TESTA_DVI}, ["-f/some/dir/testa"], {})
    yield ("real_testa_dot_ext", {"testa.xdvi": _TESTA_DVI}, ["-.xdvi", "testa"], {})
    yield ("real_testa_b_S", {"testa.dvi": _TESTA_DVI}, ["-b--- glyphs ---\n", "-Spic %%1 %%2 %%3\n", "testa.dvi"], {})

    yield ("real_rich_default", {"rich.dvi": _RICH_DVI}, ["rich.dvi"], {})
    yield ("real_rich_utf8", {"rich.dvi": _RICH_DVI}, ["-cunihtf", "-utf8", "rich.dvi"], {})
    yield ("real_rich_u10", {"rich.dvi": _RICH_DVI}, ["-cunihtf", "-u10", "rich.dvi"], {})
    yield ("real_mml_default", {"mml.dvi": _MML_DVI}, ["mml.dvi"], {})
    yield ("real_mml_utf8", {"mml.dvi": _MML_DVI}, ["-cunihtf", "-utf8", "mml.dvi"], {})
    yield ("real_mml_u10", {"mml.dvi": _MML_DVI}, ["-cunihtf", "-u10", "mml.dvi"], {})

    # --- 3. Custom tex4ht.env & local .tex4ht ---
    custom_env = b"""<default>
i%%~/tex4ht/ht-fonts/unicode/!
i%%~/tex4ht/ht-fonts/ascii/!
i%%~/tex4ht/ht-fonts/alias/!
fF("%s","%s",%d,%d)
cC(%d,"%s"): %s
s--- pic %%1[%%2] -> %%3 ---
b--- chars ---
g.webp
Ptrue
</default>
"""
    yield ("custom_env_e", {"testa.dvi": _TESTA_DVI, "my.env": custom_env}, ["-emy.env", "testa.dvi"], {})
    yield ("local_dot_tex4ht", {"testa.dvi": _TESTA_DVI, ".tex4ht": custom_env}, ["testa.dvi"], {})

    # --- 4. Specials: literal =, *= hcode replacement, . ext, files < > *> ---
    dvi_eq_files = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht.xhtml")
        + _xxx("t4ht=<p>")
        + _text("Hello")
        + _right4(350000)
        + _text("World")
        + _xxx("t4ht*=a[A]")
        + _xxx("t4ht=banana")
        + _xxx("t4ht*=aa")
        + _xxx("t4ht=banana")
        + _xxx("t4ht*=")
        + _xxx("t4ht=</p>")
        + _xxx("t4ht.late")
        + _xxx("t4ht>sub1.html")
        + _xxx("t4ht=SUB1-A")
        + _xxx("t4ht>sub2.html")
        + _xxx("t4ht=SUB2")
        + _xxx("t4ht*>")
        + _xxx("t4ht=SUB1-B")
        + _xxx("t4ht*>sub1.html")
        + _xxx("t4ht<sub2.html")
        + _xxx("t4ht<notopen.html")
        + _xxx("t4ht<sub1.html")
        + _xxx("t4ht=BACK-ROOT")
    ])
    yield ("spec_eq_hcode_files", {"doc.dvi": dvi_eq_files}, ["doc.dvi"], {})

    # --- 5. Specials: *< include & *! system call ---
    dvi_star = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht=<doc>")
        + _xxx("t4ht*<inc.txt")
        + _xxx("t4ht*<missing_inc.txt")
        + _xxx("t4ht*!true ok")
        + _xxx("t4ht*!echo denied")
        + _xxx("t4ht=</doc>")
    ])
    yield ("spec_include_and_syscall", {"doc.dvi": dvi_star, "inc.txt": b"INCLUDED(&#x003C;)"}, ["-Ptrue", "doc.dvi"], {})
    yield ("spec_syscall_star", {"doc.dvi": dvi_star, "inc.txt": b"INC"}, ["-P*", "doc.dvi"], {})

    # --- 6. Specials: @ family ---
    dvi_at = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht=<p>")
        + _xxx("t4ht@@") + _text("AB") + _xxx("t4ht@@")
        + _xxx("t4ht@(") + _text("no") + _right4(400000) + _text("sp") + _xxx("t4ht@!") + _xxx("t4ht@)")
        + _xxx("t4ht@[") + _text("HIDDEN") + _xxx("t4ht@]")
        + _xxx("t4ht@[skip1") + _text("SKIPPED") + _xxx("t4ht@]skip1") + _xxx("t4ht@?skip1")
        + _xxx("t4ht@[keep1") + _text("KEPT") + _xxx("t4ht@]keep1")
        + _xxx("t4ht@-65")
        + _xxx("t4ht@66") + _text("X")
        + _xxx("t4ht@+REPL{67}") + _text("Y")
        + _xxx("t4ht@*KEEP") + _text("Z")
        + _xxx("t4ht@+") + _text("W")
        + _xxx("t4ht@.BR\n") + _xxx("t4ht@,SP") + _text("a") + _right4(400000) + _text("b")
        + _xxx("t4ht@.") + _xxx("t4ht@,")
        + _xxx("t4ht@_=") + _set_rule(65536, 700000) + _xxx("t4ht@_") + _set_rule(65536, 700000)
        + _xxx("t4ht@DMark:")
        + _xxx("t4ht@u+") + _xxx("t4ht=&#x003C;") + _xxx("t4ht@u-") + _xxx("t4ht=&#x003C;")
        + _xxx("t4ht@u-")
        + _xxx("t4ht@/") + _xxx("t4ht=TRACED") + _xxx("t4ht@/")
        + _xxx("t4ht=</p>")
    ])
    yield ("spec_at_family", {"doc.dvi": dvi_at}, ["doc.dvi"], {})

    # --- 7. Specials: @% DVI tracing ---
    dvi_trace = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht@%%P|[P |]")
        + _xxx("t4ht@%%p|[/P |]")
        + _xxx("t4ht@%%C|[C |]")
        + _xxx("t4ht@%%c|[/C]|")
        + _xxx("t4ht@%%H|[H |]")
        + _xxx("t4ht@%%V|[V |]")
        + _xxx("t4ht@%%R|[R |]")
        + _xxx("t4ht@%%r|[/R |]")
        + _xxx("t4ht@%P") + _xxx("t4ht@%C") + _xxx("t4ht@%H") + _xxx("t4ht@%V") + _xxx("t4ht@%R")
        + bytes([141]) + _text("Hi") + _right4(400000) + _down4(65536) + _set_rule(65536, 400000) + bytes([142])
        + _xxx("t4ht@%p") + _xxx("t4ht@%c") + _xxx("t4ht@%h") + _xxx("t4ht@%v") + _xxx("t4ht@%r")
    ])
    yield ("spec_trace_dvi", {"doc.dvi": dvi_trace}, ["doc.dvi"], {})

    # --- 8. Specials: : counters ---
    dvi_cnt = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht:+sec") + _xxx("t4ht:+sec") + _xxx("t4ht:!sec")
        + _xxx("t4ht:>sec") + _xxx("t4ht:+sec") + _xxx("t4ht=:") + _xxx("t4ht:!sec")
        + _xxx("t4ht=:") + _xxx("t4ht:|sec")
        + _xxx("t4ht:-sec") + _xxx("t4ht:<sec") + _xxx("t4ht=:") + _xxx("t4ht:!sec")
    ])
    yield ("spec_counters", {"doc.dvi": dvi_cnt}, ["doc.dvi"], {})

    # --- 9. Specials: ; spans, | gif toggle, font classes ---
    dvi_semi = build_dvi(
        [
            _fnt_num(0)
            + _xxx('t4ht;|000+<span class="+%s+-%s+x%d++">+</span>+')
            + _xxx("t4ht;-")
            + _text("base")
            + _fnt_num(1)
            + _text("bold")
            + _xxx("t4ht;=") + _xxx("t4ht=,") + _xxx("t4ht;%100")
            + _xxx("t4ht;9") + _text("paused") + _xxx("t4ht;8") + _text("resumed")
            + _xxx("t4ht;+") + _fnt_num(0) + _text("allspan")
            + _xxx("t4ht;|bad")
            + _xxx("t4ht;?")
            + _fnt_num(2) + _xxx("t4ht|") + bytes([0, 1, 2]) + _xxx("t4ht|") + bytes([0, 1, 2])
        ],
        fonts=[
            (0, "cmr10", 655360, 655360),
            (1, "cmbx10", 786432, 655360),
            (2, "cmsy10", 655360, 655360),
        ],
    )
    yield ("spec_spans_and_gif", {"doc.dvi": dvi_semi}, ["doc.dvi"], {})

    # --- 10. Specials: ! character map ---
    dvi_map = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht=<pre>")
        + _xxx("t4ht!100,100")
        + _text("Top")
        + _down4(800000)
        + _set_rule(65536, 1500000)
        + _down4(800000)
        + _text("Bot")
        + _xxx("t4ht!")
        + _xxx("t4ht=</pre>")
    ])
    yield ("spec_ch_map", {"doc.dvi": dvi_map}, ["doc.dvi"], {})

    # --- 11. Specials: " pos_dvi ---
    dvi_pos = build_dvi([
        _fnt_num(0)
        + _xxx('t4ht"|<svg>|X:%.1f|Y:%.1f|d:%.1f|D:%.1f|</svg>||<t x="%.1f" y="%.1f">|</t>|<r x="%.1f" y="%.1f" w="%.1f" h="%.1f"/>|0.0001,0,0.0001,0,1,0')
        + _xxx('t4ht"')
        + _text("AB")
        + _right4(100000)
        + _set_rule(200000, 300000)
        + _xxx('t4ht"')
    ])
    yield ("spec_pos_dvi", {"doc.dvi": dvi_pos}, ["doc.dvi"], {})

    # --- 12. Specials: *@ halign ---
    dvi_halign = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht*@1<table>")
        + _xxx("t4ht*@2</table>")
        + _xxx("t4ht*@3<tr id=r")
        + _xxx("t4ht*@4</tr>")
        + _xxx("t4ht*@5<td id=c")
        + _xxx("t4ht*@6</td>")
        + _xxx("t4ht*@7>")
        + _xxx("t4ht*@8>")
        + _xxx("t4ht*@&")
        + bytes([141])
        + bytes([141]) + _text("A") + bytes([142])
        + bytes([141]) + _text("B") + bytes([142])
        + bytes([142])
    ])
    yield ("spec_halign", {"doc.dvi": dvi_halign}, ["doc.dvi"], {})

    # --- 13. Specials: *^ accents ---
    dvi_acc = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht=<p>")
        + _xxx("t4ht*^t|<acc f=| c=| a=|>|</acc>")
        + _xxx("t4ht*^a|<base f=| c=| a=|>|</base>")
        + _xxx("t4ht*^i|<in>|</in>|x|y|z")
        + _xxx("t4ht*^t")
        + bytes([19])
        + _text("e")
        + _xxx("t4ht=</p>")
    ])
    yield ("spec_accents", {"doc.dvi": dvi_acc}, ["doc.dvi"], {})

    # --- 14. Specials: ^ math classes & ~ group_dvi ---
    dvi_math_grp = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht^1|<mi>|</mi>")
        + _xxx("t4ht^2|<mo>|</mo>")
        + _xxx("t4ht^4|<open>|</open>")
        + _xxx("t4ht^5|<close>|</close>")
        + _xxx("t4ht^1") + _text("xy") + _xxx("t4ht^")
        + _xxx("t4ht^2") + _text("+") + _xxx("t4ht^")
        + _xxx("t4ht^4") + _text("(") + _xxx("t4ht^")
        + _xxx("t4ht^5") + _text(")") + _xxx("t4ht^")
        + _xxx("t4ht^")
        + _xxx("t4ht~")
        + _xxx("t4ht~<)")
        + bytes([141])
        + _xxx("t4ht~<0[G0]")
        + _xxx("t4ht~>0[/G0]")
        + _text("(x+y)")
        + _xxx("t4ht~<*<BEFORE/>")
        + bytes([142])
        + _xxx("t4ht~")
        + _xxx("t4ht^")
        + bytes([141])
        + _xxx("t4ht~!e<ENTER")
        + _xxx("t4ht~!e>LEAVE")
        + bytes([141]) + _text("in") + bytes([142])
        + bytes([142])
    ])
    yield ("spec_math_and_group", {"doc.dvi": dvi_math_grp}, ["doc.dvi"], {})

    # --- 15. Specials: + pictures, empty pictures, nested +, +@, non-t4ht specials ---
    dvi_idv = build_dvi([
        _fnt_num(0)
        + _xxx("t4ht+@Css: .custom { color: red; }")
        + _xxx("t4ht++pic1.png")
        + _text("PIC1")
        + _xxx("t4ht+inner")
        + _xxx("t4ht+")
        + _xxx("t4ht++empty.png")
        + _xxx("t4ht+")
        + _xxx("ps: gsave")
        + _xxx("t4ht++pic2.png")
        + _xxx("color push rgb 1 0 0")
        + _set_rule(65536, 131072)
        + _put_rule(65536, 131072)
        + _w4(10000) + bytes([147])
        + _x4(10000) + bytes([152])
        + _y4(10000) + bytes([161])
        + _z4(10000) + bytes([166])
        + _put1(65)
        + _xxx("t4ht+")
    ])
    yield ("spec_idv_pictures", {"doc.dvi": dvi_idv}, ["doc.dvi"], {})

    # --- 16. Custom local .htf (escapes, class 1/2) & .4cs ---
    custom_4cs = b"/* custom 4cs */\n.cmr10 { color: blue; }\n"
    dvi_custom_htf = build_dvi([
        _fnt_num(0)
        + _xxx('t4ht;|000+<s class="+%s+-%s++">+</s>+')
        + _xxx('t4ht;|002+<e class="+%s+-%s+++">+</e>+my2')
        + _text("ABC")
    ], fonts=[(0, "cmr10", 655360, 655360)])
    rows = []
    for i in range(128):
        if i == 65:
            rows.append(b"'\x41\o102\67\' '1'\n")
        elif i == 66:
            rows.append(b"'&#x00E9;' '2'\n")
        elif 33 <= i < 127 and i != 39:
            rows.append(("'%s' ''\n" % chr(i)).encode("ascii"))
        else:
            rows.append(b"'' ''\n")
    cmr_local_htf = b"cmr10 0 127\n" + b"".join(rows) + b"cmr10 0 127\nhtfcss: cmr10 font-style: normal;\n"
    yield (
        "custom_local_htf_and_4cs",
        {"doc.dvi": dvi_custom_htf, "cmr10.htf": cmr_local_htf, "cmr10.4cs": custom_4cs},
        ["doc.dvi"],
        {},
    )

    # --- 17. Missing .htf warning & errCode 21 ---
    dvi_nohtf = build_dvi([_fnt_num(0) + _text("A")], fonts=[(0, "zzznohtf", 655360, 655360)])
    # Use real cmr10.tfm copied as zzznohtf.tfm (has chars 0..127, no .htf anywhere)
    import os as _os
    _cmr_tfm = open(_os.path.join(_os.path.dirname(__file__), "../../texlive-release/texmf-dist/fonts/tfm/public/cm/cmr10.tfm"), "rb").read()
    yield ("missing_htf_err21", {"doc.dvi": dvi_nohtf, "zzznohtf.tfm": _cmr_tfm}, ["doc.dvi"], {})

    # --- 18. Multi-page (12 pages -> newline every 10th page) ---
    pages12 = [_fnt_num(0) + _text("Page %d" % i) for i in range(1, 13)]
    yield ("multipage_12", {"doc.dvi": build_dvi(pages12)}, ["doc.dvi"], {})

    # --- 19. Big synthetic DVI (50 pages) ---
    big_pages = []
    line = _text("The quick brown fox jumps over the lazy dog 0123456789 ") + _right4(350000)
    for p in range(50):
        pbody = bytearray(_fnt_num(0))
        pbody.extend(_xxx("t4ht=<div id=p%d>" % p))
        for _ in range(20):
            pbody.extend(line)
            pbody.extend(_down4(800000))
        pbody.extend(_xxx("t4ht=</div>"))
        big_pages.append(bytes(pbody))
    yield ("big_50pages", {"big.dvi": build_dvi(big_pages)}, ["big.dvi"], {})

    # Regression: flush open html and .lg files when pass1 fails mid-document
    dvi_mid_fail = build_dvi([_fnt_num(0) + _text("before") + _fnt_num(99) + _text("x")])
    yield ("mid_fail_flush", {"doc.dvi": dvi_mid_fail}, ["doc.dvi"], {})
